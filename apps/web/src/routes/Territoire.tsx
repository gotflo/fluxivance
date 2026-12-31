import { useMemo, useState, type FormEvent } from "react";
import {
  historyFor,
  latestRevisions,
  metrics,
  recentRange,
  request,
  siteFullName,
  siteLabel,
  type ForecastBrief,
  type ForecastList,
  type MetricList,
  type Point,
  type Site,
} from "../data";
import { axisMax, HOUR, SEALED_MS } from "../charts/time";
import { currentRun, errorText, figure, habit, margin, nextForecast, REFERENCE, typicalError } from "../lib/clair";
import { ABSENT, clock, num } from "../lib/format";
import { freshness, latestAll, lede, type LatestResult } from "../lib/latest";
import { href, navigate } from "../lib/router";
import { Habitude, ReadError, SiteMark, Skeleton, StatusTag } from "../components/ui";
import { MiniCourbe } from "../components/MiniCourbe";
import { useNow, useResource } from "../useResource";
import type { ViewProps } from "./common";

/** Accueil : les hôpitaux l'un sous l'autre, dans l'ordre géographique, sans réglage ni classement. */
export function Territoire({ territory, sites, zone }: ViewProps) {
  const now = useNow(30_000);
  const ids = sites.map((s) => s.id).join(",");
  const bySite = async <T,>(read: (site: Site) => Promise<T>) => {
    const all = await Promise.all(sites.map(read));
    return Object.fromEntries(sites.map((s, i) => [s.id, all[i]])) as Record<string, T>;
  };

  const latest = useResource(`latest|${ids}`, (signal) => latestAll(sites, signal), { refreshMs: 60_000 });
  // Un mois de chiffres : la fin dessine la courbe, le reste dit si c'est comme d'habitude.
  const month = useResource(`mois|${ids}`, (signal) =>
    bySite((s) => historyFor(s, "patients_waiting", recentRange(30, Date.now()), signal)),
  );
  const forecasts = useResource(
    `fc|${ids}`,
    (signal) =>
      bySite((s) =>
        request<ForecastList>(
          "/sites/" + encodeURIComponent(s.id) + "/forecasts",
          { metric: "patients_waiting", limit: "60", brief: "true" },
          { signal },
        ),
      ),
    { refreshMs: 5 * 60_000 },
  );
  const measures = useResource(
    "metrics|patients_waiting",
    (signal) => request<MetricList>("/validation/metrics", { metric: "patients_waiting" }, { signal }),
    { refreshMs: 10 * 60_000 },
  );

  const results = latest.data;
  const sentence = useMemo(() => (results ? lede(results, territory.name, zone, now) : null), [results, territory.name, zone, now]);
  const start = now - 24 * HOUR;
  const recent = Object.fromEntries(
    sites.map((s) => [s.id, (month.data?.[s.id] ?? []).filter((p) => Date.parse(p.observed_at) >= start)]),
  );
  const yMax = axisMax(Object.values(recent).flatMap((points) => points.map((p) => p.value)), false);
  const rows = measures.data?.items ?? [];
  const typical = typicalError(rows, REFERENCE, 3);
  const failed = latest.error ?? results?.find((r) => r.error)?.error;

  return (
    <div className="page accueil">
      <header className="page-head">
        <h1>Les urgences de {territory.name}</h1>
        <p className="resume" aria-live="polite">
          {sentence ? (
            <>
              {sentence.opening} {sentence.figure ? <strong>{sentence.figure}</strong> : null} {sentence.rest}
            </>
          ) : (
            "Un instant..."
          )}
        </p>
      </header>

      <section className="bloc tableau" aria-label="Hôpital par hôpital">
        <ReadError message={failed} />
        <div className="tableau-tete" aria-hidden>
          <span>Hôpital</span>
          <span>{metrics.patients_waiting.label}</span>
          <span>Présents</span>
          <span>Civières occupées</span>
          <span>Prévu ensuite</span>
          <span>En attente, depuis 24 heures</span>
        </div>
        <ol className="tableau-lignes">
          {sites.map((site, index) => (
            <Ligne
              key={site.id}
              site={site}
              index={index}
              result={results?.find((r) => r.site.id === site.id)}
              month={month.data?.[site.id] ?? null}
              recent={recent[site.id]}
              forecasts={currentRun(forecasts.data?.[site.id]?.items ?? [], REFERENCE, now)}
              noForecast={forecasts.data ? "pas de prévision" : forecasts.error ? ABSENT : "..."}
              error={(hours) => typicalError(rows, REFERENCE, hours, site.id)?.error ?? null}
              zone={zone}
              now={now}
              start={start}
              yMax={yMax}
            />
          ))}
        </ol>
        <p className="note">
          <strong>D'habitude</strong> : un jour sur deux, à la même heure, le chiffre tombe dans cette fourchette.{" "}
          <strong>Prévu</strong> : ce qu'on attend si rien ne change.
        </p>
      </section>

      <div className="suite">
        <Question />
        <section aria-labelledby="confiance-titre">
          <h2 id="confiance-titre" className="h3">
            Peut-on s'y fier ?
          </h2>
          <p>
            {typical ? (
              <>
                Pour un hôpital, trois heures d'avance, on se trompe de <strong>{errorText(typical.error)}</strong>. C'est
                encore un essai.
              </>
            ) : (
              "Les prévisions sont encore à l'essai."
            )}
          </p>
          <a href={href("/verifier")}>Voir nos résultats</a>
        </section>
      </div>
    </div>
  );
}

function Ligne({
  site,
  index,
  result,
  month,
  recent,
  forecasts,
  noForecast,
  error,
  zone,
  now,
  start,
  yMax,
}: {
  site: Site;
  index: number;
  result: LatestResult | undefined;
  month: Point[] | null;
  recent: Point[];
  forecasts: ForecastBrief[];
  /** Ce qui s'affiche sans prévision : lecture en cours, échec ou rien d'émis. */
  noForecast: string;
  error: (hours: number) => number | null;
  zone: string;
  now: number;
  start: number;
  yMax: number;
}) {
  const latest = result?.latest ?? null;
  const state = freshness(result, now);
  const waiting = latest?.values.patients_waiting;
  const usual = habit(month ?? [], latest?.observed_at, waiting, zone);
  const next = nextForecast(forecasts, now);
  const gap = next ? error(next.horizon_h) : null;
  const known = latestRevisions(recent).map((p) => p.value).filter((v): v is number => v !== null);
  return (
    <li className={"piste" + (state.kind === "stale" ? " piste--perimee" : "")}>
      <div className="piste-identite">
        <h2>
          <SiteMark index={index} /> <a href={href("/observer/" + site.id)}>{siteLabel(site)}</a>
        </h2>
        <p className="piste-nom">{siteFullName(site)}</p>
        {state.kind === "fresh" || state.kind === "pending" ? null : <StatusTag kind={state.kind} detail={state.detail} />}
      </div>
      <div className="piste-valeurs">
        <p className="valeur">
          {result ? figure(waiting, "patients_waiting") : "..."} <span className="unite">en attente</span>
        </p>
        <p className="habitude">{usual ? <Habitude usual={usual} metric="patients_waiting" /> : null}</p>
      </div>
      <p className="case-fait">
        <span className="case-nom">Présents</span>
        <strong>{result ? figure(latest?.values.patients_present, "patients_present") : "..."}</strong>
      </p>
      <p className="case-fait">
        <span className="case-nom">Civières</span>
        <strong>{result ? figure(latest?.values.occupancy_pct, "occupancy_pct") : "..."}</strong>
      </p>
      <p className="case-fait case-prevu">
        <span className="case-nom">Prévu{next ? ` vers ${clock(next.target_at, zone)}` : ""}</span>
        {next ? (
          <>
            <strong>{num(next.point, 0)}</strong>{" "}
            <span className="case-detail">
              <span className="ordi">vers {clock(next.target_at, zone)}, </span>
              {gap === null ? "" : margin(gap, "patients_waiting")}
            </span>
          </>
        ) : (
          <span className="case-detail">{noForecast}</span>
        )}
      </p>
      <div className="piste-trace">
        {known.length ? (
          <MiniCourbe
            points={recent}
            forecasts={forecasts}
            start={start}
            end={now + SEALED_MS}
            fold={latest ? Date.parse(latest.observed_at) : null}
            yMax={yMax}
            caption={`En attente depuis 24 heures : entre ${num(Math.min(...known), 0)} et ${num(Math.max(...known), 0)} personnes.`}
          />
        ) : month === null ? (
          <Skeleton height={64} label="" />
        ) : (
          <p className="muted">Rien de publié depuis 24 heures.</p>
        )}
      </div>
    </li>
  );
}

/** Une question posée ici s'ouvre, avec sa réponse, sur la page Question. */
function Question() {
  const [text, setText] = useState("");
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (text.trim().length > 1) navigate("/interroger", { q: text.trim() });
  };
  return (
    <section aria-labelledby="question-titre">
      <h2 id="question-titre" className="h3">
        Une question ?
      </h2>
      <form className="champ" onSubmit={submit}>
        <input
          type="text"
          value={text}
          maxLength={800}
          aria-label="Votre question"
          placeholder="Combien à Jonquière ?"
          onChange={(e) => setText(e.target.value)}
        />
        <button type="submit" className="bouton bouton--plein">
          Demander
        </button>
      </form>
    </section>
  );
}
