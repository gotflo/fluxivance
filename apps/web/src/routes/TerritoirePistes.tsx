import { useEffect, useMemo, useRef, useState } from "react";
import { ChevronRight } from "lucide-react";
import {
  historyFor,
  latestRevisions,
  metrics,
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
import { axisMax, HOUR, MINUTE, SEALED_MS } from "../charts/time";
import { useChartTokens, useReducedMotion } from "../design/theme";
import { clock, num, pct, signed, stamp } from "../lib/format";
import { change3h, freshness, type LatestResult } from "../lib/latest";
import { href, replaceQuery } from "../lib/router";
import { Jauge, ReadError, Segmented, SiteMark, Skeleton, StatusTag } from "../components/ui";
import { useResource } from "../useResource";
import type { ViewProps } from "./common";

/** Pistes détaillées de l'accueil : trace observée, zone scellée, chiffres du dernier relevé. */
export default function TerritoirePistes({
  route,
  sites,
  zone,
  latest,
  coverageStart,
  beat,
  now,
}: Pick<ViewProps, "route" | "sites" | "zone"> & {
  latest: LatestResult[] | null;
  coverageStart: Record<string, number | null>;
  beat: number;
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
    ids ? `hist|${ids}|${metric}|${days}|${beat}` : null,
    async (signal) => {
      const end = Date.now();
      const range = { from: new Date(end - days * 24 * HOUR).toISOString(), to: new Date(end + MINUTE).toISOString() };
      const lists = await Promise.all(sites.map((s) => historyFor(s, metric, range, signal)));
      return { end, points: Object.fromEntries(sites.map((s, i) => [s.id, lists[i]])) as Record<string, Point[]> };
    },
    { refreshMs: 5 * 60_000 },
  );
  const forecasts = useResource(
    ids ? `fc|${ids}|${metric}|${beat}` : null,
    async (signal) => {
      const lists = await Promise.all(
        sites.map((s) =>
          request<ForecastList>("/sites/" + encodeURIComponent(s.id) + "/forecasts", { metric, limit: "60" }, { signal }),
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

  return (
    <section className="bloc pistes-bloc" aria-labelledby="pistes-titre">
      <div className="section-tete">
        <div>
          <p className="eyebrow">Observé, puis scellé</p>
          <h2 id="pistes-titre" className="section-titre">
            Les {days === 1 ? "dernières 24 heures" : "7 derniers jours"}
          </h2>
        </div>
        <p className="section-note">
          À gauche du pli, les relevés publiés. À droite, la zone où les prévisions sont scellées avant l'échéance.
        </p>
      </div>
      <div className="controls" role="group" aria-label="Réglages des pistes">
        <Segmented
          label="Indicateur"
          value={metric}
          options={METRICS.map((m) => ({ value: m, label: metrics[m].menu }))}
          onChange={(m) => replaceQuery(route, { m: m === "patients_waiting" ? null : m })}
        />
        <Segmented
          label="Fenêtre"
          value={days}
          options={[
            { value: 1, label: "24 h" },
            { value: 7, label: "7 j" },
          ]}
          onChange={(d) => replaceQuery(route, { f: d === 1 ? null : d })}
        />
        <Segmented
          label="Échelle"
          value={own ? "propre" : "commune"}
          options={[
            { value: "commune", label: "Commune" },
            { value: "propre", label: "Propre à chaque site" },
          ]}
          onChange={(e) => replaceQuery(route, { e: e === "commune" ? null : e })}
        />
        <Segmented
          label="Vue"
          value={table ? "tableau" : "graphique"}
          options={[
            { value: "graphique", label: "Graphique" },
            { value: "tableau", label: "Tableau" },
          ]}
          onChange={(v) => replaceQuery(route, { v: v === "graphique" ? null : v })}
        />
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
      <p className="legende" aria-label="Légende des pistes">
        <span className="leg leg-obs">Observé (relevés MSSS)</span>
        <span className="leg leg-fc">Médiane prédite</span>
        <span className="leg leg-band">Intervalle 80 % (q10 à q90)</span>
        <span className="leg leg-gap">Aucun relevé</span>
        <span className="leg leg-stale">Périmé (plus de 120 min)</span>
        <span className="leg leg-fold">Dernier relevé (pli)</span>
      </p>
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

  return (
    <li className={"piste" + (state.kind === "stale" ? " piste--perimee" : "")}>
      <div className="piste-identite">
        <h2>
          <a href={href("/observer/" + site.id)}>
            <SiteMark index={index} /> {label}
          </a>
        </h2>
        <p className="piste-nom">{siteFullName(site)}</p>
        <StatusTag kind={state.kind} detail={state.detail} />
        {latest ? (
          <p className="piste-heure">
            Relevé de <time dateTime={latest.observed_at}>{clock(latest.observed_at, zone)}</time>
          </p>
        ) : null}
      </div>
      <figure className="piste-trace">
        {loading && !points.length ? (
          <Skeleton height={112} />
        ) : table ? (
          <div className="table-scroll">
            <table className="table-mini">
              <caption className="visually-hidden">{caption}</caption>
              <thead>
                <tr>
                  <th scope="col">Relevé</th>
                  <th scope="col">{metrics[metric].menu}</th>
                  <th scope="col">Révision</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((p) => (
                  <tr key={p.observed_at}>
                    <td>
                      <time dateTime={p.observed_at}>{stamp(p.observed_at, zone)}</time>
                    </td>
                    <td className="num">{p.value === null ? "Aucune valeur publiée" : valueText(metric, p.value)}</td>
                    <td className="num">r{p.revision}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EChart option={option} height={112} group="pistes" />
        )}
        <figcaption className="visually-hidden">{caption}</figcaption>
        {gated && !table ? (
          <a className="piste-scellee" href={href("/anticiper", { site: site.id })}>
            Zone scellée vide : aucune prévision réelle avant la revue G1
          </a>
        ) : forecasts.length ? (
          <a className="piste-scellee" href={href("/anticiper", { site: site.id })}>
            {forecasts.length} prévision{forecasts.length > 1 ? "s" : ""} scellée{forecasts.length > 1 ? "s" : ""} ·
            Anticiper
          </a>
        ) : null}
      </figure>
      <div className="piste-valeurs">
        {latest ? (
          <>
            <p className="eyebrow">{metrics[metric].label}</p>
            <p className={"valeur" + (fresh ? " valeur--nouvelle" : "")}>
              {metric === "occupancy_pct" ? (
                <span className="num">{pct(values[metric])}</span>
              ) : (
                <>
                  <span className="num">{num(values[metric], 0)}</span>
                  {values[metric] !== null && values[metric] !== undefined ? (
                    <span className="unite"> patients</span>
                  ) : (
                    <span className="unite"> Aucune valeur publiée</span>
                  )}
                </>
              )}
            </p>
            {delta !== null ? (
              <p className="variation num">
                {metric === "occupancy_pct" ? signed(delta, 0) + " pts" : signed(delta, 0)} en 3 h
              </p>
            ) : null}
            <dl className="valeurs-secondaires">
              {METRICS.filter((m) => m !== metric).map((m) => (
                <div key={m}>
                  <dt>{metrics[m].menu}</dt>
                  <dd className="num">{m === "occupancy_pct" ? pct(values[m]) : num(values[m], 0)}</dd>
                </div>
              ))}
            </dl>
            {metric === "occupancy_pct" || values.occupancy_pct !== undefined ? (
              <Jauge value={values.occupancy_pct} compact />
            ) : null}
            <a className="lien" href={href("/observer/" + site.id)}>
              Ouvrir l’établissement <ChevronRight aria-hidden size={14} />
            </a>
          </>
        ) : (
          <p className="muted">{result?.error ? "Lecture impossible." : result?.missing ? "Aucun relevé publié." : "…"}</p>
        )}
      </div>
    </li>
  );
}
