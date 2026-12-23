import { useMemo } from "react";
import { ChevronRight, LockKeyhole } from "lucide-react";
import {
  abstentionText,
  historyFor,
  metrics,
  recentRange,
  request,
  siteLabel,
  METRICS,
  type Coverage,
  type ForecastItem,
  type ForecastList,
  type Latest,
  type Metric,
} from "../data";
import { EChart } from "../charts/EChart";
import { describeTrace, traceOption } from "../charts/trace";
import { axisMax, HOUR, isStale, MINUTE, SEALED_MS } from "../charts/time";
import { useChartTokens, useReducedMotion } from "../design/theme";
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
  evaluationTag,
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
        { metric, from: recentRange(2, Date.now()).from, limit: "600" },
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

  const items = list.data?.items ?? [];
  const sealedAll = items.filter((f) => f.evaluation_status === "awaiting_target");
  const latestRun = sealedAll.reduce((m, f) => (f.generated_at > m ? f.generated_at : m), "");
  const sealed = sealedAll.filter((f) => f.generated_at === latestRun);
  const pastWindow = now - 48 * HOUR;
  const opened = items.filter(
    (f) => f.evaluation_status !== "awaiting_target" && Date.parse(f.target_at) >= pastWindow && f.actual !== null,
  );
  // La persistance d'abord : c'est la référence du service tant qu'aucun champion n'est désigné.
  const models = [...new Set(sealed.map((f) => f.model_version))].sort(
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
      <PageHead verb="Anticiper" title="Prévisions scellées">
        <p>
          Chaque prévision est scellée avant son échéance, puis décachetée lorsque le relevé publié permet de la vérifier.
          Les horizons sont discrets : une lame par échéance, aucune surface ne les relie.
        </p>
      </PageHead>

      <div className="controls">
        <Segmented
          label="Site"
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
          label="Indicateur"
          value={metric}
          options={METRICS.map((m) => ({ value: m, label: metrics[m].menu }))}
          onChange={(m) => replaceQuery(route, { m: m === "patients_waiting" ? null : m })}
        />
        {models.length > 1 ? (
          <Segmented
            label="Modèle"
            value={model ?? ""}
            options={models.map((m) => ({ value: m, label: m }))}
            onChange={(m) => replaceQuery(route, { modele: m })}
          />
        ) : null}
      </div>
      <ReadError message={list.error ?? history.error} at={list.failedAt ?? history.failedAt} zone={zone} />

      <div className="anticiper-grille">
        <figure className="trace bloc">
          {history.loading && !points.length ? <Skeleton height={340} /> : <EChart option={option} height={340} />}
          <figcaption>
            {describeTrace(label, metric, visible, zone, `${span} dernières heures`, shownSealed.length)}{" "}
            {stale && fold !== null
              ? `Aucune nouvelle émission : la source est périmée depuis ${duration(minutes)}.`
              : ""}
          </figcaption>
          {!gated ? (
            <label className="case-a-cocher">
              <input
                type="checkbox"
                checked={unsealed}
                onChange={(e) => replaceQuery(route, { d: e.target.checked ? "1" : null })}
              />{" "}
              Afficher les prévisions décachetées des 48 dernières heures
            </label>
          ) : null}
        </figure>

        <aside className="talon bloc" aria-label="Prévision en cours">
          {list.loading ? (
            <Skeleton height={200} label="Lecture du registre…" />
          ) : gated ? (
            <div className="scelle-vide">
              <LockKeyhole aria-hidden size={22} />
              <p className="empty-title">Registre ouvert. Aucune prévision réelle n’a encore été émise.</p>
              <p>
                Les émissions commencent après la revue G1 : journaux du collecteur, lacunes et couverture par site. Aucune
                prévision n’est inventée en attendant.
              </p>
              <a className="bouton bouton--plein" href={href("/verifier/preuves/demo")}>
                Voir la démonstration synthétique
              </a>
            </div>
          ) : shownSealed.length ? (
            <SealedCard forecasts={shownSealed} zone={zone} now={now} metric={metric} />
          ) : (
            <Empty title="Aucune prévision scellée en cours pour ce site et cet indicateur." />
          )}
        </aside>
      </div>

      {gated ? (
        <section className="bloc">
          <h2 className="h3">Avancement de l’archive avant la revue G1</h2>
          <p className="muted">
            Critère de la recette S1 : une collecte continue et une couverture documentée par site. Les heures ci-dessous
            comptent les heures UTC avec au moins un lot publié.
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
                    {c?.first_observed_at ? ` · depuis le ${shortDate(c.first_observed_at, zone)}` : ""}
                  </span>
                </li>
              );
            })}
          </ul>
        </section>
      ) : featured ? (
        <section className="bloc">
          <h2 className="h3">En fréquences (+{featured.horizon_h} h)</h2>
          <DixPastilles q10={featured.q10} q90={featured.q90} />
          <p className="muted">
            La couverture réellement mesurée de l’intervalle est publiée dans{" "}
            <a href={href("/verifier", { site: site?.id, m: metric })}>Vérifier › Validation</a>, avec son effectif n.
          </p>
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
}: {
  forecasts: ForecastItem[];
  zone: string;
  now: number;
  metric: Metric;
}) {
  const first = forecasts[0];
  const sorted = [...forecasts].sort((a, b) => a.horizon_h - b.horizon_h);
  const unit = metric === "occupancy_pct" ? " %" : "";
  // Les références donnent un point sans intervalle : ses deux colonnes resteraient vides.
  const interval = forecasts.some((f) => f.q10 !== null || f.q90 !== null);
  return (
    <div className="scelle">
      <p className="eyebrow">Prévision en cours</p>
      <p>
        <StatusTag kind="sealed" detail={`à ${clock(first.generated_at, zone)}`} />{" "}
        <StatusTag kind={first.status === "qualified" ? "qualified" : "experimental"} />
      </p>
      <p className="muted">
        Cutoff : relevés connus à {clock(first.cutoff_at, zone)} · modèle {first.model_version}
      </p>
      <div className="table-scroll">
        <table className="table-scelle">
          <thead>
            <tr>
              <th scope="col">Horizon</th>
              <th scope="col">Échéance</th>
              {interval ? <th scope="col">q10</th> : null}
              <th scope="col">{interval ? "Médiane" : "Prévu"}</th>
              {interval ? <th scope="col">q90</th> : null}
              <th scope="col">Base</th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((f) => (
              <tr key={f.id}>
                <th scope="row">
                  <a href={href("/verifier/preuves/" + f.id)}>+{f.horizon_h} h</a>
                </th>
                <td className="num">{clock(f.target_at, zone)}</td>
                {f.status === "abstained" ? (
                  <td colSpan={interval ? 4 : 2}>
                    <StatusTag kind="abstained" detail={abstentionText(f.abstention_reason)} />
                  </td>
                ) : (
                  <>
                    {interval ? <td className="num">{num(f.q10, 0)}</td> : null}
                    <td className="num">
                      <strong>{num(f.point, 0) + (f.point !== null ? unit : "")}</strong>
                    </td>
                    {interval ? <td className="num">{num(f.q90, 0)}</td> : null}
                    <td className="num">{num(f.baseline, 0)}</td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">
        Base = baseline naïve inscrite au même registre. Échéance dans{" "}
        {duration((Date.parse(sorted[0].target_at) - now) / MINUTE)} pour +{sorted[0].horizon_h} h.
      </p>
      <p className="muted">
        {sorted.map((f) => (
          <span key={f.id}>
            <StatusTag kind={evaluationTag(f.evaluation_status)} label={`+${f.horizon_h} h`} />{" "}
          </span>
        ))}
      </p>
      <a className="lien" href={href("/verifier/preuves/" + first.id)}>
        Ouvrir la fiche de preuve <ChevronRight aria-hidden size={14} />
      </a>
      <p className="muted">Émise le {stamp(first.generated_at, zone)}.</p>
    </div>
  );
}
