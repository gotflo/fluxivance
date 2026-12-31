import { useMemo, useState } from "react";
import {
  request,
  siteLabel,
  type ForecastBrief,
  type ForecastList,
  type Metric,
  type MetricList,
  type MetricRow,
  type Site,
} from "../data";
import { ABSENT, clock, dayLabel, localDateKey, num, pct, signed } from "../lib/format";
import { errorText, figure, modelName, REFERENCE, typicalError } from "../lib/clair";
import { unverified } from "../lib/proof";
import { href, replaceQuery } from "../lib/router";
import { ChoixHopital, ChoixMesure, Empty, PageHead, ReadError, SiteMark, Sections, Skeleton } from "../components/ui";
import { useNow, useResource } from "../useResource";
import { carried, metricOf, type ViewProps } from "./common";
import { FichePreuve } from "./FichePreuve";
import { Sources } from "./Sources";

export function Verifier(props: ViewProps) {
  const [section, id] = props.route.parts;
  // Une fiche par preuve : le recalcul affiché ne passe pas d'une fiche à l'autre.
  if (section === "preuves" && id) return <FichePreuve key={id} {...props} id={id} />;
  if (section === "sources") return <Sources {...props} />;
  const past = section === "preuves";
  const kept = { m: carried(metricOf(props.route)), site: props.route.query.get("site") };
  return (
    <div className="page verifier">
      <PageHead
        before={
          <Sections
            label="Fiabilité"
            value={past ? "preuves" : "resultats"}
            tabs={[
              { value: "resultats", label: "Résultats", href: href("/verifier", kept) },
              { value: "preuves", label: "Prévisions passées", href: href("/verifier/preuves", kept) },
            ]}
          />
        }
        title={past ? "Prévu, puis arrivé" : "Peut-on se fier aux prévisions ?"}
      >
        <p>
          {past
            ? "Touchez un chiffre prévu pour voir sa preuve. Rien n'est effacé, même quand on s'est trompé."
            : "Chaque prévision est comparée au chiffre publié ensuite."}
        </p>
      </PageHead>
      {past ? <Passees {...props} /> : <Resultats {...props} />}
    </div>
  );
}

function PasEncore() {
  return (
    <Empty title="Aucune prévision comparée pour le moment.">
      <p>
        <a href={href("/verifier/preuves/demo")}>Voir un exemple fictif</a>
      </p>
    </Empty>
  );
}

function Resultats({ route, sites }: ViewProps) {
  const metric = metricOf(route);
  const data = useResource(`metrics|${metric}`, (signal) => request<MetricList>("/validation/metrics", { metric }, { signal }));
  const rows = data.data?.items ?? [];
  return (
    <section className="bloc" aria-label="Résultats">
      <ChoixMesure route={route} metric={metric} />
      <ReadError message={data.error} kept={!!data.data} />
      {data.loading ? (
        <Skeleton height={240} />
      ) : !data.data ? null : !rows.length ? (
        <PasEncore />
      ) : (
        <>
          <Bilan rows={rows} metric={metric} sites={sites} />
          <details className="repli">
            <summary>Tableau complet, pour les spécialistes</summary>
            <Detail rows={rows} sites={sites} chosen={route.query.get("site")} metric={metric} />
          </details>
        </>
      )}
    </section>
  );
}

/** La réponse d'abord : l'écart moyen de la prévision affichée, puis ce que donne le modèle à l'essai. */
function Bilan({ rows, metric, sites }: { rows: MetricRow[]; metric: Metric; sites: Site[] }) {
  const horizons = [...new Set(rows.map((r) => r.horizon_h))].sort((a, b) => a - b);
  const near = typicalError(rows, REFERENCE, horizons[0]);
  const far = typicalError(rows, REFERENCE, horizons[horizons.length - 1]);
  const trial = rows.filter((r) => r.role === "shadow" && r.mae !== null && r.baseline_mae !== null);
  const better = trial.filter((r) => (r.mae as number) < (r.baseline_mae as number)).length;
  const compared = rows.filter((r) => r.model_version === REFERENCE).reduce((sum, r) => sum + r.n, 0);
  return (
    <div className="bilan">
      {near && far ? (
        <p className="verdict">
          Une heure d'avance : on se trompe de <strong>{errorText(near.error, metric)}</strong>. Six heures d'avance :{" "}
          <strong>{errorText(far.error, metric)}</strong>.
        </p>
      ) : null}
      <table className="table-bilan">
        <caption>Erreur moyenne, en {metric === "occupancy_pct" ? "points" : "personnes"}</caption>
        <thead>
          <tr>
            <th scope="col">Hôpital</th>
            {horizons.map((h) => (
              <th key={h} scope="col">
                À {h} h
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sites.map((s, index) => (
            <tr key={s.id}>
              <th scope="row">
                <SiteMark index={index} /> <a href={href("/observer/" + s.id, { m: carried(metric) })}>{siteLabel(s)}</a>
              </th>
              {horizons.map((h) => {
                const e = typicalError(rows, REFERENCE, h, s.id);
                return <td key={h}>{e ? num(Math.max(1, Math.round(e.error)), 0) : ABSENT}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="note">
        Mesuré sur {num(compared, 0)} prévisions. La méthode est simple : elle répète le dernier chiffre connu.
        {trial.length ? (
          <>
            {" "}
            Un modèle plus avancé est à l'essai. Il se trompe moins dans {better} comparaison{better > 1 ? "s" : ""} sur{" "}
            {trial.length}, mais il faut au moins 30 jours pour en juger.
          </>
        ) : null}
      </p>
    </div>
  );
}

/** Un hôpital à la fois : douze lignes au lieu de trente-six. */
function Detail({ rows, sites, chosen, metric }: { rows: MetricRow[]; sites: Site[]; chosen: string | null; metric: Metric }) {
  const site = sites.find((s) => s.id === chosen) ?? sites[0];
  return (
    <>
      <ChoixHopital sites={sites} current={site?.id ?? ""} to={(id) => href("/verifier", { site: id, m: carried(metric) })} />
      <p className="note">
        MAE : erreur absolue moyenne. Base : dernier chiffre répété, aux mêmes heures. Indice : 1 - MAE / MAE de base, sans
        test statistique. En ombre : mesuré, sans être affiché.
      </p>
      <div className="table-scroll" tabIndex={0} role="region" aria-label="Tableau complet">
        <table className="table-fiches">
          <thead>
            <tr>
              <th scope="col">Modèle</th>
              <th scope="col">Horizon</th>
              <th scope="col">Vérifiées</th>
              <th scope="col">En attente</th>
              <th scope="col">Sans valeur</th>
              <th scope="col">Abstentions</th>
              <th scope="col">MAE</th>
              <th scope="col">Biais</th>
              <th scope="col">MAE de base</th>
              <th scope="col">Indice</th>
              <th scope="col">Couverture 80 %</th>
            </tr>
          </thead>
          <tbody>
            {rows
              .filter((r) => r.site_id === site?.id)
              .map((r) => (
                <tr key={`${r.horizon_h}|${r.model_version}`}>
                  <th scope="row">
                    {r.model_version}
                    {r.role === "shadow" ? " (en ombre)" : ""}
                  </th>
                  <td data-label="Horizon">+{r.horizon_h} h</td>
                  <td data-label="Vérifiées">
                    {r.verified} sur {r.eligible}
                  </td>
                  <td data-label="En attente">{r.pending}</td>
                  <td data-label="Sans valeur">{r.eligible - r.verified - r.pending}</td>
                  <td data-label="Abstentions">{r.abstained}</td>
                  <td data-label="MAE">{num(r.mae, 2)}</td>
                  <td data-label="Biais">{signed(r.bias, 2)}</td>
                  <td data-label="MAE de base">{num(r.baseline_mae, 2)}</td>
                  <td data-label="Indice">{num(r.skill, 2)}</td>
                  <td data-label="Couverture 80 %">
                    {r.interval_coverage === null ? "sans objet" : pct(r.interval_coverage * 100, 0)}
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

const ROWS = 24;
const HOUR = 3_600_000;

/** Une ligne par heure : le chiffre arrivé, puis ce qui était prévu une, trois et six heures avant. */
function Passees({ route, sites, zone }: ViewProps) {
  const now = useNow(60_000);
  const [shown, setShown] = useState(ROWS);
  const asked = route.query.get("site");
  const site = sites.find((s) => s.id === asked) ?? sites[0];
  const metric = metricOf(route);
  const model = route.query.get("modele") ?? REFERENCE;
  const data = useResource(site ? `passees|${site.id}|${metric}` : null, (signal) =>
    request<ForecastList>(
      "/sites/" + encodeURIComponent(site.id) + "/forecasts",
      { metric, limit: "500", brief: "true" },
      { signal },
    ),
  );
  const listed = data.data?.items ?? [];
  const models = [...new Set(listed.map((f) => f.model_version))].sort(
    (a, b) => Number(b === REFERENCE) - Number(a === REFERENCE) || a.localeCompare(b),
  );
  const minute = Math.floor(now / 60_000);
  const horizons = [...new Set(listed.map((f) => f.horizon_h))].sort((a, b) => a - b);
  const hours = useMemo(() => {
    const byTarget = new Map<string, ForecastBrief[]>();
    for (const f of listed) {
      if (f.model_version !== model || Date.parse(f.target_at) > minute * 60_000) continue;
      byTarget.set(f.target_at, [...(byTarget.get(f.target_at) ?? []), f]);
    }
    return [...byTarget.entries()].sort(([a], [b]) => Date.parse(b) - Date.parse(a));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data.data, model, minute]);
  return (
    <section className="bloc" aria-label="Prévisions passées">
      <div className="controls">
        <ChoixHopital
          sites={sites}
          current={site?.id ?? ""}
          to={(id) => href("/verifier/preuves", { site: id, m: carried(metric), modele: route.query.get("modele") })}
        />
        <ChoixMesure route={route} metric={metric} />
      </div>
      <ReadError message={data.error} kept={!!data.data} />
      {data.loading ? (
        <Skeleton height={320} />
      ) : !data.data ? null : !hours.length ? (
        <PasEncore />
      ) : (
        <>
          <div className="table-scroll">
            <table className="table-passees">
              <thead>
                <tr>
                  <th scope="col">Heure</th>
                  <th scope="col">Arrivé</th>
                  {horizons.map((h) => (
                    <th key={h} scope="col">
                      <span className="ligne-tel">Prévu</span> à {h} h
                    </th>
                  ))}
                </tr>
              </thead>
              {parJour(hours.slice(0, shown), zone).map(([day, rows]) => (
                <tbody key={day}>
                  <tr className="jour">
                    <th scope="rowgroup" colSpan={horizons.length + 2}>
                      {dayLabel(rows[0][0], zone)}
                    </th>
                  </tr>
                  {rows.map(([target, list]) => {
                    const actual = list.find((f) => f.actual !== null)?.actual ?? null;
                    return (
                      <tr key={target}>
                        <th scope="row">
                          <time dateTime={target}>{clock(target, zone)}</time>
                        </th>
                        <td>
                          {actual !== null ? (
                            <strong>{figure(actual, metric)}</strong>
                          ) : (
                            <span className="muted">
                              {/* Au bout de trois heures, on ne l'attend plus vraiment. */}
                              {now - Date.parse(target) > 3 * HOUR && unverified(list[0].evaluation_status, true, "").tone === "scellee"
                                ? "pas publié"
                                : unverified(list[0].evaluation_status, true, "").short}
                            </span>
                          )}
                        </td>
                        {horizons.map((h) => {
                          const f = list.find((x) => x.horizon_h === h);
                          return (
                            <td key={h}>
                              {f ? (
                                <a href={href("/verifier/preuves/" + f.id)}>{f.point === null ? "aucune" : figure(f.point, metric)}</a>
                              ) : (
                                ABSENT
                              )}
                            </td>
                          );
                        })}
                      </tr>
                    );
                  })}
                </tbody>
              ))}
            </table>
          </div>
          {hours.length > shown ? (
            <button type="button" className="bouton" onClick={() => setShown((n) => n + ROWS)}>
              Montrer la suite
            </button>
          ) : null}
        </>
      )}
      <div className="bloc-pied">
        {site ? <a className="lien-seul" href={href("/observer/" + site.id, { m: carried(metric) })}>Voir {siteLabel(site)} maintenant</a> : null}
        {models.length > 1 ? (
          <label className="choix">
            Méthode{" "}
            <select value={model} onChange={(e) => replaceQuery(route, { modele: e.target.value === REFERENCE ? null : e.target.value })}>
              {models.map((m) => (
                <option key={m} value={m}>
                  {modelName(m)}
                </option>
              ))}
            </select>
          </label>
        ) : null}
      </div>
    </section>
  );
}

type Hour = [string, ForecastBrief[]];

function parJour(hours: Hour[], zone: string): [string, Hour[]][] {
  const days = new Map<string, Hour[]>();
  for (const hour of hours) {
    const key = localDateKey(Date.parse(hour[0]), zone);
    days.set(key, [...(days.get(key) ?? []), hour]);
  }
  return [...days.entries()];
}
