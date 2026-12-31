import { request, type Source } from "../data";
import { shortDate } from "../lib/format";
import { href } from "../lib/router";
import { PageHead, ReadError, Skeleton } from "../components/ui";
import { useResource } from "../useResource";
import type { ViewProps } from "./common";

const NAMES: Record<string, string> = {
  patient_quebec: "Temps aux Urgences (patient.quebec)",
  msss_stretchers: "Civières, ministère de la Santé (Données Québec)",
  msss_people: "Personnes, ministère de la Santé (Données Québec)",
  boussole_archive: "Boussole, archive",
  boussole_sites: "Boussole, hôpitaux",
  github_archive: "Archive publiée sur GitHub par un tiers",
  github_sites: "Liste d'hôpitaux publiée sur GitHub par un tiers",
  eccc_swob_sample: "Météo heure par heure (Environnement Canada)",
  eccc_climate_sample: "Climat heure par heure (Environnement Canada)",
  hydro_meteo: "Hydrométéo",
  saaq: "Collisions (Société de l'assurance automobile)",
  mtmd: "Entraves routières (ministère des Transports)",
  saguenay_road: "Entraves routières (Ville de Saguenay)",
};

/** Dit en mots courants ce que le registre décrit pour les spécialistes. */
const PLAIN: Record<string, string> = {
  patient_quebec: "Les chiffres publics des trois urgences, relus toutes les 15 minutes. Aucun dossier de patient.",
};

const inUse = (s: Source) => s.enabled && s.qualification_status === "qualified";

export function Sources({ zone }: ViewProps) {
  const data = useResource("sources", (signal) => request<{ items: Source[] }>("/sources", {}, { signal }));
  const items = data.data?.items ?? [];
  const others = items.filter((s) => !inUse(s));
  return (
    <div className="page sources">
      <PageHead title="D'où viennent les chiffres">
        <p>Le site n'utilise que des chiffres publics, après avoir vérifié qu'il en a le droit.</p>
      </PageHead>
      <ReadError message={data.error} kept={!!data.data} />
      {data.loading ? <Skeleton height={160} /> : null}
      {items.filter(inUse).map((s) => (
        <section key={s.id} className="bloc">
          <h2 className="h3">{NAMES[s.id] ?? s.id}</h2>
          <p>{PLAIN[s.id] ?? s.scope}</p>
          {s.attribution ? <p className="note">{s.attribution}</p> : null}
          <Liens source={s} zone={zone} />
        </section>
      ))}
      {others.length ? (
        <details className="repli">
          <summary>Les {others.length} autres sources étudiées</summary>
          <p className="note">Aucune ne sert au site : droits à confirmer, pas de gain mesuré, ou source écartée.</p>
          <ul className="sources-autres">
            {others.map((s) => (
              <li key={s.id}>
                <strong>{NAMES[s.id] ?? s.id}</strong>
                <span className="muted">{s.qualification_status === "rejected" ? "Écartée" : "Pas utilisée"}</span>
                <Liens source={s} zone={zone} />
              </li>
            ))}
          </ul>
        </details>
      ) : null}
      <p>
        <a href={href("/")}>Voir les trois hôpitaux</a>
      </p>
    </div>
  );
}

function Liens({ source, zone }: { source: Source; zone: string }) {
  return (
    <p className="liens">
      {source.url ? (
        <a href={source.url} target="_blank" rel="noreferrer">
          Voir la source
        </a>
      ) : null}
      {source.license_url ? (
        <a href={source.license_url} target="_blank" rel="noreferrer">
          Licence
        </a>
      ) : null}
      <span className="muted">Vérifiée le {shortDate(source.checked_at, zone)}</span>
    </p>
  );
}
