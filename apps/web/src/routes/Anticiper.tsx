import { useMemo } from "react";
import { LockKeyhole } from "lucide-react";
import {
  abstentionText,
  historyFor,
  metrics,
  recentRange,
  request,
  siteLabel,
  METRICS,
  type Coverage,
  type ForecastBrief,
  type ForecastList,
  type Latest,
  type Metric,
  type MetricList,
} from "../data";
import { EChart } from "../charts/EChart";
import { describeTrace, traceOption } from "../charts/trace";
import { axisMax, HOUR, isStale, MINUTE, SEALED_MS } from "../charts/time";
import { useChartTokens, useReducedMotion } from "../design/theme";
import { amount, errorText, modelName, REFERENCE, typicalError, type TypicalError } from "../lib/clair";
import { clock, duration, num, shortDate, stamp } from "../lib/format";
import { href, replaceQuery } from "../lib/router";
import {
  DixPastilles,
  Empty,
  PageHead,
  ReadError,
  Segmented,
  SiteMark,
  Skeleton,
  StatusTag,
} from "../components/ui";
import { useNow, useResource } from "../useResource";
import type { ViewProps } from "./common";

export function Anticiper({ route, territory, sites, zone }: ViewProps) {
  const t = useChartTokens();
  const reduced = useReducedMotion();
  const now = useNow(30_000);
  const siteId = route.query.get("site") ?? sites[0]?.id;
  const site = sites.find((s) => s.id === siteId) ?? sites[0];
  const metric = (METRICS as string[]).includes(route.query.get("m") ?? "") ? (route.query.get("m") as Metric) : "patients_waiting";
  const unsealed = route.query.get("d") === "1";

  const list = useResource(
    site ? `fc|${site.id}|${metric}` : null,
    (signal) =>
      request<ForecastList>(
        "/sites/" + encodeURIComponent(site!.id) + "/forecasts",
        // La page montre les échéances des 48 dernières heures et celles à venir.
        { metric, from: recentRange(2, Date.now()).from, limit: "600", brief: "true" },
        { signal },
      ),
    { refreshMs: 2 * 60_000 },
  );
  const latest = useResource(
    site ? "latest|" + site.id : null,
    (signal) => request<Latest>("/sites/" + encodeURIComponent(site!.id) + "/latest", {}, { signal }),
    { refreshMs: 60_000 },
  );
  const history = useResource(
    site ? `hist|${site.id}|${metric}|2` : null,
    async (signal) => {
      const end = Date.now();
      return { end, points: await historyFor(site!, metric, recentRange(2, end), signal) };
    },
    { refreshMs: 5 * 60_000 },
  );
  const coverage = useResource("cov|" + territory.id, (signal) =>
    request<{ items: Coverage[] }>("/archive/coverage", { territory: territory.id }, { signal }),
  );

  const measures = useResource(`metrics||${metric}`, (signal) =>
    request<MetricList>("/validation/metrics", { metric }, { signal }),
  );

  const items = list.data?.items ?? [];
  const sealedAll = items.filter((f) => f.evaluation_status === "awaiting_target");
  const latestRun = sealedAll.reduce((m, f) => (f.generated_at > m ? f.generated_at : m), "");
  const sealed = sealedAll.filter((f) => f.generated_at === latestRun);
  const pastWindow = now - 48 * HOUR;
  const opened = items.filter(
    (f) => f.evaluation_status !== "awaiting_target" && Date.parse(f.target_at) >= pastWindow && f.actual !== null,
  );
  // La persistance d'abord : c'est la référence du service tant qu'aucun champion n'est désigné.
  // Sans prévision en cours (source muette), les prévisions passées disent quels modèles montrer.
  const models = [...new Set((sealed.length ? sealed : opened).map((f) => f.model_version))].sort(
    (a, b) => Number(b === "persistence-v1") - Number(a === "persistence-v1") || a.localeCompare(b),
  );
  const model = route.query.get("modele") && models.includes(route.query.get("modele")!) ? route.query.get("modele")! : models[0];
  const shownSealed = sealed.filter((f) => f.model_version === model);
  const shown = unsealed ? [...shownSealed, ...opened.filter((f) => f.model_version === model)] : shownSealed;
  const fold = latest.data ? Date.parse(latest.data.observed_at) : null;
  const end = history.data?.end ?? now;
  const minutes = fold !== null ? (now - fold) / MINUTE : null;
  const stale = isStale(minutes);
  const points = history.data?.points ?? [];
  const yMax = axisMax(
    [...points.map((p) => p.value), ...shown.flatMap((f) => [f.q90, f.point, f.actual])],
    metric === "occupancy_pct",
  );
  const label = site ? siteLabel(site) : "";
  // La fenêtre s'élargit à 48 h quand on affiche les prévisions décachetées de 48 h.
  const span = unsealed ? 48 : 24;
  const visible = points.filter((p) => Date.parse(p.observed_at) >= end - span * HOUR);
  const archiveStart = coverage.data?.items.find((c) => c.site_id === site?.id)?.first_observed_at ?? null;
  const option = useMemo(
    () =>
      traceOption({
        points,
        metric,
        zone,
        t,
        start: end - span * HOUR,
        end: Math.max(end, fold ?? end) + SEALED_MS,
        now,
        fold,
        stale,
        yMax,
        forecasts: shown,
        motion: !reduced,
        label,
        archiveStart: archiveStart ? Date.parse(archiveStart) : null,
      }),
    [points, metric, zone, t, end, fold, stale, yMax, shown.map((f) => f.id).join(), reduced, label, archiveStart, span, Math.floor(now / MINUTE)],
  );
  const gated = list.data?.status === "awaiting_g1";
  const featured = shownSealed.find((f) => f.horizon_h === 3) ?? shownSealed[0];

  return (
    <div className="page anticiper">
      <PageHead title="Et dans les prochaines heures ?">
        <p>
          Voici ce qui est prévu pour chaque hôpital. Chaque prévision est enregistrée à l'avance et ne peut plus être
          changée : on verra ensuite si elle était juste.
        </p>
      </PageHead>

      <div className="controls">
        <Segmented
          label="Hôpital"
          value={site?.id ?? ""}
          options={sites.map((s, i) => ({
            value: s.id,
            label: (
              <>
                <SiteMark index={i} /> {siteLabel(s)}
              </>
            ),
          }))}
          onChange={(id) => replaceQuery(route, { site: id })}
        />
        <Segmented
          label="Montrer"
          value={metric}
          options={METRICS.map((m) => ({ value: m, label: metrics[m].menu }))}
          onChange={(m) => replaceQuery(route, { m: m === "patients_waiting" ? null : m })}
        />
        {models.length > 1 ? (
          <details className="options" open={route.query.get("modele") ? true : undefined}>
            <summary>Changer de méthode</summary>
            <Segmented
              label="Méthode de calcul"
              value={model ?? ""}
              options={models.map((m) => ({ value: m, label: modelName(m) }))}
              onChange={(m) => replaceQuery(route, { modele: m === REFERENCE ? null : m })}
            />
          </details>
        ) : null}
      </div>
      <ReadError message={list.error ?? history.error} at={list.failedAt ?? history.failedAt} zone={zone} />

      <div className="anticiper-grille">
        <figure className="trace bloc">
          {history.loading && !points.length ? <Skeleton height={340} /> : <EChart option={option} height={340} />}
          <figcaption>
            Trait plein : chiffres publiés. Tirets : prévision.{" "}
            <span className="visually-hidden">
              {history.loading && !points.length
                ? "Lecture des chiffres..."
                : describeTrace(label, metric, visible, zone, `${span} dernières heures`, list.data ? shownSealed.length : null)}
            </span>{" "}
            {stale && fold !== null
              ? `Aucune nouvelle prévision : le ministère n'a rien publié depuis ${duration(minutes)}.`
              : ""}
          </figcaption>
          {!gated ? (
            <label className="case-a-cocher">
              <input
                type="checkbox"
                checked={unsealed}
                onChange={(e) => replaceQuery(route, { d: e.target.checked ? "1" : null })}
              />{" "}
              Montrer aussi les prévisions passées (48 heures)
            </label>
          ) : null}
        </figure>

        <aside className="talon bloc" aria-label="Prévision en cours">
          {list.loading ? (
            <Skeleton height={200} label="Lecture des prévisions..." />
          ) : gated ? (
            <div className="scelle-vide">
              <LockKeyhole aria-hidden size={22} />
              <p className="empty-title">Aucune prévision pour le moment.</p>
              <p>
                Il faut d'abord assez de chiffres publiés. Aucune prévision n'est inventée en attendant.
              </p>
              <a className="bouton bouton--plein" href={href("/verifier/preuves/demo")}>
                Voir un exemple fictif
              </a>
            </div>
          ) : shownSealed.length ? (
            <SealedCard
              forecasts={shownSealed}
              zone={zone}
              now={now}
              metric={metric}
              typical={(hours) => typicalError(measures.data?.items ?? [], model ?? REFERENCE, hours, site?.id)}
            />
          ) : (
            <Empty title="Aucune prévision en cours pour cet hôpital." />
          )}
        </aside>
      </div>

      {gated ? (
        <section className="bloc">
          <h2 className="h3">Chiffres déjà gardés</h2>
          <p className="muted">
            Nombre d'heures avec un chiffre publié, sur les sept derniers jours.
          </p>
          <ul className="avancement">
            {sites.map((s, i) => {
              const c = coverage.data?.items.find((r) => r.site_id === s.id);
              const ratio = c ? Math.min(1, c.hours_7d / 168) : 0;
              return (
                <li key={s.id}>
                  <span>
                    <SiteMark index={i} /> {siteLabel(s)}
                  </span>
                  <span className="barre" role="img" aria-label={`${c?.hours_7d ?? 0} heures couvertes sur 168`}>
                    <span style={{ width: `${ratio * 100}%` }} />
                  </span>
                  <span className="num">
                    {c?.hours_7d ?? 0} / 168 h
                    {c?.first_observed_at ? `, depuis le ${shortDate(c.first_observed_at, zone)}` : ""}
                  </span>
                </li>
              );
            })}
          </ul>
        </section>
      ) : featured && featured.q10 !== null ? (
        <section className="bloc">
          <h2 className="h3">Dans {featured.horizon_h} heures</h2>
          <DixPastilles q10={featured.q10} q90={featured.q90} />
        </section>
      ) : null}
    </div>
  );
}

function SealedCard({
  forecasts,
  zone,
  now,
  metric,
  typical,
}: {
  forecasts: ForecastBrief[];
  zone: string;
  now: number;
  metric: Metric;
  typical: (hours: number) => TypicalError | null;
}) {
  const first = forecasts[0];
  const sorted = [...forecasts].sort((a, b) => a.horizon_h - b.horizon_h);
  return (
    <div className="scelle">
      <h2 className="h3">Ce qui est prévu</h2>
      <p className="muted">
        {first.model_version === REFERENCE
          ? "On suppose que rien ne change : le dernier chiffre connu est donc répété à chaque heure. Plus l'heure est loin, plus on se trompe."
          : `Méthode : ${modelName(first.model_version).toLocaleLowerCase("fr-CA")}.`}{" "}
        Prévision enregistrée le {stamp(first.generated_at, zone)}.
      </p>
      <ol className="prevues">
        {sorted.map((f) => {
          const usual = typical(f.horizon_h);
          return (
            <li key={f.id}>
              <p className="muted">
                Vers {clock(f.target_at, zone)}, dans {duration((Date.parse(f.target_at) - now) / MINUTE)}
              </p>
              {f.status === "abstained" ? (
                <p>
                  <StatusTag kind="abstained" detail={abstentionText(f.abstention_reason)} />
                </p>
              ) : (
                <>
                  <p className="prevue-chiffre">{amount(f.point, metric)}</p>
                  {f.q10 !== null && f.q90 !== null ? (
                    <p className="muted">
                      Entre {num(f.q10, 0)} et {num(f.q90, 0)}, 8 fois sur 10
                    </p>
                  ) : null}
                </>
              )}
              {usual ? (
                <p className="muted">
                  Écart moyen jusqu'ici : {errorText(usual.error, metric)} ({num(usual.n, 0)} prévisions)
                </p>
              ) : null}
              <a href={href("/verifier/preuves/" + f.id)}>Voir la preuve</a>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
