import { useMemo } from "react";
import { ChevronRight, Download, ExternalLink } from "lucide-react";
import {
  apiPath,
  historyFor,
  latestRevisions,
  metrics,
  request,
  siteFullName,
  siteLabel,
  METRICS,
  windowOf,
  type Coverage,
  type Latest,
  type Metric,
  type Period,
  type Point,
  type Source,
} from "../data";
import { EChart } from "../charts/EChart";
import { profileOption } from "../charts/profile";
import { describeTrace, traceOption, valueText } from "../charts/trace";
import { axisMax, HOUR, isStale, MINUTE, SEALED_MS } from "../charts/time";
import { useChartTokens, useReducedMotion } from "../design/theme";
import {
  age,
  clock,
  dayLabel,
  duration,
  isoUtc,
  localDateKey,
  num,
  pct,
  shortDate,
  signed,
  stamp,
  zoneAbbr,
} from "../lib/format";
import { href, replaceQuery } from "../lib/router";
import { coverageMatrix, hourlyProfile, type DayKind } from "../lib/stats";
import { Empty, Jauge, PageHead, ReadError, Sceau, Segmented, SiteMark, Skeleton, StatusTag, Tabs } from "../components/ui";
import { useNow, useResource } from "../useResource";
import { siteIndex, type ViewProps } from "./common";
import { change3h } from "../lib/latest";

type Tab = "releves" | "profils" | "provenance";

const FLAG_LABELS: Record<string, string> = {
  provider_stale: "La source signalait ses données comme anciennes au moment de la lecture",
  stale_at_fetch: "Relevé déjà ancien au moment de la collecte",
  synthetic: "Donnée synthétique",
};

export function Etablissement({ route, sites, zone }: ViewProps) {
  const t = useChartTokens();
  const reduced = useReducedMotion();
  const now = useNow(30_000);
  const id = route.parts[0];
  const site = sites.find((s) => s.id === id);
  const index = siteIndex(sites, id);
  const tab = (["releves", "profils", "provenance"].includes(route.query.get("t") ?? "") ? route.query.get("t") : "releves") as Tab;
  const metric = (METRICS as string[]).includes(route.query.get("m") ?? "") ? (route.query.get("m") as Metric) : "patients_waiting";
  const period = (Number(route.query.get("p")) || 1) as Period;
  const table = route.query.get("v") === "tableau";

  const latest = useResource(
    site ? "latest|" + site.id : null,
    (signal) => request<Latest>("/sites/" + encodeURIComponent(site!.id) + "/latest", {}, { signal }),
    { refreshMs: 60_000 },
  );
  const coverage = useResource(site ? "cov" : null, (signal) =>
    request<{ items: Coverage[] }>("/archive/coverage", {}, { signal }),
  );
  const span = tab === "profils" ? 30 : period;
  const history = useResource(
    site ? `hist|${site.id}|${metric}|${span}` : null,
    async (signal) => {
      const end = Date.now();
      const range = windowOf(span as Period, end + MINUTE);
      return { end, range, points: await historyFor(site!, metric, range, signal) };
    },
    { refreshMs: 5 * 60_000 },
  );
  const sources = useResource("sources", (signal) => request<{ items: Source[] }>("/sources", {}, { signal }));

  if (!site) {
    return (
      <div className="page">
        <PageHead verb="Observer" title="Établissement inconnu">
          <p>Aucun établissement de ce territoire ne porte l’identifiant « {id} ».</p>
        </PageHead>
        <a className="lien" href={href("/")}>
          Revenir au territoire <ChevronRight aria-hidden size={14} />
        </a>
      </div>
    );
  }

  const l = latest.data;
  const minutes = l ? (now - Date.parse(l.observed_at)) / MINUTE : null;
  const stale = isStale(minutes);
  const cov = coverage.data?.items.find((c) => c.site_id === site.id);
  const archiveDays = cov?.first_observed_at ? (now - Date.parse(cov.first_observed_at)) / (24 * HOUR) : 0;
  const source = sources.data?.items.find((s) => s.id === l?.source_id);

  return (
    <div className="page etablissement">
      <nav className="fil" aria-label="Fil d’Ariane">
        <a href={href("/")}>Observer</a> › <span>{siteLabel(site)}</span>
      </nav>
      <PageHead
        verb="Observer"
        title={
          <>
            <SiteMark index={index} /> {siteFullName(site)}
          </>
        }
      >
        <p>
          Permis <span className="num">{site.id}</span> · Service d’urgence ·{" "}
          {latest.error && !l ? (
            <StatusTag kind="nodata" />
          ) : l ? (
            <StatusTag
              kind={stale ? "stale" : "fresh"}
              detail={
                <>
                  relevé <time dateTime={l.observed_at}>{clock(l.observed_at, zone)}</time> ·{" "}
                  {stale ? "aucun relevé depuis " + duration(minutes) : age(minutes)}
                </>
              }
            />
          ) : (
            <span className="muted">Lecture…</span>
          )}
        </p>
      </PageHead>

      <section className="tuiles" aria-label="Dernier relevé">
        {METRICS.map((m) => {
          const v = l?.values[m];
          const delta = m === metric ? change3h(history.data?.points ?? []) : null;
          return (
            <article key={m} className="tuile">
              <h2 className="eyebrow">{metrics[m].label}</h2>
              <p className="valeur">
                <span className="num">{m === "occupancy_pct" ? pct(v) : num(v, 0)}</span>
                {m !== "occupancy_pct" && v !== null && v !== undefined ? <span className="unite"> patients</span> : null}
              </p>
              {v === null ? <p className="muted">Aucune valeur publiée</p> : null}
              {m === "occupancy_pct" ? <Jauge value={v} /> : null}
              {delta !== null ? <p className="variation num">{signed3(delta, m)} en 3 h</p> : null}
            </article>
          );
        })}
      </section>
      <ReadError message={latest.error ?? history.error} at={latest.failedAt ?? history.failedAt} zone={zone} />

      <Tabs
        label="Vues de l’établissement"
        value={tab}
        onChange={(v) => replaceQuery(route, { t: v === "releves" ? null : v })}
        tabs={[
          { value: "releves", label: "Relevés" },
          { value: "profils", label: "Profils et couverture" },
          { value: "provenance", label: "Provenance" },
        ]}
      />
      <p className="onglets-liens">
        <a href={href("/anticiper", { site: site.id })}>Prévisions de ce site ›</a>
        <a href={href("/verifier/preuves", { site: site.id })}>Preuves de ce site ›</a>
      </p>

      {tab === "releves" && (
        <Releves
          site={site}
          metric={metric}
          period={period}
          table={table}
          points={history.data?.points ?? []}
          range={history.data?.range}
          end={history.data?.end ?? now}
          loading={history.loading}
          latest={l}
          stale={stale}
          zone={zone}
          now={now}
          archiveDays={archiveDays}
          archiveStart={cov?.first_observed_at ? Date.parse(cov.first_observed_at) : null}
          tokens={t}
          motion={!reduced}
          onMetric={(m) => replaceQuery(route, { m: m === "patients_waiting" ? null : m })}
          onPeriod={(p) => replaceQuery(route, { p: p === 1 ? null : p })}
          onTable={(v) => replaceQuery(route, { v: v ? "tableau" : null })}
        />
      )}
      {tab === "profils" && (
        <Profils
          site={site}
          metric={metric}
          points={history.data?.points ?? []}
          loading={history.loading}
          end={history.data?.end ?? now}
          zone={zone}
          tokens={t}
          kind={(route.query.get("j") as DayKind) || "all"}
          onKind={(k) => replaceQuery(route, { j: k === "all" ? null : k })}
          onMetric={(m) => replaceQuery(route, { m: m === "patients_waiting" ? null : m })}
        />
      )}
      {tab === "provenance" && <Provenance latest={l} zone={zone} source={source} />}
    </div>
  );
}

function signed3(delta: number, metric: Metric) {
  return signed(delta, 0) + (metric === "occupancy_pct" ? " pts" : "");
}

function Releves(props: {
  site: { id: string; name: string; lat: number; lon: number };
  metric: Metric;
  period: Period;
  table: boolean;
  points: Point[];
  range?: { from: string; to: string };
  end: number;
  loading: boolean;
  latest: Latest | null;
  stale: boolean;
  zone: string;
  now: number;
  archiveDays: number;
  archiveStart: number | null;
  tokens: ReturnType<typeof useChartTokens>;
  motion: boolean;
  onMetric: (m: Metric) => void;
  onPeriod: (p: Period) => void;
  onTable: (v: boolean) => void;
}) {
  const { site, metric, period, points, zone, tokens, end, latest } = props;
  const label = siteLabel(site);
  const fold = latest ? Date.parse(latest.observed_at) : null;
  const start = end - period * 24 * HOUR;
  const option = useMemo(
    () =>
      traceOption({
        points,
        metric,
        zone,
        t: tokens,
        start,
        end: Math.max(end, fold ?? end) + SEALED_MS,
        now: props.now,
        fold,
        stale: props.stale,
        yMax: axisMax(points.map((p) => p.value), metric === "occupancy_pct"),
        motion: props.motion,
        label,
        archiveStart: props.archiveStart,
      }),
    [points, metric, zone, tokens, start, end, fold, props.stale, props.motion, label, props.archiveStart, Math.floor(props.now / MINUTE)],
  );
  const rows = latestRevisions(points);
  const revised = rows.filter((p) => p.revision > 1).length;
  const exportParams = props.range
    ? { site_id: site.id, type: "observations", metric, from: props.range.from, to: props.range.to }
    : null;
  const caption = describeTrace(label, metric, points, zone, period === 1 ? "24 dernières heures" : `${period} derniers jours`, 0);
  return (
    <section className="bloc" aria-label="Relevés">
      <div className="controls">
        <Segmented
          label="Indicateur"
          value={metric}
          options={METRICS.map((m) => ({ value: m, label: metrics[m].menu }))}
          onChange={props.onMetric}
        />
        <Segmented
          label="Période"
          value={period}
          options={([1, 7, 30] as Period[]).map((p) => ({
            value: p,
            label: p === 1 ? "24 h" : p + " j",
            disabled: p === 30 && props.archiveDays < 7,
            title:
              p === 30 && props.archiveDays < 7
                ? `${p} jours : ${num(props.archiveDays, 1)} jours d’archive disponibles`
                : undefined,
          }))}
          onChange={props.onPeriod}
        />
        <Segmented
          label="Vue"
          value={props.table ? "tableau" : "graphique"}
          options={[
            { value: "graphique", label: "Graphique" },
            { value: "tableau", label: "Tableau" },
          ]}
          onChange={(v) => props.onTable(v === "tableau")}
        />
        {exportParams ? (
          <a className="bouton" href={apiPath("/reports/export", exportParams)} download>
            <Download aria-hidden size={16} /> Exporter le CSV
          </a>
        ) : null}
      </div>
      <figure className="trace">
        {props.loading && !points.length ? (
          <Skeleton height={320} />
        ) : props.table ? (
          <div className="table-scroll">
            <table>
              <caption className="visually-hidden">{caption}</caption>
              <thead>
                <tr>
                  <th scope="col">Observé (heure locale)</th>
                  <th scope="col">UTC</th>
                  <th scope="col">{metrics[metric].label}</th>
                  <th scope="col">Connu à</th>
                  <th scope="col">Révision</th>
                </tr>
              </thead>
              <tbody>
                {[...rows].reverse().map((p) => (
                  <tr key={p.observed_at}>
                    <td>
                      <time dateTime={p.observed_at}>{stamp(p.observed_at, zone)}</time>
                    </td>
                    <td className="num">{isoUtc(p.observed_at)}</td>
                    <td className="num">{p.value === null ? "Aucune valeur publiée" : valueText(metric, p.value)}</td>
                    <td className="num">{clock(p.known_at, zone)}</td>
                    <td className="num">r{p.revision}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EChart option={option} height={320} />
        )}
        <figcaption>
          {rows.length ? (
            <>
              Observations du {stamp(rows[0].observed_at, zone)} au {stamp(rows[rows.length - 1].observed_at, zone)} (
              {zoneAbbr(end, zone)}) : <span className="num">{rows.length}</span> relevés
              {revised ? (
                <>
                  , <span className="num">{revised}</span> révisés
                </>
              ) : null}
              . Révision la plus récente affichée. {latest?.attribution ?? "Source : MSSS via patient.quebec."}
            </>
          ) : (
            "Aucun relevé dans la période."
          )}
          <span className="visually-hidden"> {caption}</span>
        </figcaption>
      </figure>
      <p className="muted">
        Plage habituelle : disponible après 4 semaines d’archive ({num(props.archiveDays, 1)} jours à ce jour).
      </p>
    </section>
  );
}

function Profils(props: {
  site: { id: string; name: string; lat: number; lon: number };
  metric: Metric;
  points: Point[];
  loading: boolean;
  end: number;
  zone: string;
  tokens: ReturnType<typeof useChartTokens>;
  kind: DayKind;
  onKind: (k: DayKind) => void;
  onMetric: (m: Metric) => void;
}) {
  const { points, zone, metric, tokens } = props;
  const profile = useMemo(() => hourlyProfile(points, zone, props.kind), [points, zone, props.kind]);
  const matrix = useMemo(() => coverageMatrix(points, props.end, 7, zone), [points, props.end, zone]);
  const yMax = axisMax(profile.map((p) => p.p75), metric === "occupancy_pct");
  const option = useMemo(
    () => profileOption(profile, metric, tokens, yMax, siteLabel(props.site)),
    [profile, metric, tokens, yMax, props.site],
  );
  const days = new Set(latestRevisions(points).map((p) => localDateKey(Date.parse(p.observed_at), zone))).size;
  const covered = matrix.reduce((s, r) => s + r.covered, 0);
  const expected = matrix.reduce((s, r) => s + r.expected, 0);
  return (
    <section className="bloc" aria-label="Profils et couverture">
      <div className="controls">
        <Segmented
          label="Indicateur"
          value={metric}
          options={METRICS.map((m) => ({ value: m, label: metrics[m].menu }))}
          onChange={props.onMetric}
        />
        <Segmented
          label="Jours"
          value={props.kind}
          options={[
            { value: "all", label: "Tous" },
            { value: "weekday", label: "Ouvrables" },
            { value: "weekend", label: "Week-ends" },
          ]}
          onChange={props.onKind}
        />
      </div>
      <h2 className="h3">Profil horaire (30 derniers jours d’archive)</h2>
      {props.loading && !points.length ? (
        <Skeleton height={260} />
      ) : (
        <figure className="trace">
          <EChart option={option} height={260} />
          <figcaption>
            Médiane et plage P25–P75 par heure locale, sur {days} jours d’archive. Profil descriptif de
            l’archive : ce n’est pas une prévision.
          </figcaption>
          <div className="table-scroll">
            <table className="table-profil">
              <caption className="visually-hidden">Profil horaire, tableau équivalent</caption>
              <thead>
                <tr>
                  <th scope="row">Heure</th>
                  {profile.map((p) => (
                    <th key={p.hour} scope="col" className="num">
                      {String(p.hour).padStart(2, "0")}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                <tr>
                  <th scope="row">Médiane</th>
                  {profile.map((p) => (
                    <td key={p.hour} className="num">
                      {num(p.median, 0)}
                    </td>
                  ))}
                </tr>
                <tr>
                  <th scope="row">n</th>
                  {profile.map((p) => (
                    <td key={p.hour} className="num muted">
                      {p.n}
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        </figure>
      )}
      <h2 className="h3">Couverture des relevés, heure × jour (7 jours)</h2>
      <p className="muted">
        <span className="num">{covered}</span> heures couvertes sur <span className="num">{expected}</span> écoulées (
        {expected ? pct((covered / expected) * 100, 0) : "—"}). Heures locales ; une heure qui n’existe pas (passage à
        l’heure avancée) est barrée.
      </p>
      <div className="matrice" role="table" aria-label="Couverture des relevés par heure locale et par jour">
        <div role="row" className="matrice-rangee matrice-entete">
          <span role="columnheader">Jour</span>
          {Array.from({ length: 24 }, (_, h) => (
            <span key={h} role="columnheader" className="num">
              {h % 3 === 0 ? String(h).padStart(2, "0") : ""}
              <span className="visually-hidden">{h % 3 === 0 ? "" : String(h).padStart(2, "0")} h</span>
            </span>
          ))}
        </div>
        {matrix.map((row) => (
          <div role="row" key={row.date} className="matrice-rangee">
            <span role="rowheader">{dayLabel(Date.parse(row.date + "T12:00:00Z"), "UTC")}</span>
            {row.cells.map((cell) => (
              <span
                key={cell.hour}
                role="cell"
                className="case"
                data-s={cell.state}
                title={`${row.date} ${String(cell.hour).padStart(2, "0")} h${cell.span > 1 ? " (×2)" : ""} : ${CELL_TEXT[cell.state]}`}
              >
                <span className="visually-hidden">{CELL_TEXT[cell.state]}</span>
              </span>
            ))}
          </div>
        ))}
      </div>
      <p className="legende">
        <span className="leg leg-case" data-s="releve">Relevé</span>
        <span className="leg leg-case" data-s="revise">Révisé</span>
        <span className="leg leg-case" data-s="vide">Publié sans valeur</span>
        <span className="leg leg-case" data-s="absent">Aucun relevé</span>
        <span className="leg leg-case" data-s="avenir">À venir</span>
      </p>
    </section>
  );
}

const CELL_TEXT: Record<string, string> = {
  releve: "relevé",
  revise: "relevé révisé",
  vide: "relevé publié sans valeur",
  absent: "aucun relevé",
  avenir: "à venir",
  inexistante: "heure inexistante",
};

function Provenance({ latest, zone, source }: { latest: Latest | null; zone: string; source?: Source }) {
  if (!latest) return <Empty title="Aucun relevé publié pour cet établissement." />;
  return (
    <section className="bloc provenance" aria-label="Provenance du dernier relevé">
      <div className="provenance-grille">
        <dl className="dl">
          <div>
            <dt>Observé (heure du lot MSSS)</dt>
            <dd>
              <time dateTime={latest.observed_at}>{stamp(latest.observed_at, zone)}</time>{" "}
              <span className="muted num">{isoUtc(latest.observed_at)}</span>
            </dd>
          </div>
          <div>
            <dt>Connu par Fluxivance</dt>
            <dd>
              <time dateTime={latest.known_at}>{stamp(latest.known_at, zone)}</time>{" "}
              <span className="muted num">{isoUtc(latest.known_at)}</span>
            </dd>
          </div>
          <div>
            <dt>Révision</dt>
            <dd className="num">r{latest.revision}</dd>
          </div>
          <div>
            <dt>Empreinte du relevé brut (SHA-256)</dt>
            <dd className="hash">{latest.raw_sha256}</dd>
          </div>
          <div>
            <dt>Drapeaux de qualité</dt>
            <dd>
              {latest.quality_flags.length
                ? latest.quality_flags.map((f) => FLAG_LABELS[f] ?? f).join(" ; ")
                : "Aucun drapeau"}
            </dd>
          </div>
          <div>
            <dt>Attribution</dt>
            <dd>{latest.attribution}</dd>
          </div>
          {source?.license_url ? (
            <div>
              <dt>Licence et source</dt>
              <dd>
                <a href={source.license_url} target="_blank" rel="noreferrer">
                  Licence <ExternalLink aria-hidden size={12} />
                </a>{" "}
                ·{" "}
                {source.url ? (
                  <a href={source.url} target="_blank" rel="noreferrer">
                    Point d’accès <ExternalLink aria-hidden size={12} />
                  </a>
                ) : null}{" "}
                · vérifiée le {shortDate(source.checked_at, zone)}
              </dd>
            </div>
          ) : null}
        </dl>
        <Sceau sha256={latest.raw_sha256} size={96} />
      </div>
      <p className="muted">
        Le sceau est un glyphe déterministe dessiné à partir de l’empreinte : deux sceaux identiques correspondent à deux
        empreintes identiques. Il n’a aucune valeur cryptographique.
      </p>
    </section>
  );
}
