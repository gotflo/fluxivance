"""Adapter Chronos-2 aux urgences du Québec (LoRA) réduit-il l'erreur ?

  python -m ml.evaluation.adaptation learn --archives boussole=A.csv github=B.csv --adapters DOSSIER --out DOSSIER
  python -m ml.evaluation.adaptation run --archives ... --metric patients_waiting --adapters DOSSIER \
      --reference reports/backtest/apprentissage_classique_20261212 --neural reports/backtest/retrospectif_20261212
  python -m ml.evaluation.adaptation learn --archives ... --until 2026-12-13T08:00:00+00:00
  python -m ml.evaluation.adaptation replay --archives ... --metric patients_waiting \
      --start 2026-12-13T08:00:00+00:00 --end 2026-12-29T16:00:00+00:00
  python -m ml.evaluation.adaptation summary --out DOSSIER

`learn` apprend les adaptateurs sur toutes les urgences et les trois mesures (voir `ml/deep/lora.py`), `run` compare
sur les archives, `replay` sur les relevés réellement reçus. Mêmes origines et même découpage que le comparatif du
12 décembre : le modèle de service et Chronos-2 sans apprentissage doivent d'abord en retrouver les erreurs.

Quatre candidats : `zero_shot` (Chronos-2 tel quel), `adapte` (avec l'adaptateur), `moyenne_zero_shot` et
`moyenne_adapte` (moyenne des quantiles avec le modèle de service). Leurs intervalles sont calibrés par hôpital et
horizon sur la seconde moitié de la validation, comme ceux du service. `adapte_graine2` est un témoin : le même
apprentissage avec une autre graine. Il dit combien le hasard pèse et ne peut pas être retenu.

Règle fixée avant le calcul, aux horizons du service (1, 3 et 6 heures) :
1. le taux d'apprentissage est celui dont la perte est la plus basse sur la première moitié de la validation ;
2. adaptation utile : par rapport à `zero_shot`, `adapte` réduit l'erreur d'au moins 2 % sur la seconde moitié de la
   validation et sur le test, fenêtres complètes, avec plus de cas « mieux » que « moins bien », et se trompe moins
   au rejeu sans plus de cas « moins bien » que « mieux » ;
3. candidat utile : le meilleur candidat sur la seconde moitié de la validation remplit les mêmes conditions face au
   modèle de service.
Un « oui » à la troisième question ouvrirait une décision, pas une mise en service : la machine en ligne a 1 Go de
mémoire et Chronos-2 n'y tient pas.

Les archives n'ont pas d'heure de première disponibilité : résultats étiquetés `availability=reconstructed`.
"""
import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from functools import partial
from importlib.metadata import version
from pathlib import Path

import numpy as np

from ml.baselines.hospital import predict as reference
from ml.classical.boosting import FEATURES, QuantileBoosting, assemble, conformal_margin, features, widen
from ml.classical.common import CommonBoosting, LocalPart, Stages, site_rows
from ml.classical.train import _code, real_series, splits
from ml.deep import lora
from ml.evaluation.ablations import CONTEXT, FULL, MODES, SERVICE_HORIZONS, TOLERANCE, compare, reference_gap
from ml.evaluation.backtest import BASELINES, Prediction, by_origin, rolling_origin, temporal_split
from ml.evaluation.common_model import (PURGE, ZONE, archive_sites, coverage, known_at, mean, provenance,
                                        replayed_cases, save, summarize, tables)
from ml.evaluation.replay import replay
from ml.evaluation.run_backtest import (FORMATS, SITES, champions, complete_origins, load_archives, pair_by_horizon,
                                        parse_archive, versus_champion)
from packages.features.hospital import as_utc

SERVICE = "service"
CANDIDATES = ("zero_shot", "adapte", "moyenne_zero_shot", "moyenne_adapte")
TWIN = "adapte_graine2"
NEURAL = ("zero_shot", "adapte", TWIN)
COMPARED = (*CANDIDATES, TWIN)
METRICS = tuple(sorted(FORMATS["github"]["metrics"]))
RATES = (1e-5, 1e-4)
SEEDS = (20261229, 20261230)
# Chronos-2 calcule en simple précision, et le comparatif du 12 décembre l'interrogeait par lots d'une autre taille.
NEURAL_TOLERANCE = 1e-3


def averaged(a, b):
    return Prediction(*((getattr(a, q) + getattr(b, q)) / 2 for q in ("q50", "q10", "q90")))


def service_parts(rows, stages, **options):
    """Modèle de service avant et après son réapprentissage sur la validation, comme dans `CommonBoosting.fit_site`."""
    learner = CommonBoosting(QuantileBoosting(**options), **{k: v for k, v in options.items() if k != "params"})
    first, final, _ = learner.two_passes(rows.x, rows.y, stages.masks(rows.origins), learner.local.params, FEATURES)
    return LocalPart(first), LocalPart(final)


def service_answers(part, rows, keep):
    deltas = part.deltas(rows.x[keep]) if np.any(keep) else []
    return {int(o): assemble(last, [d[i] for d in deltas])
            for i, (o, last) in enumerate(zip(rows.origins[keep], rows.last[keep]))}


def neural_answers(pipeline, series, origins, horizons, context=CONTEXT):
    """{horizon: {origine: Prediction}} aux origines observées."""
    kept = [o for o in origins if series.values[o] is not None]
    table = lora.predict(pipeline, [series.values[max(0, o - context + 1): o + 1] for o in kept], horizons)
    return {h: dict(zip(kept, found)) for h, found in table.items()}


def with_averages(raw):
    """Ajoute les moyennes avec le service, aux seules origines où les deux ont répondu."""
    own = raw[SERVICE]
    return {**raw, **{f"moyenne_{name}": {o: averaged(own[o], p) for o, p in raw[name].items() if o in own}
                      for name in ("zero_shot", "adapte")}}


def check_rows(raw, values, horizon, check):
    """Couples (prévision brute, valeur réelle) de la plage de contrôle où tous les modèles ont répondu."""
    shared = [o for o in check if o + horizon < len(values) and values[o + horizon] is not None
              and all(o in table for table in raw.values())]
    return {name: [(table[o], values[o + horizon]) for o in shared] for name, table in raw.items()}


def margins(pairs):
    return {name: conformal_margin([max(p.q10 - a, a - p.q90) for p, a in rows]) for name, rows in pairs.items()}


def validation_rows(site, horizon, pairs, found, compared, against):
    """Erreur de contrôle de chaque modèle rapportée à celle de `against`."""
    errors = {name: mean([abs(p.q50 - a) for p, a in rows]) for name, rows in pairs.items()}
    return [{"site": site, "horizon": horizon, "variant": name, "n": len(pairs[name]), "mae": errors[name],
             "full_mae": errors[against], "ratio": errors[name] / errors[against], "margin": found[name],
             "raw_coverage": mean([p.q10 <= a <= p.q90 for p, a in pairs[name]])} for name in compared]


def measure(own, pipelines, horizons=SERVICE_HORIZONS, context=CONTEXT, expected=None, neural=None, **options):
    """Résultats d'une mesure sur les archives. `expected` et `neural` : comparatifs publiés à retrouver d'abord."""
    first_site = next(iter(own.values()))
    if len({(s.start, len(s.values)) for s in own.values()}) != 1:
        raise ValueError("Les hôpitaux suivis n'ont pas la même période.")
    parts = temporal_split(len(first_site.values), purge=PURGE)
    stages, test = Stages.of(parts["train"], parts["validation"]), parts["test"]
    check = range(stages.middle, stages.stop)
    cases, adapted, covered, checks, adapted_checks = [], [], [], [], []
    control, neural_control = {mode: {} for mode in MODES}, {}
    for site, series in own.items():
        answers = {name: neural_answers(pipelines[name], series, (*check, *test), horizons, context)
                   for name in NEURAL}
        raw_test, final = {}, {name: {} for name in (SERVICE, *COMPARED)}
        for horizon in horizons:
            learnt = site_rows(series, series.start, stages.stop, horizon, context)
            early, late = service_parts(learnt, stages, **options)
            every = site_rows(series, series.start, test.stop, horizon, context)
            asked = every.origins >= test.start
            raw = {SERVICE: service_answers(early, learnt, stages.masks(learnt.origins)[2]),
                   **{name: answers[name][horizon] for name in NEURAL}}
            pairs = check_rows(with_averages(raw), series.values, horizon, check)
            found = margins(pairs)
            checks += validation_rows(site, horizon, pairs, found, COMPARED, SERVICE)
            adapted_checks += validation_rows(site, horizon, pairs, found, ("adapte", TWIN), "zero_shot")
            raw = with_averages({**raw, SERVICE: service_answers(late, every, asked)})
            for name, table in raw.items():
                for origin in test:
                    if origin in table:
                        raw_test.setdefault(name, {})[origin, horizon] = table[origin]
                        final[name][origin, horizon] = widen(table[origin], found[name])
        models = {**BASELINES, FULL: by_origin(final[SERVICE]), **{name: by_origin(final[name]) for name in COMPARED}}
        validation, _ = rolling_origin(series, BASELINES, horizons, parts["validation"], context=context)
        chosen = champions(validation, horizons, context)
        rows, _ = rolling_origin(series, models, horizons, test, context=context)
        loose = {name: by_origin(raw_test[name]) for name in COMPARED}
        raw_rows, _ = rolling_origin(series, loose, horizons, test, context=context)
        lora_models = {FULL: models["zero_shot"], "adapte": models["adapte"], TWIN: models[TWIN]}
        lora_rows, _ = rolling_origin(series, lora_models, horizons, test, context=context)
        whole = set(complete_origins(series, test, context))
        for mode in MODES:
            keep = [r for r in rows if mode == MODES[1] or r.origin in whole]
            cases += [{"site": site, "mode": mode, **c} for c in compare(keep, models, horizons, context)]
            adapted += [{"site": site, "mode": mode, **c} for c in compare(
                [r for r in lora_rows if mode == MODES[1] or r.origin in whole], lora_models, horizons, context)]
            covered += [{"site": site, "mode": mode, "calibrated": state, **c}
                        for state, found in ((True, keep), (False, [r for r in raw_rows if mode == MODES[1] or
                                                                    r.origin in whole]))
                        for c in coverage(found, (FULL, *COMPARED))]
            control[mode].update(against_champion(site, FULL, keep, chosen, horizons, context))
            if mode == MODES[0]:
                neural_control.update(against_champion(site, "zero_shot", keep, chosen, horizons, context))
    gaps = {mode: reference_gap(control[mode], limited(report, "lightgbm", horizons))
            for mode, report in (expected or {}).items()}
    if any(gap > TOLERANCE for gap in gaps.values()):
        raise ValueError(f"Le modèle de service ne retrouve pas le comparatif de référence : {gaps}")
    if neural:
        gaps["chronos2"] = reference_gap(neural_control, limited(neural, "chronos2", horizons))
        if gaps["chronos2"] > NEURAL_TOLERANCE:
            raise ValueError(f"Chronos-2 ne retrouve pas le comparatif de référence : {gaps}")
    return {"reference_gap": gaps, "splits": {k: [v.start, v.stop] for k, v in parts.items()}, "cases": cases,
            "validation": checks, "coverage": covered,
            "adaptation": {"cases": adapted, "validation": adapted_checks}}


def against_champion(site, name, rows, chosen, horizons, context):
    models = {**BASELINES, name: None}
    common = pair_by_horizon([r for r in rows if r.model in models], models, horizons, context)
    return {(site, v["horizon"]): v for v in versus_champion(chosen, common, [name], horizons)}


def limited(report, model, horizons):
    """Comparatif publié, réduit à un modèle et aux horizons du service."""
    return {"results": [{**r, "versus_champion": [v for v in r["versus_champion"]
                                                  if v["model"] == model and v["horizon"] in horizons]}
                        for r in report["results"]]}


class Asked:
    """Chronos-2 interrogé une fenêtre à la fois. Les trois horizons sortent du même calcul, gardé en mémoire."""

    def __init__(self, pipeline, horizons):
        self.pipeline, self.horizons, self.known = pipeline, horizons, {}

    def __call__(self, window, horizon):
        if window not in self.known:
            self.known[window] = {h: p for h, (p,) in lora.predict(self.pipeline, [window], self.horizons).items()}
        return self.known[window][horizon]


class Replayed:
    """Un modèle présenté au rejeu comme un paquet de service : mêmes contextes, mêmes abstentions."""

    def __init__(self, name, metric, parts, asked, found, data_until, context=CONTEXT):
        self.name, self.metric, self.parts, self.asked = name, metric, parts, asked
        self.found, self.data_until, self.context = found, data_until, context

    def raw(self, site, window, origin, horizon):
        source = self.name.removeprefix("moyenne_")
        neural = self.asked[source](window, horizon) if source in self.asked else None
        if neural is not None and source == self.name:
            return neural
        deltas = self.parts[site, horizon].deltas(np.asarray([features(window, horizon, origin)], dtype=float))
        own = assemble(window[-1], [d[0] for d in deltas])
        return own if neural is None else averaged(own, neural)

    def predict(self, snapshot, generated_at, horizon):
        _, reason = reference(snapshot, generated_at, horizon, "persistence-v1")
        if reason:
            return None, reason
        site = snapshot["site"]
        if snapshot["metric"] != self.metric or (site, horizon) not in self.parts:
            return None, "model_not_trained"
        window = tuple(reversed(snapshot["hourly_lags"][:self.context]))
        origin = datetime.fromisoformat(snapshot["origin_at"])
        return widen(self.raw(site, window, origin, horizon), self.found[site, horizon][self.name]), None


def prepare(own, pipelines, metric, until, horizons=SERVICE_HORIZONS, context=CONTEXT, **options):
    """Modèles du rejeu, appris sur ce qui était publié à `until`, et leurs erreurs de contrôle."""
    parts, found, checks, adapted = {}, {}, [], []
    for site, series in own.items():
        stages = Stages.of(*splits(len(series.values), max(horizons)))
        check = range(stages.middle, stages.stop)
        answers = {name: neural_answers(pipelines[name], series, check, horizons, context) for name in NEURAL}
        for horizon in horizons:
            learnt = site_rows(series, series.start, stages.stop, horizon, context)
            early, parts[site, horizon] = service_parts(learnt, stages, **options)
            pairs = check_rows(with_averages({
                SERVICE: service_answers(early, learnt, stages.masks(learnt.origins)[2]),
                **{name: answers[name][horizon] for name in NEURAL}}), series.values, horizon, check)
            found[site, horizon] = margins(pairs)
            checks += validation_rows(site, horizon, pairs, found[site, horizon], COMPARED, SERVICE)
            adapted += validation_rows(site, horizon, pairs, found[site, horizon], ("adapte", TWIN), "zero_shot")
    asked = {name: Asked(pipelines[name], horizons) for name in NEURAL}
    return ({name: Replayed(name, metric, parts, asked, found, until, context) for name in (SERVICE, *COMPARED)},
            checks, adapted)


def period_series(sources, metric, until, db):
    """Séries d'une mesure et leurs étapes : archives seules, ou tout ce qui était publié à `until`."""
    everyone, excluded, _ = load_archives(sources, metric, archive_sites(sources), ZONE)
    own = {site: everyone.pop(site) for site in SITES}
    if until is None:
        parts = temporal_split(len(own[SITES[0]].values), purge=PURGE)
        return own, everyone, Stages.of(parts["train"], parts["validation"]), excluded
    found, _ = real_series(sources, db, until)
    own = {site: s for (site, name), s in found.items() if name == metric}
    everyone = {site: known for site, s in everyone.items() if (known := known_at(s, until))}
    return own, everyone, Stages.of(*splits(len(own[SITES[0]].values), max(SERVICE_HORIZONS))), excluded


def load_metric(sources, until, metric):
    from ml.evaluation.prospective import opened

    if until is None:
        return period_series(sources, metric, None, None)
    with opened(None) as db:
        return period_series(sources, metric, until, db)


def base_pipeline(folder, device):
    from ml.deep.challengers import Challenger

    return Challenger.load("chronos2", folder, device).model


def about(args, **extra):
    """Provenance du rapport : données, code, poids d'origine. Les réglages du modèle commun ne servent pas ici."""
    from ml.deep.challengers import CHECKPOINTS

    spec = json.loads(CHECKPOINTS.read_text(encoding="utf-8"))["chronos2"]
    return {**{k: v for k, v in provenance(args, **extra).items() if k != "common_params"}, "code": _code(),
            "checkpoint": {k: spec[k] for k in ("repository", "revision", "weights_sha256")}}


def scope_of(until):
    return "archives" if until is None else "rejeu"


def learn(args, parser):
    started = time.perf_counter()
    until = as_utc(args.until) if args.until else None
    with ProcessPoolExecutor(len(METRICS)) as pool:
        loaded = list(pool.map(partial(load_metric, args.archives, until), METRICS))
    inputs, windows, stages = [], [], {}
    for metric, (own, others, stage, _) in zip(METRICS, loaded):
        start, everyone = own[SITES[0]].start, [*own.values(), *(s for _, s in sorted(others.items()))]
        inputs += lora.training_inputs(everyone, start, stage.train_stop)
        windows += lora.stopping_windows(everyone, start, stage.start, stage.middle)
        stages[metric] = {"start": start.isoformat(), "train_stop": stage.train_stop, "first": stage.start,
                          "middle": stage.middle, "stop": stage.stop}
    pipeline, runs, scope = base_pipeline(args.checkpoint, args.device), [], scope_of(until)

    def one(rate, seed):
        name = f"{scope}_{rate:g}_{seed}"
        _, record = lora.fit(pipeline, inputs, windows, args.adapters / name, rate=rate, seed=seed,
                             max_steps=args.steps)
        print(json.dumps({"adaptateur": name, "meilleur": record["best"], "secondes": record["seconds"]}), flush=True)
        runs.append({"name": name, **record})
        return record

    if until is None:
        first = {rate: one(rate, SEEDS[0]) for rate in RATES}
        chosen = min(RATES, key=lambda rate: first[rate]["best"]["eval_loss"])
    else:
        # Le taux vient des archives : le rejeu ne sert à régler rien.
        chosen = json.loads((args.out / f"adaptation_{scope_of(None)}.json").read_text(encoding="utf-8"))["rate"]
        one(chosen, SEEDS[0])
    one(chosen, SEEDS[1])
    args.metric = list(METRICS)
    save(args, f"adaptation_{scope}.json", about(
        args, scope=scope, until=until.isoformat() if until else None, rate=chosen, stages=stages, runs=runs,
        adapted={"adapte": f"{scope}_{chosen:g}_{SEEDS[0]}", TWIN: f"{scope}_{chosen:g}_{SEEDS[1]}"},
        batch=lora.BATCH, max_steps=args.steps, length=lora.LENGTH, device=args.device,
        versions={name: version(name) for name in ("torch", "chronos-forecasting", "transformers", "peft")}), started)
    return 0


def pipelines(args, scope):
    """Chronos-2 et ses deux adaptateurs, dont les empreintes doivent être celles du relevé d'apprentissage."""
    report = json.loads((args.out / f"adaptation_{scope}.json").read_text(encoding="utf-8"))
    loaded = {"zero_shot": base_pipeline(args.checkpoint, args.device)}
    for name, folder in report["adapted"].items():
        path = args.adapters / folder / "finetuned-ckpt"
        if lora.fingerprint(path) != next(r["adapter"] for r in report["runs"] if r["name"] == folder):
            raise ValueError(f"L'adaptateur {folder} n'est pas celui du relevé d'apprentissage.")
        loaded[name] = lora.load_adapted(path, args.checkpoint, args.device)
    return loaded


def run(args, parser):
    started = time.perf_counter()
    own, _, _, excluded = period_series(args.archives, args.metric, None, None)
    read = lambda path: json.loads(path.read_text(encoding="utf-8"))
    expected = {m: read(args.reference / m / args.metric / "backtest.json") for m in MODES} if args.reference else None
    neural = read(args.neural / args.metric / "backtest.json") if args.neural else None
    result = measure(own, pipelines(args, scope_of(None)), expected=expected, neural=neural)
    save(args, f"{args.metric}.json", about(args, excluded_ambiguous_local_hours=excluded, **result), started)
    return 0


def run_replay(args, parser):
    from ml.evaluation.prospective import opened

    started = time.perf_counter()
    start, end = as_utc(args.start), as_utc(args.end)
    with opened(args.copy) as db:
        found, _ = real_series(args.archives, db, start)
        own = {site: s for (site, metric), s in found.items() if metric == args.metric}
        models, checks, adapted = prepare(own, pipelines(args, scope_of(start)), args.metric, start)
        cases, _ = replay(db, models.pop(SERVICE), SITES, SERVICE_HORIZONS, start, end, others=models)
    save(args, f"rejeu_{args.metric}.json", about(
        args, start=start.isoformat(), end=end.isoformat(), copy=args.copy.name if args.copy else None,
        validation=checks, cases=replayed_cases(cases, args.metric, COMPARED),
        adaptation={"validation": adapted,
                    "cases": replayed_cases(cases, args.metric, ("adapte", TWIN), "zero_shot")}), started)
    return 0


def summarize_folder(args, parser):
    read = lambda path: json.loads(path.read_text(encoding="utf-8"))
    archives = [read(args.out / f"{m}.json") for m in METRICS]
    paths = [args.out / f"rejeu_{m}.json" for m in METRICS]
    replays = [read(p) for p in paths] if all(p.exists() for p in paths) else []
    inner = lambda reports: [{"metric": r["metric"], **r["adaptation"]} for r in reports]
    summary = {"adaptation": summarize(inner(archives), inner(replays), ("adapte",), ("adapte", TWIN)),
               "service": summarize(archives, replays, CANDIDATES, COMPARED),
               "coverage": [{"model": SERVICE if name == FULL else name, "horizon": h, "calibrated": state,
                             "coverage": mean([c["coverage"] for r in archives for c in r["coverage"]
                                               if (c["model"], c["horizon"], c["calibrated"], c["mode"]) ==
                                               (name, h, state, MODES[0])])}
                            for name in (FULL, *COMPARED) for state in (False, True) for h in SERVICE_HORIZONS
                            if state or name != FULL]}
    (args.out / "synthese.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    for title, key in (("Adaptation face à Chronos-2 tel quel", "adaptation"), ("Candidats face au service", "service")):
        print(f"## {title}\n\n{tables(summary[key])}\nDécision : {summary[key]['decision']}\n")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, action in (("learn", learn), ("run", run), ("replay", run_replay), ("summary", summarize_folder)):
        sub = commands.add_parser(name)
        sub.set_defaults(action=action)
        sub.add_argument("--out", type=Path, required=True)
        if name == "summary":
            continue
        sub.add_argument("--archives", nargs="+", type=parse_archive, required=True)
        sub.add_argument("--allow-real-data", action="store_true")
        sub.add_argument("--adapters", type=Path, default=Path("data/models/lora"))
        sub.add_argument("--checkpoint", type=Path, default=Path("data/models/chronos2"))
        sub.add_argument("--device", default="cuda")
        if name == "learn":
            sub.add_argument("--until", type=datetime.fromisoformat)
            sub.add_argument("--steps", type=int, default=lora.MAX_STEPS)
            continue
        sub.add_argument("--metric", choices=METRICS, required=True)
        if name == "run":
            sub.add_argument("--reference", type=Path)
            sub.add_argument("--neural", type=Path)
        else:
            sub.add_argument("--copy", type=Path)
            sub.add_argument("--start", type=datetime.fromisoformat, required=True)
            sub.add_argument("--end", type=datetime.fromisoformat, required=True)
    args = parser.parse_args(argv)
    if args.command != "summary" and not args.allow_real_data:
        parser.error("Archives réelles : ajouter --allow-real-data après qualification de la source.")
    return args.action(args, parser)


if __name__ == "__main__":
    raise SystemExit(main())
