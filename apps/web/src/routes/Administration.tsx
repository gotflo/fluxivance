import { useState, type FormEvent } from "react";
import { LockKeyhole } from "lucide-react";
import { request } from "../data";
import { ABSENT, clock, num, stamp } from "../lib/format";
import { PageHead } from "../components/ui";
import type { ViewProps } from "./common";

interface Job {
  started_at: string;
  finished_at: string | null;
  status: string;
  rows: number | null;
  http_status: number | null;
  error_code: string | null;
  source_id: string;
}
interface Overview {
  archive: {
    snapshots: number;
    observations: number;
    last_fetch: string | null;
    jobs_24h: number;
    failures_24h: number;
  };
  ledger: { ready: boolean; forecasts?: number; evaluations?: number; last_generated?: string | null };
  active_sources: string[];
}

const JOB_STATE: Record<string, string> = {
  ok: "succès",
  stale: "succès (source signalée ancienne)",
  running: "en cours",
  failed: "échec",
};

/** Consultation opérateur : le jeton reste en mémoire de la page, il n'est ni enregistré ni affiché. */
export function Administration({ zone }: ViewProps) {
  const [token, setToken] = useState("");
  const [data, setData] = useState<{ overview: Overview; jobs: Job[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const consult = async (event: FormEvent) => {
    event.preventDefault();
    if (!token) return;
    setBusy(true);
    setError(null);
    try {
      const headers = { Authorization: "Bearer " + token };
      const [overview, jobs] = await Promise.all([
        request<Overview>("/admin/overview", {}, { headers }),
        request<{ items: Job[] }>("/admin/jobs", { limit: "100" }, { headers }),
      ]);
      setData({ overview, jobs: jobs.items });
    } catch (e) {
      setData(null);
      setError(e instanceof Error ? e.message : "Accès refusé.");
    } finally {
      setBusy(false);
    }
  };

  const lock = () => {
    setToken("");
    setData(null);
  };

  return (
    <div className="page administration">
      <PageHead title="Administration">
        <p>Réservé à l'exploitant. Lecture seule.</p>
      </PageHead>
      {!data ? (
        <form className="bloc jeton" onSubmit={consult}>
          <label htmlFor="jeton">Jeton d'administration</label>
          <div className="jeton-ligne">
            <input
              id="jeton"
              type="password"
              autoComplete="off"
              spellCheck={false}
              value={token}
              onChange={(e) => setToken(e.target.value)}
            />
            <button type="submit" className="bouton bouton--plein" disabled={busy || !token}>
              <LockKeyhole aria-hidden size={16} /> Consulter
            </button>
          </div>
          <p className="muted">Le jeton n'est ni enregistré ni affiché ; il est oublié en quittant la page.</p>
          {error ? (
            <p className="read-error" role="alert">
              {error}
            </p>
          ) : null}
        </form>
      ) : (
        <>
          <p>
            <button type="button" className="bouton" onClick={lock}>
              <LockKeyhole aria-hidden size={16} /> Verrouiller
            </button>
          </p>
          <dl className="faits">
            <Fait name="Relevés" value={num(data.overview.archive.observations, 0)} />
            <Fait name="Fichiers bruts" value={num(data.overview.archive.snapshots, 0)} />
            <Fait name="Dernière lecture" value={stamp(data.overview.archive.last_fetch, zone)} />
            <Fait
              name="Lectures en 24 h"
              value={`${data.overview.archive.jobs_24h}, dont ${data.overview.archive.failures_24h} en échec`}
            />
            <Fait
              name="Registre"
              value={
                data.overview.ledger.ready
                  ? `${num(data.overview.ledger.forecasts, 0)} prévisions, ${num(data.overview.ledger.evaluations, 0)} évaluations`
                  : "Fermé"
              }
            />
            <Fait name="Sources actives" value={data.overview.active_sources.join(", ") || "Aucune"} />
          </dl>
          <section className="bloc">
            <h2 className="h3">Dernières lectures</h2>
            <div className="chronologie-taches" role="img" aria-label={`${data.jobs.length} passages affichés`}>
              {[...data.jobs].reverse().map((j, i) => (
                <i
                  key={i}
                  data-s={j.status === "ok" || j.status === "stale" ? ((j.rows ?? 0) > 0 ? "nouveau" : "passage") : j.status === "running" ? "passage" : "echec"}
                  title={`${stamp(j.started_at, zone)}, ${JOB_STATE[j.status] ?? j.status}`}
                />
              ))}
            </div>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Début</th>
                    <th scope="col">Fin</th>
                    <th scope="col">Statut</th>
                    <th scope="col">Lignes</th>
                    <th scope="col">HTTP</th>
                    <th scope="col">Code d'erreur</th>
                  </tr>
                </thead>
                <tbody>
                  {data.jobs.map((j, i) => (
                    <tr key={i}>
                      <td>{stamp(j.started_at, zone)}</td>
                      <td>{clock(j.finished_at, zone)}</td>
                      <td>{JOB_STATE[j.status] ?? j.status}</td>
                      <td className="num">{j.rows ?? ABSENT}</td>
                      <td className="num">{j.http_status ?? ABSENT}</td>
                      <td>{j.error_code ?? ABSENT}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}

function Fait({ name, value }: { name: string; value: string }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>{value}</dd>
    </div>
  );
}
