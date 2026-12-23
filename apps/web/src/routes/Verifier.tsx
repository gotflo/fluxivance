import { ChevronRight, ExternalLink, ListChecks } from "lucide-react";
import {
  metrics,
  request,
  siteLabel,
  METRICS,
  type ForecastList,
  type Metric,
  type MetricList,
  type Source,
} from "../data";
import { num, pct, shortDate, signed, stamp } from "../lib/format";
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
      <PageHead verb="Vérifier" title={section === "validation" ? "Validation prospective" : section === "preuves" ? "Registre des preuves" : "Sources de données"}>
        <p>
          {section === "validation"
            ? "Les résultats défavorables sont publiés au même titre que les autres. Modèle et baseline sont comparés sur les mêmes cibles."
            : section === "preuves"
              ? "Toutes les prévisions émises, triées par échéance décroissante, jamais par erreur. Chaque ligne ouvre sa fiche de preuve."
              : "Cycle de qualification de chaque source : une source n’alimente le produit qu’une fois ses droits vérifiés et sa qualification documentée."}
        </p>
      </PageHead>
      <Tabs
        label="Sections de Vérifier"
        value={section}
        tabs={[
          { value: "validation", label: "Validation", href: href("/verifier") },
          { value: "preuves", label: "Registre des preuves", href: href("/verifier/preuves") },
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
          label="Site"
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
          label="Indicateur"
          value={metric}
          options={METRICS.map((m) => ({ value: m, label: metrics[m].menu }))}
          onChange={(m) => replaceQuery(route, { m: m === "patients_waiting" ? null : m })}
        />
      </div>
      <ReadError message={data.error} at={data.failedAt} zone={zone} />
      {data.loading ? (
        <Skeleton height={160} label="Lecture des évaluations…" />
      ) : data.data?.gate ? (
        <Empty title="Aucune évaluation réelle à publier." icon={ListChecks}>
          <p>
            Le registre prospectif n’est pas encore ouvert dans la base réelle : {data.data.message} Aucun score n’est
            affiché tant qu’aucune prévision réelle n’a été émise puis vérifiée.
          </p>
          <p>
            Pour voir à quoi ressemble une preuve vérifiée, ouvrez la{" "}
            <a href={href("/verifier/preuves/demo")}>démonstration synthétique</a> (jamais mêlée à cette page).
          </p>
        </Empty>
      ) : !rows.length ? (
        <Empty title="Aucune prévision échue pour ces filtres." />
      ) : (
        <>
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
            Les résultats défavorables sont publiés au même titre que les autres. Un modèle en ombre est mesuré aux mêmes
            échéances, mais ses prévisions ne sont pas affichées.
          </p>
        </>
      )}
    </section>
  );
}

function Registre({ route, sites, zone }: ViewProps) {
  const siteId = route.query.get("site") ?? sites[0]?.id;
  const filter = route.query.get("filtre") ?? "toutes";
  const data = useResource(siteId ? "registre|" + siteId : null, (signal) =>
    request<ForecastList>("/sites/" + encodeURIComponent(siteId!) + "/forecasts", { limit: "500" }, { signal }),
  );
  const items = (data.data?.items ?? []).filter((f) =>
    filter === "echues"
      ? f.evaluation_status === "pending" || f.evaluation_status === "missing"
      : filter === "hors"
        ? f.covered === false
        : true,
  );
  return (
    <section className="bloc">
      <div className="controls">
        <Segmented
          label="Site"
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
          label="Filtre"
          value={filter}
          options={[
            { value: "toutes", label: "Toutes" },
            { value: "echues", label: "Échues non vérifiées" },
            { value: "hors", label: "Hors intervalle" },
          ]}
          onChange={(f) => replaceQuery(route, { filtre: f === "toutes" ? null : f })}
        />
      </div>
      <ReadError message={data.error} at={data.failedAt} zone={zone} />
      {data.loading ? (
        <Skeleton height={160} label="Lecture du registre…" />
      ) : data.data?.status === "awaiting_g1" ? (
        <Empty title="Registre ouvert, aucune prévision réelle émise." icon={ListChecks}>
          <p>{data.data.message}</p>
          <p>
            <a href={href("/verifier/preuves/demo")}>Ouvrir la fiche de preuve de démonstration (synthétique)</a>
          </p>
        </Empty>
      ) : !items.length ? (
        <Empty title="Aucune prévision pour ces filtres." />
      ) : (
        <div className="table-scroll">
          <table className="table-registre table-fiches">
            <thead>
              <tr>
                <th scope="col">Échéance</th>
                <th scope="col">Indicateur</th>
                <th scope="col">Horizon</th>
                <th scope="col">Modèle</th>
                <th scope="col">Prévu</th>
                <th scope="col">Observé</th>
                <th scope="col">Écart</th>
                <th scope="col">Statut</th>
                <th scope="col">
                  <span className="visually-hidden">Fiche</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {items.map((f) => (
                <tr key={f.id}>
                  <td data-label="Échéance">
                    <time dateTime={f.target_at}>{stamp(f.target_at, zone)}</time>
                  </td>
                  <td data-label="Indicateur">{metrics[f.metric]?.menu ?? f.metric}</td>
                  <td className="num" data-label="Horizon">
                    +{f.horizon_h} h
                  </td>
                  <td data-label="Modèle">{f.model_version}</td>
                  <td className="num" data-label="Prévu">
                    <strong>{num(f.point, 0)}</strong>
                    {f.q10 !== null && f.q90 !== null ? ` (${num(f.q10, 0)} à ${num(f.q90, 0)})` : null}
                  </td>
                  <td className="num" data-label="Observé">
                    {num(f.actual, 0)}
                  </td>
                  <td className="num" data-label="Écart">
                    {signed(f.error, 1)}
                  </td>
                  <td data-label="Statut">
                    <StatusTag kind={evaluationTag(f.evaluation_status)} />
                  </td>
                  <td data-label="Fiche">
                    <a href={href("/verifier/preuves/" + f.id)}>
                      Preuve <ChevronRight aria-hidden size={14} />
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

const STEPS = ["documentée", "téléchargée", "analysée", "droits vérifiés", "qualifiée"];
const STEP_OF: Record<string, number> = {
  documented: 0,
  downloaded: 1,
  parsed: 2,
  rights_verified: 3,
  qualified: 4,
};
const NAMES: Record<string, string> = {
  patient_quebec: "Temps aux Urgences (patient.quebec)",
  msss_stretchers: "MSSS · Civières (Données Québec)",
  msss_people: "MSSS · Personnes (Données Québec)",
  boussole_archive: "Boussole · archive",
  boussole_sites: "Boussole · sites",
  github_archive: "Archive GitHub tierce",
  github_sites: "Sites (dépôt GitHub tiers)",
  eccc_swob_sample: "ECCC · météo horaire (SWOB)",
  eccc_climate_sample: "ECCC · climat horaire",
  hydro_meteo: "Hydrométéo",
  saaq: "SAAQ · collisions",
  mtmd: "MTMD · entraves",
  saguenay_road: "Ville de Saguenay · entraves",
};

function Sources({ zone }: ViewProps) {
  const data = useResource("sources", (signal) => request<{ items: Source[] }>("/sources", {}, { signal }));
  const items = data.data?.items ?? [];
  const groups: [string, Source[]][] = [
    ["Utilisées par le produit", items.filter((s) => s.enabled && s.qualification_status === "qualified")],
    ["Candidates", items.filter((s) => !(s.enabled && s.qualification_status === "qualified") && s.qualification_status !== "rejected")],
    ["Écartées", items.filter((s) => s.qualification_status === "rejected")],
  ];
  return (
    <section>
      <ReadError message={data.error} at={data.failedAt} zone={zone} />
      {data.loading ? <Skeleton height={200} label="Lecture du registre des sources…" /> : null}
      {groups.map(([title, list]) =>
        list.length ? (
          <div key={title} className="sources-groupe">
            <h2 className="h3">
              {title} <span className="muted num">({list.length})</span>
            </h2>
            {list.map((s) => {
              const step = STEP_OF[s.qualification_status] ?? -1;
              return (
                <article key={s.id} className="source bloc">
                  <header className="source-tete">
                    <h3>{NAMES[s.id] ?? s.id}</h3>
                    <span className="muted">
                      {s.enabled ? "Activée" : "Non activée"} · vérifiée le {shortDate(s.checked_at, zone)}
                    </span>
                  </header>
                  {s.qualification_status === "rejected" ? (
                    <p className="etat etat--ecart">Écartée : non utilisée par le produit.</p>
                  ) : (
                    <ol className="cycle" aria-label={`Cycle de qualification : ${STEPS[step] ?? s.qualification_status}`}>
                      {STEPS.map((label, i) => (
                        <li key={label} data-done={i <= step ? "" : undefined} data-current={i === step ? "" : undefined}>
                          <span className="num">{i + 1}</span> {label}
                        </li>
                      ))}
                    </ol>
                  )}
                  {s.scope ? <p>{s.scope}</p> : null}
                  {s.attribution ? <p className="muted">{s.attribution}</p> : null}
                  <p className="liens">
                    {s.url ? (
                      <a href={s.url} target="_blank" rel="noreferrer">
                        Point d’accès <ExternalLink aria-hidden size={12} />
                      </a>
                    ) : null}
                    {s.license_url ? (
                      <a href={s.license_url} target="_blank" rel="noreferrer">
                        Licence <ExternalLink aria-hidden size={12} />
                      </a>
                    ) : null}
                  </p>
                </article>
              );
            })}
          </div>
        ) : null,
      )}
    </section>
  );
}
