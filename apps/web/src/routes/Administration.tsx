import { useState, type FormEvent } from "react";
import { LockKeyhole } from "lucide-react";
import { request } from "../data";
import { clock, num, stamp } from "../lib/format";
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
      <PageHead verb="Administration" title="Consultation opérateur">
        <p>Accès restreint, en lecture seule : journal du collecteur et état du registre. Aucune action d’écriture.</p>
      </PageHead>
      {!data ? (
        <form className="bloc jeton" onSubmit={consult}>
          <label htmlFor="jeton">Jeton d’administration</label>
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
          <p className="muted">Le jeton n’est ni enregistré ni affiché ; il est oublié en quittant la page.</p>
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
          <section className="tuiles">
            <article className="tuile">
              <h2 className="eyebrow">Archive</h2>
              <p className="valeur">
                <span className="num">{num(data.overview.archive.observations, 0)}</span>
                <span className="unite"> relevés</span>
              </p>
              <p className="muted">
                {num(data.overview.archive.snapshots, 0)} instantanés bruts · dernière lecture{" "}
                {stamp(data.overview.archive.last_fetch, zone)}
              </p>
            </article>
            <article className="tuile">
              <h2 className="eyebrow">Collecteur (24 h)</h2>
              <p className="valeur">
                <span className="num">{data.overview.archive.jobs_24h}</span>
                <span className="unite"> passages</span>
              </p>
              <p className="muted">{data.overview.archive.failures_24h} échec(s)</p>
            </article>
            <article className="tuile">
              <h2 className="eyebrow">Registre prospectif</h2>
              <p className="valeur">{data.overview.ledger.ready ? "Ouvert" : "Fermé (avant G1)"}</p>
              {data.overview.ledger.ready ? (
                <p className="muted">
                  {data.overview.ledger.forecasts} prévisions · {data.overview.ledger.evaluations} évaluations
                </p>
              ) : null}
            </article>
            <article className="tuile">
              <h2 className="eyebrow">Sources actives</h2>
              <p>{data.overview.active_sources.join(", ") || "Aucune"}</p>
            </article>
          </section>
          <section className="bloc">
            <h2 className="h3">Chronologie des passages (du plus ancien au plus récent)</h2>
            <div className="chronologie-taches" role="img" aria-label={`${data.jobs.length} passages affichés`}>
              {[...data.jobs].reverse().map((j, i) => (
                <i
                  key={i}
                  data-s={j.status === "ok" || j.status === "stale" ? ((j.rows ?? 0) > 0 ? "nouveau" : "passage") : j.status === "running" ? "passage" : "echec"}
                  title={`${stamp(j.started_at, zone)} · ${JOB_STATE[j.status] ?? j.status}`}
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
                    <th scope="col">Code d’erreur</th>
                  </tr>
                </thead>
                <tbody>
                  {data.jobs.map((j, i) => (
                    <tr key={i}>
                      <td>{stamp(j.started_at, zone)}</td>
                      <td>{clock(j.finished_at, zone)}</td>
                      <td>{JOB_STATE[j.status] ?? j.status}</td>
                      <td className="num">{j.rows ?? "—"}</td>
                      <td className="num">{j.http_status ?? "—"}</td>
                      <td>{j.error_code ?? "—"}</td>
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
