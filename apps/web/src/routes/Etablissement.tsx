import { useMemo, useState } from "react";
import { Download, Table2, TrendingUp } from "lucide-react";
import {
  apiPath,
  historyFor,
  latestRevisions,
  metrics,
  recentRange,
  request,
  siteFullName,
  siteLabel,
  METRICS,
  type Coverage,
  type ForecastBrief,
  type ForecastList,
  type Latest,
  type Metric,
  type MetricList,
  type Period,
  type Point,
  type Site,
  type Source,
} from "../data";
import { EChart } from "../charts/EChart";
import { describeTrace, traceOption } from "../charts/trace";
import { axisMax, HOUR, isStale, MINUTE, SEALED_MS } from "../charts/time";
import { useChartTokens, useReducedMotion } from "../design/theme";
import { ABSENT, clock, dayLabel, duration, num, pct, shortDate, stamp } from "../lib/format";
import { about, aroundHour, currentRun, extremes, figure, habit, margin, REFERENCE, typicalError } from "../lib/clair";
import { href, replaceQuery } from "../lib/router";
import { coverageMatrix, earlierDays, hourlyProfile } from "../lib/stats";
import {
  ChoixHopital,
  Empty,
  Habitude,
  PageHead,
  ReadError,
  Sceau,
  Segmented,
  Skeleton,
  StatusTag,
  useRadioKeys,
} from "../components/ui";
import { useNow, useResource } from "../useResource";
import { valueBefore } from "../lib/latest";
import { carried, metricOf, type ViewProps } from "./common";

const PERIODS: Period[] = [1, 7, 30];

/** Tout sur un hôpital : ses chiffres, sa courbe avec la suite prévue, et de quoi comparer. */
export function Etablissement({ route, sites, zone }: ViewProps) {
  const id = route.parts[0];
  const site = sites.find((s) => s.id === id);
  if (!site) {
    return (
      <div className="page">
        <PageHead title="Cet hôpital n'est pas suivi." />
        <a className="bouton bouton--plein" href={href("/")}>
          Voir les hôpitaux suivis
        </a>
      </div>
    );
  }
  return <Hopital route={route} sites={sites} site={site} zone={zone} />;
}

function Hopital({ route, sites, site, zone }: Pick<ViewProps, "route" | "sites" | "zone"> & { site: Site }) {
  const now = useNow(30_000);
  const metric = metricOf(route);
  const asked = Number(route.query.get("p")) as Period;
  const period = PERIODS.includes(asked) ? asked : 1;
  const path = "/sites/" + encodeURIComponent(site.id);

  const latest = useResource("latest|" + site.id, (signal) => request<Latest>(path + "/latest", {}, { signal }), {
    refreshMs: 60_000,
  });
  // Un mois des trois mesures : la courbe, les comparaisons et « d'habitude » sortent des mêmes chiffres.
  const month = useResource("mois|" + site.id, async (signal) => {
    const range = recentRange(30, Date.now());
    const lists = await Promise.all(METRICS.map((m) => historyFor(site, m, range, signal)));
    return Object.fromEntries(METRICS.map((m, i) => [m, lists[i]])) as Record<Metric, Point[]>;
  });
  const forecasts = useResource(
    `fc|${site.id}|${metric}`,
    (signal) => request<ForecastList>(path + "/forecasts", { metric, limit: "60", brief: "true" }, { signal }),
    { refreshMs: 2 * 60_000 },
  );
  const measures = useResource(`metrics|${metric}`, (signal) =>
    request<MetricList>("/validation/metrics", { metric }, { signal }),
  );

  const l = latest.data;
  const points = month.data?.[metric] ?? [];
  const minutes = l ? (now - Date.parse(l.observed_at)) / MINUTE : null;
  const stale = isStale(minutes);
  const next = currentRun(forecasts.data?.items ?? [], REFERENCE, now);

  return (
    <div className="page etablissement">
      <PageHead
        before={
          <ChoixHopital
            sites={sites}
            current={site.id}
            to={(other) => href("/observer/" + other, { m: carried(metric), p: period === 1 ? null : period })}
          />
        }
        title={siteFullName(site)}
      >
        {latest.status === 404 ? <p>Aucun chiffre publié pour cet hôpital.</p> : null}
        {stale ? (
          <p>
            <StatusTag kind="stale" detail={"rien de publié depuis " + duration(minutes)} />
          </p>
        ) : null}
      </PageHead>

      <section className="bloc hopital" aria-label="Chiffres et courbe">
        <ReadError message={latest.status === 404 ? undefined : (latest.error ?? month.error)} kept={!!l || !!month.data} />
        <Mesures
          latest={l}
          month={month.data}
          metric={metric}
          zone={zone}
          onChange={(m) => replaceQuery(route, { m: carried(m) })}
        />
        <div className="hopital-grille">
          <Courbe
            route={route}
            site={site}
            metric={metric}
            period={period}
            points={points}
            loading={month.loading}
            failed={!!month.error && !month.data}
            latest={l}
            stale={stale}
            forecasts={next}
            zone={zone}
            now={now}
          />
          <Ensuite
            site={site}
            metric={metric}
            forecasts={next}
            loading={forecasts.loading}
            failed={!!forecasts.error && !forecasts.data}
            silence={stale ? minutes : null}
            error={(hours) => typicalError(measures.data?.items ?? [], REFERENCE, hours, site.id)?.error ?? null}
            zone={zone}
          />
        </div>
      </section>

      <Reperes points={points} latest={l} metric={metric} zone={zone} />
      <Origine latest={l} points={month.data?.patients_waiting ?? []} now={now} zone={zone} open={route.query.get("t") === "provenance"} />
    </div>
  );
}

/** Les trois chiffres du moment. En toucher un change la courbe dessous. */
function Mesures({
  latest,
  month,
  metric,
  zone,
  onChange,
}: {
  latest: Latest | null;
  month: Record<Metric, Point[]> | null;
  metric: Metric;
  zone: string;
  onChange: (m: Metric) => void;
}) {
  const { refs, onKeyDown } = useRadioKeys(METRICS, onChange);
  const beds = latest?.values.stretchers_functional;
  const taken = latest?.values.occupied;
  return (
    <div className="mesures" role="radiogroup" aria-label="Montrer">
      {METRICS.map((m, index) => {
        const value = latest?.values[m];
        const usual = habit(month?.[m] ?? [], latest?.observed_at, value, zone);
        return (
          <button
            key={m}
            ref={(el) => {
              refs.current[index] = el;
            }}
            type="button"
            role="radio"
            className="mesure"
            aria-checked={m === metric}
            tabIndex={m === metric ? 0 : -1}
            onClick={() => onChange(m)}
            onKeyDown={(e) => onKeyDown(e, index)}
          >
            <span className="mesure-nom">{metrics[m].label}</span>
            <span className="valeur">
              {latest ? figure(value, m) : "..."}
              {m === "occupancy_pct" && typeof beds === "number" && typeof taken === "number" ? (
                <span className="unite">
                  {" "}
                  {num(taken, 0)} sur {num(beds, 0)}
                </span>
              ) : null}
            </span>
            {usual ? (
              <span className="habitude">
                <Habitude usual={usual} metric={m} />
              </span>
            ) : null}
          </button>
        );
      })}
    </div>
  );
}

function Courbe({
  route,
  site,
  metric,
  period,
  points,
  loading,
  failed,
  latest,
  stale,
  forecasts,
  zone,
  now,
}: {
  route: ViewProps["route"];
  site: Site;
  metric: Metric;
  period: Period;
  points: Point[];
  loading: boolean;
  failed: boolean;
  latest: Latest | null;
  stale: boolean;
  forecasts: ForecastBrief[];
  zone: string;
  now: number;
}) {
  const tokens = useChartTokens();
  const reduced = useReducedMotion();
  const coverage = useResource("cov", (signal) => request<{ items: Coverage[] }>("/archive/coverage", {}, { signal }));
  const table = route.query.get("v") === "tableau";
  const label = siteLabel(site);
  const fold = latest ? Date.parse(latest.observed_at) : null;
  const minute = Math.floor(now / MINUTE) * MINUTE;
  const start = minute - period * 24 * HOUR;
  const visible = useMemo(() => points.filter((p) => Date.parse(p.observed_at) >= start), [points, start]);
  const first = coverage.data?.items.find((c) => c.site_id === site.id)?.first_observed_at;
  const archiveStart = first ? Date.parse(first) : null;
  // Sur un mois, sept heures de prévision ne se verraient pas.
  const drawn = period === 30 ? [] : forecasts;
  const shownIds = drawn.map((f) => f.id).join();
  const option = useMemo(
    () =>
      traceOption({
        points: visible,
        metric,
        zone,
        t: tokens,
        start,
        end: minute + (drawn.length ? SEALED_MS : HOUR / 2),
        now: minute,
        fold,
        stale,
        yMax: axisMax([...visible.map((p) => p.value), ...drawn.map((f) => f.point)], metric === "occupancy_pct"),
        forecasts: drawn,
        motion: !reduced,
        label,
        archiveStart,
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [visible, metric, zone, tokens, start, minute, fold, stale, shownIds, reduced, label, archiveStart],
  );
  const rows = latestRevisions(visible);
  const span = period === 1 ? "24 dernières heures" : `${period} derniers jours`;
  const range = recentRange(period, now);
  return (
    <div className="courbe">
      <div className="bloc-tete">
        <h2 className="h3">{metrics[metric].label}</h2>
        <Segmented
          label="Période"
          value={period}
          options={PERIODS.map((p) => ({ value: p, label: p === 1 ? "24 h" : `${p} jours` }))}
          onChange={(p) => replaceQuery(route, { p: p === 1 ? null : p })}
        />
      </div>
      {loading ? (
        <Skeleton height={300} />
      ) : failed ? (
        <p className="courbe-vide">La courbe reviendra avec les chiffres.</p>
      ) : !rows.length ? (
        <p className="courbe-vide">Rien de publié sur cette période.</p>
      ) : table ? (
        <div className="table-scroll table-haute" tabIndex={0} role="region" aria-label="Chiffres publiés">
          <table>
            <thead>
              <tr>
                <th scope="col">Heure</th>
                <th scope="col">{metrics[metric].label}</th>
                <th scope="col">Reçu à</th>
              </tr>
            </thead>
            <tbody>
              {[...rows].reverse().map((p) => (
                <tr key={p.observed_at}>
                  <td>
                    <time dateTime={p.observed_at}>{stamp(p.observed_at, zone)}</time>
                  </td>
                  <td>
                    {figure(p.value, metric)}
                    {p.revision > 1 ? <span className="muted"> (corrigé par le ministère)</span> : null}
                  </td>
                  <td>{clock(p.known_at, zone)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <figure>
          <EChart option={option} height={300} />
          <figcaption className="visually-hidden">
            {describeTrace(label, metric, visible, zone, span, drawn.length || null)}
          </figcaption>
        </figure>
      )}
      <div className="courbe-pied">
        {!table && drawn.length ? (
          <p className="legende">
            <span className="leg leg-obs">Publié</span>
            <span className="leg leg-fc">Prévu</span>
          </p>
        ) : null}
        <p className="actions">
          <button type="button" className="action" onClick={() => replaceQuery(route, { v: table ? null : "tableau" })}>
            {table ? <TrendingUp aria-hidden size={16} /> : <Table2 aria-hidden size={16} />}
            {table ? "Voir la courbe" : "Voir en tableau"}
          </button>
          <a
            className="action"
            href={apiPath("/reports/export", { site_id: site.id, type: "observations", metric, from: range.from, to: range.to })}
            download
          >
            <Download aria-hidden size={16} /> Télécharger (CSV)
          </a>
        </p>
      </div>
    </div>
  );
}

/** Ce qui est prévu à une, trois et six heures. Chaque ligne ouvre sa preuve. */
function Ensuite({
  site,
  metric,
  forecasts,
  loading,
  failed,
  silence,
  error,
  zone,
}: {
  site: Site;
  metric: Metric;
  forecasts: ForecastBrief[];
  loading: boolean;
  failed: boolean;
  /** Minutes sans aucun chiffre publié, quand la source se tait. */
  silence: number | null;
  error: (hours: number) => number | null;
  zone: string;
}) {
  return (
    <aside className="ensuite" aria-labelledby="ensuite-titre">
      <h2 id="ensuite-titre" className="h3">
        Et ensuite ?
      </h2>
      {loading ? (
        <Skeleton height={150} />
      ) : forecasts.length ? (
        <>
          <ol className="prevues">
            {forecasts.map((f) => {
              const gap = error(f.horizon_h);
              return (
                <li key={f.id}>
                  <a href={href("/verifier/preuves/" + f.id)}>
                    <span>Vers {clock(f.target_at, zone)}</span>
                    <strong>{figure(f.point, metric)}</strong>
                    <span className="muted">{gap === null ? "" : margin(gap, metric)}</span>
                  </a>
                </li>
              );
            })}
          </ol>
          <p className="note">On suppose que rien ne change. Plus l'heure est loin, plus on se trompe.</p>
        </>
      ) : (
        <p className="note">
          {failed
            ? "Les prévisions n'arrivent pas pour le moment."
            : silence !== null
              ? `Pas de prévision : le ministère n'a rien publié depuis ${duration(silence)}.`
              : "Pas de prévision pour le moment."}
        </p>
      )}
      <a href={href("/verifier/preuves", { site: site.id, m: carried(metric) })}>Avions-nous raison avant ?</a>
    </aside>
  );
}

/** Le même chiffre à d'autres moments, et les heures les plus et les moins chargées. */
function Reperes({ points, latest, metric, zone }: { points: Point[]; latest: Latest | null; metric: Metric; zone: string }) {
  const profile = useMemo(() => hourlyProfile(earlierDays(points, zone), zone), [points, zone]);
  if (!latest || !points.length) return null;
  const ends = extremes(profile);
  const facts: [string, string, string?][] = [
    ["Il y a 3 heures", figure(valueBefore(points, latest.observed_at, 3), metric)],
    ["Hier, même heure", figure(valueBefore(points, latest.observed_at, 24), metric)],
    ["Il y a une semaine", figure(valueBefore(points, latest.observed_at, 7 * 24), metric)],
  ];
  if (ends) {
    facts.push(
      ["Le plus chargé, d'habitude", aroundHour(ends.most.hour), about(ends.most.median, metric)],
      ["Le plus calme, d'habitude", aroundHour(ends.least.hour), about(ends.least.median, metric)],
    );
  }
  return (
    <section className="reperes" aria-labelledby="reperes-titre">
      <div className="bloc-tete">
        <h2 id="reperes-titre" className="h3">
          Pour comparer
        </h2>
        <a href={href("/comprendre", { m: carried(metric) })}>Voir les habitudes, heure par heure</a>
      </div>
      <dl>
        {facts.map(([name, value, detail]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>
              {value}
              {detail ? <span className="case-detail"> {detail}</span> : null}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

const FLAG_LABELS: Record<string, string> = {
  provider_batch_time: "L'heure est celle de la publication, la même pour tous les hôpitaux.",
};

/** Origine du dernier chiffre et heures reçues : replié, pour qui veut vérifier. */
function Origine({
  latest,
  points,
  now,
  zone,
  open,
}: {
  latest: Latest | null;
  points: Point[];
  now: number;
  zone: string;
  open: boolean;
}) {
  const [shown, setShown] = useState(open);
  return (
    <details className="repli" open={shown} onToggle={(e) => setShown(e.currentTarget.open)}>
      <summary>D'où viennent ces chiffres ?</summary>
      {!shown ? null : !latest ? (
        <Empty title="Aucun chiffre publié pour cet hôpital." />
      ) : (
        <Provenance latest={latest} points={points} now={now} zone={zone} />
      )}
    </details>
  );
}

function Provenance({ latest, points, now, zone }: { latest: Latest; points: Point[]; now: number; zone: string }) {
  const sources = useResource("sources", (signal) => request<{ items: Source[] }>("/sources", {}, { signal }));
  const source = sources.data?.items.find((s) => s.id === latest.source_id);
  const matrix = useMemo(() => coverageMatrix(points, now, 7, zone), [points, Math.floor(now / HOUR), zone]);
  const covered = matrix.reduce((sum, row) => sum + row.covered, 0);
  const expected = matrix.reduce((sum, row) => sum + row.expected, 0);
  return (
    <section className="provenance" aria-label="Origine des chiffres">
      <p>
        Chiffres publiés à {clock(latest.observed_at, zone)}, reçus à {clock(latest.known_at, zone)}.{" "}
        {latest.quality_flags.map((flag) => FLAG_LABELS[flag] ?? flag).join(" ")}
      </p>
      <p className="muted">
        {latest.attribution}{" "}
        {source?.url ? (
          <>
            <a href={source.url} target="_blank" rel="noreferrer">
              Voir la source
            </a>
            , vérifiée le {shortDate(source.checked_at, zone)}.
          </>
        ) : null}
      </p>
      <p>
        Sur sept jours, {covered} heures reçues sur {expected} ({expected ? pct((covered / expected) * 100, 0) : ABSENT}). Les
        autres n'ont jamais été publiées.
      </p>
      <Matrice rows={matrix} />
      <div className="empreinte">
        <Sceau sha256={latest.raw_sha256} size={64} />
        <p className="muted">
          Empreinte du fichier reçu (SHA-256), version {latest.revision} : <span className="hash">{latest.raw_sha256}</span>
        </p>
      </div>
    </section>
  );
}

const CELL_TEXT: Record<string, string> = {
  releve: "reçu",
  revise: "reçu, puis corrigé",
  vide: "publié sans chiffre",
  absent: "rien reçu",
  avenir: "à venir",
  inexistante: "heure inexistante",
};

function Matrice({ rows }: { rows: ReturnType<typeof coverageMatrix> }) {
  return (
    <>
      <div className="matrice" role="table" aria-label="Chiffres reçus par heure et par jour">
        <div role="row" className="matrice-rangee matrice-entete">
          <span role="columnheader">Jour</span>
          {Array.from({ length: 24 }, (_, h) => (
            <span key={h} role="columnheader">
              {h % 6 === 0 ? h : ""}
              <span className="visually-hidden">{h % 6 === 0 ? "" : h} h</span>
            </span>
          ))}
        </div>
        {rows.map((row) => (
          <div role="row" key={row.date} className="matrice-rangee">
            <span role="rowheader">{dayLabel(Date.parse(row.date + "T12:00:00Z"), "UTC")}</span>
            {row.cells.map((cell) => (
              <span key={cell.hour} role="cell" className="case" data-s={cell.state} title={`${cell.hour} h : ${CELL_TEXT[cell.state]}`}>
                <span className="visually-hidden">{CELL_TEXT[cell.state]}</span>
              </span>
            ))}
          </div>
        ))}
      </div>
      <p className="legende">
        <span className="leg leg-case" data-s="releve">Reçu</span>
        <span className="leg leg-case" data-s="revise">Corrigé</span>
        <span className="leg leg-case" data-s="vide">Sans chiffre</span>
        <span className="leg leg-case" data-s="absent">Rien reçu</span>
      </p>
    </>
  );
}
