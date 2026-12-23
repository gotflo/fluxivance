import { lazy, Suspense, useMemo } from "react";
import { request, type Coverage, type MetricList } from "../data";
import { ReadError, Skeleton } from "../components/ui";
import { errorText, REFERENCE, typicalError } from "../lib/clair";
import { change3h, freshness, latestAll, lede } from "../lib/latest";
import { href } from "../lib/router";
import { useNow, useResource } from "../useResource";
import type { ViewProps } from "./common";

export { change3h, freshness, latestAll };

const TerritoirePistes = lazy(() => import("./TerritoirePistes"));

/** Accueil « Pistes du territoire » : chaque site côte à côte, dans l'ordre géographique, sans classement. */
export function Territoire({ route, territory, sites, zone }: ViewProps) {
  const now = useNow(30_000);
  const ids = sites.map((s) => s.id).join(",");

  const latest = useResource(ids ? `latest|${ids}` : null, (signal) => latestAll(sites, signal), {
    refreshMs: 60_000,
  });
  const coverage = useResource(
    `coverage|${territory.id}`,
    (signal) => request<{ items: Coverage[] }>("/archive/coverage", { territory: territory.id }, { signal }),
    { refreshMs: 10 * 60_000 },
  );
  const measures = useResource(
    "metrics|tout",
    (signal) => request<MetricList>("/validation/metrics", {}, { signal }),
    { refreshMs: 10 * 60_000 },
  );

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
  const rows = measures.data?.items ?? [];
  const typical = typicalError(rows.filter((r) => r.metric === "patients_waiting"), REFERENCE, 3);

  return (
    <div className="page observer">
      <header className="page-head">
        <h1>Les urgences de {territory.name}</h1>
        {sentence ? (
          <p className="resume" aria-live="polite">
            {sentence.opening} <strong>{sentence.figure ?? ""}</strong> {sentence.rest}
          </p>
        ) : null}
        <p className="page-lede">
          Combien de personnes attendent, et ce qui est prévu ensuite. Un projet indépendant du ministère et des hôpitaux,
          qui ne sert pas à choisir une urgence.
        </p>
      </header>

      <ReadError message={latest.error} at={latest.failedAt} zone={zone} />

      <Suspense fallback={<Skeleton height={420} label="Chargement des hôpitaux..." />}>
        <TerritoirePistes
          route={route}
          sites={sites}
          zone={zone}
          latest={results}
          coverageStart={coverageStart}
          typical={(metric, horizon, site) =>
            typicalError(rows.filter((r) => r.metric === metric), REFERENCE, horizon, site)?.error ?? null
          }
          now={now}
        />
      </Suspense>

      <div className="accueil-bas">
        <article className="bloc" aria-labelledby="confiance-titre">
          <h2 id="confiance-titre" className="h3">
            Peut-on se fier aux prévisions ?
          </h2>
          {typical ? (
            <p>
              Avec prudence : c'est un essai. Trois heures à l'avance, l'écart moyen avec le chiffre réel est de{" "}
              <strong>{errorText(typical.error)}</strong> par hôpital.
            </p>
          ) : (
            <p>
              {measures.data
                ? "Aucune prévision n'a encore été comparée à un chiffre publié."
                : measures.error
                  ? "Les résultats ne sont pas lisibles pour l'instant."
                  : "Lecture des résultats..."}
            </p>
          )}
          <p className="muted">
            La prévision affichée est la plus simple possible : elle suppose que rien ne change et répète le dernier chiffre
            connu. Un modèle plus avancé est à l'essai.
          </p>
          <a className="lien" href={href("/verifier")}>
            Voir les résultats
          </a>
        </article>

        <article className="bloc" aria-labelledby="methode-titre">
          <h2 id="methode-titre" className="h3">
            Comment ça marche
          </h2>
          <ol className="methode">
            <li>Fluxivance garde chaque chiffre publié par le ministère. « D'habitude » donne la fourchette de la moitié des jours d'avant, à la même heure.</li>
            <li>Il enregistre une prévision avant de connaître la suite. Elle ne peut plus être changée.</li>
            <li>Il la compare ensuite au chiffre réel et publie l'écart, bon ou mauvais.</li>
          </ol>
          <a className="lien" href={href("/interroger")}>
            Poser une question
          </a>
        </article>
      </div>
    </div>
  );
}
