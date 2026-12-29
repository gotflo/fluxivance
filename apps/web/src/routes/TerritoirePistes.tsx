import { useEffect, useMemo, useRef, useState } from "react";
import {
  historyFor,
  latestRevisions,
  metrics,
  recentRange,
  request,
  siteFullName,
  siteLabel,
  METRICS,
  type ForecastList,
  type Metric,
  type Point,
  type Site,
} from "../data";
import { EChart } from "../charts/EChart";
import { describeTrace, traceOption, valueText } from "../charts/trace";
import { axisMax, gapAreas, HOUR, MINUTE, SEALED_MS } from "../charts/time";
import { useChartTokens, useReducedMotion } from "../design/theme";
import { amount, changeText, habit, margin, nextForecast } from "../lib/clair";
import { clock, num, pct, stamp } from "../lib/format";
import { change3h, freshness, type LatestResult } from "../lib/latest";
import { href, replaceQuery } from "../lib/router";
import { Habitude, ReadError, Segmented, SiteMark, Skeleton, StatusTag } from "../components/ui";
import { useResource } from "../useResource";
import type { ViewProps } from "./common";

/** Pistes détaillées de l'accueil : trace observée, zone scellée, chiffres du dernier relevé. */
export default function TerritoirePistes({
  route,
  sites,
  zone,
  latest,
  coverageStart,
  typical,
  now,
}: Pick<ViewProps, "route" | "sites" | "zone"> & {
  latest: LatestResult[] | null;
  coverageStart: Record<string, number | null>;
  /** Écart moyen de la prévision, pour cette mesure, cet horizon et cet hôpital. */
  typical: (metric: Metric, horizon: number, site: string) => number | null;
  now: number;
}) {
  const t = useChartTokens();
  const reduced = useReducedMotion();
  const metric = (METRICS as string[]).includes(route.query.get("m") ?? "") ? (route.query.get("m") as Metric) : "patients_waiting";
  const days = route.query.get("f") === "7" ? 7 : 1;
  const own = route.query.get("e") === "propre";
  const table = route.query.get("v") === "tableau";
  const ids = sites.map((s) => s.id).join(",");

  const histories = useResource(
    ids ? `hist|${ids}|${metric}|${days}` : null,
    async (signal) => {
      const end = Date.now();
      const range = recentRange(days, end);
      const lists = await Promise.all(sites.map((s) => historyFor(s, metric, range, signal)));
      return { end, points: Object.fromEntries(sites.map((s, i) => [s.id, lists[i]])) as Record<string, Point[]> };
    },
    { refreshMs: 5 * 60_000 },
  );
  // Un mois d'archive, pour dire si le dernier chiffre ressemble à ceux de la même heure.
  const month = useResource(ids ? `mois|${ids}|${metric}` : null, async (signal) => {
    const range = recentRange(30, Date.now());
    const lists = await Promise.all(sites.map((s) => historyFor(s, metric, range, signal)));
    return Object.fromEntries(sites.map((s, i) => [s.id, lists[i]])) as Record<string, Point[]>;
  });
  const forecasts = useResource(
    ids ? `fc|${ids}|${metric}` : null,
    async (signal) => {
      const lists = await Promise.all(
        sites.map((s) =>
          request<ForecastList>("/sites/" + encodeURIComponent(s.id) + "/forecasts", { metric, limit: "60", brief: "true" }, { signal }),
        ),
      );
      return Object.fromEntries(sites.map((s, i) => [s.id, lists[i]])) as Record<string, ForecastList>;
    },
    { refreshMs: 5 * 60_000 },
  );

  // Mise en évidence brève d'un nouveau relevé (annonce polie pour les lecteurs d'écran).
  const seen = useRef<Record<string, string>>({});
  const [announce, setAnnounce] = useState("");
  const [fresh, setFresh] = useState<Record<string, boolean>>({});
  useEffect(() => {
    if (!latest) return;
    const changed: string[] = [];
    for (const r of latest) {
      const at = r.latest?.observed_at;
      if (!at) continue;
      if (seen.current[r.site.id] && seen.current[r.site.id] !== at) changed.push(r.site.id);
      seen.current[r.site.id] = at;
    }
    if (!changed.length) return;
    setAnnounce(
      "Nouveau relevé : " +
        changed
          .map((id) => {
            const r = latest.find((x) => x.site.id === id)!;
            return siteLabel(r.site) + ", " + clock(r.latest!.observed_at, zone);
          })
          .join(" ; "),
    );
    setFresh(Object.fromEntries(changed.map((id) => [id, true])));
    const timer = window.setTimeout(() => setFresh({}), 1600);
    return () => window.clearTimeout(timer);
  }, [latest, zone]);

  const end = histories.data?.end ?? now;
  const start = end - days * 24 * HOUR;
  const folds = Object.fromEntries((latest ?? []).map((r) => [r.site.id, r.latest ? Date.parse(r.latest.observed_at) : null]));
  const maxFold = Math.max(end, ...Object.values(folds).filter((v): v is number => v !== null));
  const right = maxFold + SEALED_MS;
  const sharedMax = useMemo(
    () => axisMax(Object.values(histories.data?.points ?? {}).flatMap((ps) => ps.map((p) => p.value)), metric === "occupancy_pct"),
    [histories.data, metric],
  );

  // La légende n'explique que ce qui est dessiné.
  const drawn = Object.values(histories.data?.points ?? {}).map(latestRevisions);
  const hasEmpty = drawn.some((ps) => ps.some((p) => p.value === null));
  const hasGap = drawn.some((ps) => gapAreas(ps.map((p) => Date.parse(p.observed_at))).length > 0);

  return (
    <section className="bloc pistes-bloc" aria-labelledby="pistes-titre">
      <h2 id="pistes-titre" className="visually-hidden">
        Hôpital par hôpital
      </h2>
      <div className="controls" role="group" aria-label="Réglages">
        <Segmented
          label="Montrer"
          value={metric}
          options={METRICS.map((m) => ({ value: m, label: metrics[m].menu }))}
          onChange={(m) => replaceQuery(route, { m: m === "patients_waiting" ? null : m })}
        />
        <details className="options" open={days === 7 || own || table || undefined}>
          <summary>Plus d'options</summary>
          <div className="controls">
            <Segmented
              label="Période"
              value={days}
              options={[
                { value: 1, label: "24 heures" },
                { value: 7, label: "7 jours" },
              ]}
              onChange={(d) => replaceQuery(route, { f: d === 1 ? null : d })}
            />
            <Segmented
              label="Hauteur des courbes"
              value={own ? "propre" : "commune"}
              options={[
                { value: "commune", label: "La même partout" },
                { value: "propre", label: "Selon l'hôpital" },
              ]}
              onChange={(e) => replaceQuery(route, { e: e === "commune" ? null : e })}
            />
            <Segmented
              label="Affichage"
              value={table ? "tableau" : "graphique"}
              options={[
                { value: "graphique", label: "Courbes" },
                { value: "tableau", label: "Tableau" },
              ]}
              onChange={(v) => replaceQuery(route, { v: v === "graphique" ? null : v })}
            />
          </div>
        </details>
      </div>
      <p className="visually-hidden" aria-live="polite">
        {announce}
      </p>
      <ReadError message={histories.error} at={histories.failedAt} zone={zone} />
      <ol className="pistes">
        {sites.map((site, index) => {
          const result = latest?.find((r) => r.site.id === site.id);
          const points = histories.data?.points[site.id] ?? [];
          const list = forecasts.data?.[site.id];
          const sealed = (list?.items ?? []).filter(
            (f) => f.evaluation_status === "awaiting_target" && Date.parse(f.target_at) > end,
          );
          const latestRun = sealed.reduce((m, f) => (f.generated_at > m ? f.generated_at : m), "");
          const run = sealed.filter((f) => f.generated_at === latestRun);
          // Une seule méthode par piste : la persistance, ou la première disponible. Les autres se comparent dans Anticiper.
          const method = run.some((f) => f.model_version === "persistence-v1") ? "persistence-v1" : run[0]?.model_version;
          const shown = run.filter((f) => f.model_version === method);
          return (
            <Piste
              key={site.id}
              site={site}
              index={index}
              result={result}
              points={points}
              loading={histories.loading || !latest}
              metric={metric}
              zone={zone}
              now={now}
              start={start}
              end={right}
              yMax={own ? axisMax(points.map((p) => p.value), metric === "occupancy_pct") : sharedMax}
              forecasts={shown}
              month={month.data?.[site.id] ?? null}
              typical={(horizon) => typical(metric, horizon, site.id)}
              archiveStart={coverageStart[site.id] ?? null}
              gated={list?.status === "awaiting_g1"}
              table={table}
              fresh={!!fresh[site.id]}
              tokens={t}
              motion={!reduced}
              days={days}
            />
          );
        })}
      </ol>
      {table ? null : (
        <p className="legende" aria-label="Légende des courbes">
          <span className="leg leg-obs">Chiffre publié</span>
          <span className="leg leg-fold">Dernier chiffre publié</span>
          <span className="leg leg-fc">Prévision</span>
          {hasEmpty ? <span className="leg leg-vide">Le ministère a laissé la case vide</span> : null}
          {hasGap ? <span className="leg leg-gap">Aucun relevé reçu</span> : null}
        </p>
      )}
    </section>
  );
}

function Piste({
  site,
  index,
  result,
  points,
  loading,
  metric,
  zone,
  now,
  start,
  end,
  yMax,
  forecasts,
  month,
  typical,
  archiveStart,
  gated,
  table,
  fresh,
  tokens,
  motion,
  days,
}: {
  site: Site;
  index: number;
  result: LatestResult | undefined;
  points: Point[];
  loading: boolean;
  metric: Metric;
  zone: string;
  now: number;
  start: number;
  end: number;
  yMax: number;
  forecasts: ForecastList["items"];
  month: Point[] | null;
  typical: (horizon: number) => number | null;
  archiveStart: number | null;
  gated: boolean;
  table: boolean;
  fresh: boolean;
  tokens: ReturnType<typeof useChartTokens>;
  motion: boolean;
  days: number;
}) {
  const state = freshness(result, now);
  const latest = result?.latest ?? null;
  const fold = latest ? Date.parse(latest.observed_at) : null;
  const label = siteLabel(site);
  const option = useMemo(
    () =>
      traceOption({
        points,
        metric,
        zone,
        t: tokens,
        start,
        end,
        now,
        fold,
        stale: state.kind === "stale",
        yMax,
        forecasts,
        compact: true,
        motion,
        label,
        archiveStart,
      }),
    // `now` avance toutes les 30 s ; la trace ne dépend que de la minute.
    [points, metric, zone, tokens, start, end, Math.floor(now / MINUTE), fold, state.kind, yMax, forecasts, motion, label, archiveStart],
  );
  const caption = describeTrace(label, metric, points, zone, days === 1 ? "24 dernières heures" : "7 derniers jours", forecasts.length);
  const delta = change3h(points);
  const values = latest?.values ?? {};
  const rows = latestRevisions(points).slice(-24).reverse();
  const usual = habit(month ?? [], latest?.observed_at, latest?.values[metric], zone);
  const next = nextForecast(forecasts, now);
  const gap = next ? typical(next.horizon_h) : null;

  return (
    <li className={"piste" + (state.kind === "stale" ? " piste--perimee" : "")}>
      <div className="piste-identite">
        <h2>
          <a href={href("/observer/" + site.id)}>
            <SiteMark index={index} /> {label}
          </a>
        </h2>
        <p className="piste-nom">{siteFullName(site)}</p>
        {state.kind === "fresh" || state.kind === "pending" ? null : <StatusTag kind={state.kind} detail={state.detail} />}
      </div>
      <div className="piste-valeurs">
        {latest ? (
          <>
            <p className={"valeur" + (fresh ? " valeur--nouvelle" : "")}>
              {metric === "occupancy_pct" ? (
                <span className="num">{pct(values[metric], 0)}</span>
              ) : (
                <span className="num">{num(values[metric], 0)}</span>
              )}
              <span className="unite">
                {" "}
                {typeof values[metric] !== "number" ? "aucun chiffre publié" : metrics[metric].phrase}
              </span>
            </p>
            <ul className="faits">
              {usual ? (
                <li>
                  <Habitude usual={usual} metric={metric} />
                </li>
              ) : null}
              {delta !== null ? <li>{changeText(delta, metric)}</li> : null}
              {next ? (
                <li>
                  <a href={href("/anticiper", { site: site.id })}>
                    Prévu vers {clock(next.target_at, zone)} : {amount(next.point, metric)} si rien ne change
                  </a>
                  {gap === null ? null : <span className="muted"> ({margin(gap, metric)})</span>}
                </li>
              ) : null}
            </ul>
            <a className="lien" href={href("/observer/" + site.id)}>
              Voir cet hôpital
            </a>
          </>
        ) : (
          <p className="muted">{result?.error ? "Lecture impossible." : result?.missing ? "Aucun chiffre publié." : "..."}</p>
        )}
      </div>
      <figure className="piste-trace">
        {loading && !points.length ? (
          <Skeleton height={150} />
        ) : table ? (
          <div className="table-scroll">
            <table className="table-mini">
              <caption className="visually-hidden">{caption}</caption>
              <thead>
                <tr>
                  <th scope="col">Heure</th>
                  <th scope="col">{metrics[metric].menu}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((p) => (
                  <tr key={p.observed_at}>
                    <td>
                      <time dateTime={p.observed_at}>{stamp(p.observed_at, zone)}</time>
                    </td>
                    <td className="num">{p.value === null ? "Publié sans chiffre" : valueText(metric, p.value)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EChart option={option} height={150} group="pistes" />
        )}
        <figcaption className="visually-hidden">{loading && !points.length ? "Lecture des chiffres..." : caption}</figcaption>
        {gated && !table ? <p className="muted">Aucune prévision pour le moment.</p> : null}
      </figure>
    </li>
  );
}
