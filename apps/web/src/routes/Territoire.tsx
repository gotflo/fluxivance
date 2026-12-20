import { lazy, Suspense, useMemo } from "react";
import { ChevronRight } from "lucide-react";
import { request, siteLabel, type Context, type Coverage } from "../data";
import { HOUR } from "../charts/time";
import { Boucle } from "../components/Boucle";
import { ReadError, SiteMark, Skeleton } from "../components/ui";
import { useLive } from "../live";
import { clock, num, shortDate, ZONE_NAMES, zoneAbbr } from "../lib/format";
import { change3h, freshness, latestAll, lede } from "../lib/latest";
import { href } from "../lib/router";
import { useNow, useResource } from "../useResource";
import type { ViewProps } from "./common";

export { change3h, freshness, latestAll };

const TerritoirePistes = lazy(() => import("./TerritoirePistes"));

/** Accueil « Pistes du territoire » : chaque site côte à côte, dans l'ordre géographique, sans classement. */
export function Territoire({ route, territory, sites, zone }: ViewProps) {
  const now = useNow(30_000);
  const { engine, beat } = useLive();
  const ids = sites.map((s) => s.id).join(",");

  const latest = useResource(ids ? `latest|${ids}|${beat}` : null, (signal) => latestAll(sites, signal), {
    refreshMs: 60_000,
  });
  const coverage = useResource(
    `coverage|${territory.id}|${beat}`,
    (signal) => request<{ items: Coverage[] }>("/archive/coverage", { territory: territory.id }, { signal }),
    { refreshMs: 10 * 60_000 },
  );
  const context = useResource("ctx|" + territory.id, (signal) => {
    const start = Date.now();
    return request<Context>(
      "/context",
      { territory: territory.id, from: new Date(start).toISOString(), to: new Date(start + 120 * 24 * HOUR).toISOString() },
      { signal },
    );
  });

  const results = latest.data ?? null;
  const sentence = useMemo(
    () => (results ? lede(results, territory.name, zone, now) : null),
    [results, territory.name, zone, now],
  );
  const coverageRows = coverage.data?.items ?? [];
  const coverageStart = Object.fromEntries(
    sites.map((s) => {
      const first = coverageRows.find((r) => r.site_id === s.id)?.first_observed_at;
      return [s.id, first ? Date.parse(first) : null];
    }),
  );
  const today = context.data?.days?.[0];
  const nextHoliday = context.data?.days?.find((d, i) => i > 0 && d.holiday);
  const minHours = engine?.archive.min_hours_7d ?? null;
  const target = engine?.archive.g1_target_hours ?? 168;
  const open = engine?.forecasting.ledger === "open";
  const issued = engine?.forecasting.forecasts ?? 0;
  const checked = engine?.forecasting.evaluations ?? 0;
  const firstObserved = coverageRows
    .map((r) => (r.first_observed_at ? Date.parse(r.first_observed_at) : null))
    .filter((v): v is number => v !== null);
  const archiveSince = firstObserved.length ? Math.min(...firstObserved) : null;

  return (
    <div className="page observer">
      <header className="page-head">
        <p className="eyebrow">Observer</p>
        <h1>Territoire de {territory.name}</h1>
        <p className="page-lede">
          {sites.length} urgences suivies, présentées dans l'ordre géographique, d'ouest en est. Relevés publics agrégés,
          sans classement.
        </p>
        {sentence ? (
          <p className="resume" aria-live="polite">
            {sentence.opening} <strong>{sentence.figure ?? ""}</strong> {sentence.rest}
            {sentence.latestAt ? (
              <>
                {" "}
                <span className="resume-source">
                  Relevé MSSS de <time dateTime={new Date(sentence.latestAt).toISOString()}>{clock(sentence.latestAt, zone)}</time>.
                </span>
              </>
            ) : null}
          </p>
        ) : null}
      </header>

      <ReadError message={latest.error} at={latest.failedAt} zone={zone} />

      <Suspense fallback={<Skeleton height={420} label="Chargement des pistes…" />}>
        <TerritoirePistes
          route={route}
          sites={sites}
          zone={zone}
          latest={results}
          coverageStart={coverageStart}
          beat={beat}
          now={now}
        />
      </Suspense>

      <div className="accueil-bas">
        <article className="bloc registre-bref" aria-labelledby="registre-titre">
          <p className="eyebrow">Registre en bref</p>
          <h2 id="registre-titre" className="h3">
            {!open
              ? "Aucune prévision réelle émise"
              : issued
                ? `${num(issued, 0)} prévision${issued > 1 ? "s" : ""} inscrite${issued > 1 ? "s" : ""} au registre`
                : "Registre ouvert, première émission attendue"}
          </h2>
          <p className="muted">
            L'archive tourne depuis le {archiveSince ? shortDate(archiveSince, zone) : "début de la collecte"}.{" "}
            {open
              ? checked
                ? `${num(checked, 0)} déjà comparée${checked > 1 ? "s" : ""} au relevé publié, modèle en ombre compris.`
                : "Aucune échéance n'a encore été comparée au relevé publié."
              : "Le registre s'ouvre après la décision G1."}{" "}
            Heures avec un lot sur les sept derniers jours, pour le site le moins couvert :{" "}
            <span className="num">{minHours ?? "—"}</span> sur {target}.
          </p>
          <ul className="couverture-liste">
            {sites.map((site, index) => {
              const c = coverageRows.find((r) => r.site_id === site.id);
              return (
                <li key={site.id}>
                  <span className="couverture-site">
                    <SiteMark index={index} /> {siteLabel(site)}
                  </span>
                  <span className="couverture-barre" aria-hidden>
                    <span style={{ transform: `scaleX(${Math.min(1, (c?.hours_7d ?? 0) / target)})` }} />
                  </span>
                  <span className="num">{c ? `${c.hours_7d} h` : "—"}</span>
                </li>
              );
            })}
          </ul>
          <p className="liens">
            <a className="lien" href={href("/anticiper")}>
              {open ? "Voir les prévisions" : "Voir l'avancement"} <ChevronRight aria-hidden size={14} />
            </a>
            <a className="lien" href={href("/verifier/preuves/demo")}>
              Démonstration synthétique <ChevronRight aria-hidden size={14} />
            </a>
          </p>
        </article>

        <article className="bloc chaine-bref">
          <Boucle engine={engine} zone={zone} title="La chaîne, en ce moment" />
          <a className="lien" href={href("/moteur")}>
            Ouvrir le moteur <ChevronRight aria-hidden size={14} />
          </a>
        </article>

        <article className="bloc reperes" aria-labelledby="reperes-titre">
          <p className="eyebrow">Repères du jour</p>
          {today ? (
            <>
              <h2 id="reperes-titre" className="h3 capitalize">
                {today.season}
              </h2>
              <p>
                {today.holiday ? `Jour férié : ${today.holiday}.` : "Aucun jour férié aujourd'hui."}{" "}
                {nextHoliday ? `Prochain férié : ${nextHoliday.holiday}, le ${shortDate(nextHoliday.start_utc, zone)}.` : ""}
              </p>
              <p className="muted">
                Heure locale : <abbr title={ZONE_NAMES[zoneAbbr(now, zone)] ?? zone}>{zoneAbbr(now, zone)}</abbr>.
              </p>
            </>
          ) : (
            <p id="reperes-titre" className="muted">
              {context.error ? "Calendrier non disponible." : "Lecture du calendrier…"}
            </p>
          )}
          <a className="lien" href={href("/comprendre")}>
            Contexte et profils horaires <ChevronRight aria-hidden size={14} />
          </a>
        </article>
      </div>
    </div>
  );
}
