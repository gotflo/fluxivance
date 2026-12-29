import { useState } from "react";
import { ListChecks } from "lucide-react";
import {
  metrics,
  request,
  siteLabel,
  METRICS,
  type ForecastList,
  type Metric,
  type MetricList,
  type MetricRow,
  type Site,
  type Source,
} from "../data";
import { duration, num, pct, shortDate, signed, stamp } from "../lib/format";
import { errorText, modelName, REFERENCE, typicalError } from "../lib/clair";
import { href, replaceQuery } from "../lib/router";
import { Empty, PageHead, ReadError, Segmented, SiteMark, Skeleton, StatusTag, Tabs, evaluationTag } from "../components/ui";
import { useResource } from "../useResource";
import { siteIndex, type ViewProps } from "./common";
import { FichePreuve } from "./FichePreuve";

type Section = "validation" | "preuves" | "sources";

export function Verifier(props: ViewProps) {
  const { route } = props;
  const section: Section = route.parts[0] === "preuves" ? "preuves" : route.parts[0] === "sources" ? "sources" : "validation";
  if (section === "preuves" && route.parts[1]) {
    // Une fiche par preuve : le recalcul affiché ne passe pas d'une fiche à l'autre.
    return <FichePreuve key={route.parts[1]} {...props} id={route.parts[1]} />;
  }
  return (
    <div className="page verifier">
      <PageHead title={section === "validation" ? "Nos prévisions sont-elles bonnes ?" : section === "preuves" ? "Les prévisions passées" : "D'où viennent les chiffres"}>
        <p>
          {section === "validation"
            ? "On compare chaque prévision au chiffre publié ensuite. Les mauvais résultats sont montrés comme les bons."
            : section === "preuves"
              ? "Ce qui était prévu, ce qui est arrivé, et l'écart entre les deux. Rien n'est effacé. Touchez une date pour voir la preuve."
              : "Le site n'utilise que des chiffres publics, après avoir vérifié qu'il en a le droit."}
        </p>
      </PageHead>
      <Tabs
        label="Sections"
        value={section}
        tabs={[
          { value: "validation", label: "Résultats", href: href("/verifier") },
          { value: "preuves", label: "Prévisions passées", href: href("/verifier/preuves") },
          { value: "sources", label: "Sources", href: href("/verifier/sources") },
        ]}
      />
      {section === "validation" && <Validation {...props} />}
      {section === "preuves" && <Registre {...props} />}
      {section === "sources" && <Sources {...props} />}
    </div>
  );
}

function Validation({ route, sites, zone }: ViewProps) {
  const site = route.query.get("site") ?? "";
  const metric = (METRICS as string[]).includes(route.query.get("m") ?? "") ? (route.query.get("m") as Metric) : "patients_waiting";
  const data = useResource(`metrics|${site}|${metric}`, (signal) =>
    request<MetricList>("/validation/metrics", { ...(site ? { site } : {}), metric }, { signal }),
  );
  const rows = data.data?.items ?? [];
  return (
    <section className="bloc">
      <div className="controls">
        <Segmented
          label="Hôpital"
          value={site}
          options={[
            { value: "", label: "Tous" },
            ...sites.map((s, i) => ({
              value: s.id,
              label: (
                <>
                  <SiteMark index={i} /> {siteLabel(s)}
                </>
              ),
            })),
          ]}
          onChange={(id) => replaceQuery(route, { site: id || null })}
        />
        <Segmented
          label="Montrer"
          value={metric}
          options={METRICS.map((m) => ({ value: m, label: metrics[m].menu }))}
          onChange={(m) => replaceQuery(route, { m: m === "patients_waiting" ? null : m })}
        />
      </div>
      <ReadError message={data.error} at={data.failedAt} zone={zone} />
      {data.loading ? (
        <Skeleton height={160} label="Lecture des résultats..." />
      ) : data.data?.gate ? (
        <Empty title="Aucun résultat pour le moment." icon={ListChecks}>
          <p>
            Aucune prévision réelle n'a encore été comparée à un chiffre publié.
          </p>
          <p>
            Pour voir à quoi cela ressemblera, ouvrez{" "}
            <a href={href("/verifier/preuves/demo")}>un exemple fictif</a>.
          </p>
        </Empty>
      ) : !rows.length ? (
        <Empty title="Aucun résultat pour ce choix." />
      ) : (
        <>
          <Bilan rows={rows} metric={metric} sites={site ? sites.filter((s) => s.id === site) : sites} all={sites} />
          <details className="options options--bloc">
            <summary>Tableau complet, pour les spécialistes</summary>
            <div className="table-scroll">
              <table className="table-validation table-fiches">
                <caption>
                  Erreurs calculées sur les prévisions échues et vérifiées. MAE : erreur absolue moyenne. MAE base : celle du
                  dernier relevé prolongé, aux mêmes échéances. Indice = 1 - MAE / MAE base, sans test statistique : un écart
                  n'est pas un gain démontré.
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Site</th>
                    <th scope="col">Horizon</th>
                    <th scope="col">Modèle</th>
                    <th scope="col">Vérifiées</th>
                    <th scope="col">En attente</th>
                    <th scope="col">Sans valeur</th>
                    <th scope="col">Abstentions</th>
                    <th scope="col">MAE</th>
                    <th scope="col">Biais</th>
                    <th scope="col">MAE base</th>
                    <th scope="col">Indice</th>
                    <th scope="col">Couverture 80 %</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => {
                    const s = sites.find((x) => x.id === r.site_id);
                    return (
                      <tr key={`${r.site_id}|${r.horizon_h}|${r.model_version}`}>
                        <th scope="row">
                          {s ? (
                            <>
                              <SiteMark index={siteIndex(sites, s.id)} /> {siteLabel(s)}
                            </>
                          ) : (
                            r.site_id
                          )}
                        </th>
                        <td className="num" data-label="Horizon">
                          +{r.horizon_h} h
                        </td>
                        <td data-label="Modèle">
                          {r.model_version}
                          {r.role === "shadow" ? (
                            <span className="muted table-note">
                              en ombre{r.versions > 1 ? `, ${r.versions} versions` : ""}
                            </span>
                          ) : null}
                        </td>
                        <td className="num" data-label="Vérifiées">
                          {r.verified} sur {r.eligible}
                        </td>
                        <td className="num" data-label="En attente">
                          {r.pending}
                        </td>
                        <td className="num" data-label="Sans valeur">
                          {r.eligible - r.verified - r.pending}
                        </td>
                        <td className="num" data-label="Abstentions">
                          {r.abstained}
                        </td>
                        <td className="num" data-label="MAE">
                          {num(r.mae, 2)}
                        </td>
                        <td className="num" data-label="Biais">
                          {signed(r.bias, 2)}
                        </td>
                        <td className="num" data-label="MAE base">
                          {num(r.baseline_mae, 2)}
                        </td>
                        <td className="num" data-label="Indice">
                          {num(r.skill, 2)}
                        </td>
                        <td className="num" data-label="Couverture">
                          {r.interval_coverage === null ? "sans objet" : pct(r.interval_coverage * 100, 0)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <p className="muted">
              Un modèle en ombre est mesuré aux mêmes échéances, mais ses prévisions ne sont pas affichées.
            </p>
          </details>
        </>
      )}
    </section>
  );
}

/** La réponse d'abord : l'écart moyen de la prévision affichée, puis ce que donne le modèle à l'essai. */
function Bilan({ rows, metric, sites, all }: { rows: MetricRow[]; metric: Metric; sites: Site[]; all: Site[] }) {
  const horizons = [...new Set(rows.map((r) => r.horizon_h))].sort((a, b) => a - b);
  const near = typicalError(rows, REFERENCE, horizons[0]);
  const far = typicalError(rows, REFERENCE, horizons[horizons.length - 1]);
  const trial = rows.filter((r) => r.role === "shadow" && r.mae !== null && r.baseline_mae !== null);
  const better = trial.filter((r) => (r.mae as number) < (r.baseline_mae as number)).length;
  const compared = rows.filter((r) => r.model_version === REFERENCE).reduce((sum, r) => sum + r.n, 0);
  return (
    <>
      {near && far ? (
        <p className="verdict">
          À {horizons[0]} heure, on se trompe de <strong>{errorText(near.error, metric)}</strong>. À{" "}
          {horizons[horizons.length - 1]} heures, de <strong>{errorText(far.error, metric)}</strong> : c'est seulement un
          ordre de grandeur.
        </p>
      ) : null}
      <h2 className="h3">Écart moyen avec le chiffre réel, en {metric === "occupancy_pct" ? "points" : "personnes"}</h2>
      <div className="table-scroll">
        <table className="table-bilan">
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
            {sites.map((s) => (
              <tr key={s.id}>
                <th scope="row">
                  <SiteMark index={siteIndex(all, s.id)} /> {siteLabel(s)}
                </th>
                {horizons.map((h) => {
                  const e = typicalError(rows, REFERENCE, h, s.id);
                  return <td key={h}>{e ? num(Math.max(1, Math.round(e.error)), 0) : "pas encore"}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        Mesuré sur {num(compared, 0)} prévisions. La méthode affichée est la plus simple : elle répète le dernier chiffre
        connu. Les heures se comptent à partir de ce dernier chiffre.
      </p>
      {trial.length ? (
        <p>
          Un modèle plus avancé est à l'essai. Comparé à chaque hôpital et à chaque échéance, il se trompe moins{" "}
          {better} fois sur {trial.length} jusqu'ici. Il n'est pas encore affiché : il faut au moins 30 jours de prévisions
          pour en juger.
        </p>
      ) : null}
    </>
  );
}

const ROWS = 24;

function Registre({ route, sites, zone }: ViewProps) {
  const [shown, setShown] = useState(ROWS);
  const siteId = route.query.get("site") ?? sites[0]?.id;
  const metric = (METRICS as string[]).includes(route.query.get("m") ?? "") ? (route.query.get("m") as Metric) : "patients_waiting";
  const filter = route.query.get("filtre") ?? "comparees";
  const model = route.query.get("modele") ?? REFERENCE;
  const data = useResource(siteId ? `registre|${siteId}|${metric}` : null, (signal) =>
    request<ForecastList>("/sites/" + encodeURIComponent(siteId!) + "/forecasts", { metric, limit: "500", brief: "true" }, { signal }),
  );
  const listed = data.data?.items ?? [];
  const models = [...new Set(listed.map((f) => f.model_version))].sort(
    (a, b) => Number(b === REFERENCE) - Number(a === REFERENCE) || a.localeCompare(b),
  );
  const items = listed.filter(
    (f) => f.model_version === model && (filter === "toutes" || f.evaluation_status === "verified"),
  );
  return (
    <section className="bloc">
      <div className="controls">
        <Segmented
          label="Hôpital"
          value={siteId ?? ""}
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
        <details className="options" open={filter !== "comparees" || model !== REFERENCE || undefined}>
          <summary>Plus d'options</summary>
          <div className="controls">
            <Segmented
              label="Prévisions"
              value={filter}
              options={[
                { value: "comparees", label: "Comparées" },
                { value: "toutes", label: "Toutes" },
              ]}
              onChange={(f) => replaceQuery(route, { filtre: f === "comparees" ? null : f })}
            />
            {models.length > 1 ? (
              <Segmented
                label="Méthode de calcul"
                value={model}
                options={models.map((m) => ({ value: m, label: modelName(m) }))}
                onChange={(m) => replaceQuery(route, { modele: m === REFERENCE ? null : m })}
              />
            ) : null}
          </div>
        </details>
      </div>
      <ReadError message={data.error} at={data.failedAt} zone={zone} />
      {data.loading ? (
        <Skeleton height={160} label="Lecture des prévisions..." />
      ) : data.data?.status === "awaiting_g1" ? (
        <Empty title="Aucune prévision pour le moment." icon={ListChecks}>
          <p>
            <a href={href("/verifier/preuves/demo")}>Voir un exemple fictif</a>
          </p>
        </Empty>
      ) : !items.length ? (
        <Empty title="Aucune prévision pour ce choix." />
      ) : (
        <>
          <div className="table-scroll">
            <table className="table-registre table-fiches">
              <thead>
                <tr>
                  <th scope="col">Pour</th>
                  <th scope="col">Faite</th>
                  <th scope="col">Prévu</th>
                  <th scope="col">Réel</th>
                  <th scope="col">Écart</th>
                  {filter === "toutes" ? <th scope="col">État</th> : null}
                </tr>
              </thead>
              <tbody>
                {items.slice(0, shown).map((f) => (
                  <tr key={f.id}>
                    <td data-label="Pour">
                      <a href={href("/verifier/preuves/" + f.id)}>
                        <time dateTime={f.target_at}>{stamp(f.target_at, zone)}</time>
                      </a>
                    </td>
                    <td data-label="Faite">{duration((Date.parse(f.target_at) - Date.parse(f.generated_at)) / 60_000)} avant</td>
                    <td className="num" data-label="Prévu">
                      <strong>{num(f.point, 0)}</strong>
                      {f.q10 !== null && f.q90 !== null ? ` (${num(f.q10, 0)} à ${num(f.q90, 0)})` : null}
                    </td>
                    <td className="num" data-label="Réel">
                      {num(f.actual, 0)}
                    </td>
                    <td className="num" data-label="Écart">
                      {signed(f.error, 0)}
                    </td>
                    {filter === "toutes" ? (
                      <td data-label="État">
                        <StatusTag kind={evaluationTag(f.evaluation_status)} />
                      </td>
                    ) : null}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {items.length > shown ? (
            <button type="button" className="bouton" onClick={() => setShown((n) => n + ROWS * 4)}>
              Montrer la suite
            </button>
          ) : null}
        </>
      )}
    </section>
  );
}

const STEPS = ["repérée", "téléchargée", "analysée", "droits vérifiés", "acceptée"];
const STEP_OF: Record<string, number> = {
  documented: 0,
  downloaded: 1,
  parsed: 2,
  rights_verified: 3,
  qualified: 4,
};
const NAMES: Record<string, string> = {
  patient_quebec: "Temps aux Urgences (patient.quebec)",
  msss_stretchers: "MSSS, civières (Données Québec)",
  msss_people: "MSSS, personnes (Données Québec)",
  boussole_archive: "Boussole, archive",
  boussole_sites: "Boussole, sites",
  github_archive: "Archive GitHub tierce",
  github_sites: "Sites (dépôt GitHub tiers)",
  eccc_swob_sample: "ECCC, météo horaire (SWOB)",
  eccc_climate_sample: "ECCC, climat horaire",
  hydro_meteo: "Hydrométéo",
  saaq: "SAAQ, collisions",
  mtmd: "MTMD, entraves",
  saguenay_road: "Ville de Saguenay, entraves",
};

/** Dit en mots courants ce que le registre décrit pour les spécialistes. */
const PLAIN: Record<string, string> = {
  patient_quebec: "Les chiffres publics des trois urgences, relus toutes les 15 minutes. Aucun dossier de patient.",
};

function Sources({ zone }: ViewProps) {
  const data = useResource("sources", (signal) => request<{ items: Source[] }>("/sources", {}, { signal }));
  const items = data.data?.items ?? [];
  const inUse = (s: Source) => s.enabled && s.qualification_status === "qualified";
  const used = items.filter(inUse);
  const others: [string, Source[]][] = [
    ["Étudiées, pas utilisées", items.filter((s) => !inUse(s) && s.qualification_status !== "rejected")],
    ["Écartées", items.filter((s) => s.qualification_status === "rejected")],
  ];
  const count = items.length - used.length;
  return (
    <section>
      <ReadError message={data.error} at={data.failedAt} zone={zone} />
      {data.loading ? <Skeleton height={200} label="Lecture des sources..." /> : null}
      <Groupe title="La source du site" list={used} zone={zone} />
      {count ? (
        <details className="options options--bloc">
          <summary>Voir les {count} autres sources étudiées</summary>
          {others.map(([title, list]) => (
            <Groupe key={title} title={title} list={list} zone={zone} />
          ))}
        </details>
      ) : null}
    </section>
  );
}

function Groupe({ title, list, zone }: { title: string; list: Source[]; zone: string }) {
  if (!list.length) return null;
  return (
    <div className="sources-groupe">
      <h2 className="h3">{title}</h2>
      {list.map((s) => {
        const step = STEP_OF[s.qualification_status] ?? -1;
        return (
          <article key={s.id} className="source bloc">
            <header className="source-tete">
              <h3>{NAMES[s.id] ?? s.id}</h3>
              <span className="muted">
                {s.enabled ? "Utilisée" : "Pas utilisée"}, vérifiée le {shortDate(s.checked_at, zone)}
              </span>
            </header>
            {s.qualification_status === "rejected" ? (
              <p className="etat etat--ecart">Écartée.</p>
            ) : (
              <ol className="cycle" aria-label={`Étapes de vérification : ${STEPS[step] ?? s.qualification_status}`}>
                {STEPS.map((label, i) => (
                  <li key={label} data-done={i <= step ? "" : undefined} data-current={i === step ? "" : undefined}>
                    <span className="num">{i + 1}</span> {label}
                  </li>
                ))}
              </ol>
            )}
            {PLAIN[s.id] ?? s.scope ? <p>{PLAIN[s.id] ?? s.scope}</p> : null}
            {s.attribution ? <p className="muted">{s.attribution}</p> : null}
            <p className="liens">
              {s.url ? (
                <a href={s.url} target="_blank" rel="noreferrer">
                  Voir la source
                </a>
              ) : null}
              {s.license_url ? (
                <a href={s.license_url} target="_blank" rel="noreferrer">
                  Licence
                </a>
              ) : null}
            </p>
          </article>
        );
      })}
    </div>
  );
}
