import { request, type Engine, type EngineModel } from "../data";
import { Battement } from "../components/Battement";
import { PageHead, ReadError, Skeleton } from "../components/ui";
import { REFERENCE } from "../lib/clair";
import { ABSENT, clock, num, shortDate } from "../lib/format";
import { href } from "../lib/router";
import { useResource } from "../useResource";
import type { ViewProps } from "./common";

const CODE = "https://github.com/gotflo/fluxivance";

/** Ce que devient chaque modèle, en deux ou trois mots. */
function use(m: EngineModel): string {
  if (m.id === REFERENCE) return "Affiché sur le site";
  if (m.state === "awaiting_g1") return "En attente";
  if (m.state === "set_aside") return "Essayé, écarté";
  if (m.family === "baseline") return "Comparé";
  if (m.family === "classical") return m.state === "ready" ? "À l'essai" : "Arrêté";
  return m.state === "weights_present" ? "Installé, à l'étude" : "Étudié à part";
}

const COLLECT: Record<Engine["collector"]["status"], string> = {
  ok: "En marche",
  late: "En retard",
  failing: "En échec",
  no_data: "Arrêtée",
};

/** Pour les curieux : quatre blocs, et le code pour le reste. */
export function Moteur({ zone }: ViewProps) {
  const state = useResource("engine", (signal) => request<Engine>("/engine", {}, { signal }), { refreshMs: 60_000 });
  const e = state.data;
  return (
    <div className="page moteur">
      <PageHead title="Fonctionnement technique">
        <p>
          Pour les curieux. Tout le reste est dans{" "}
          <a href={CODE} target="_blank" rel="noreferrer">
            le code
          </a>
          .
        </p>
      </PageHead>
      <ReadError message={state.error} kept={!!e} />
      {state.loading ? <Skeleton height={360} /> : null}
      {e ? (
        <>
          <section aria-labelledby="collecte-titre">
            <h2 id="collecte-titre" className="h3">
              Collecte
            </h2>
            <Battement zone={zone} />
            <dl className="faits">
              <Fait name="État" value={COLLECT[e.collector.status]} />
              <Fait
                name="Dernière lecture"
                value={clock(e.collector.last_run_at, zone)}
                detail={`une toutes les ${e.collector.cadence_min} minutes`}
              />
              <Fait name="Relevés gardés" value={num(e.archive.observations, 0)} />
              <Fait name="Depuis" value={e.archive.first_observed_at ? shortDate(e.archive.first_observed_at, zone) : ABSENT} />
            </dl>
          </section>

          <section aria-labelledby="modeles-titre">
            <h2 id="modeles-titre" className="h3">
              Modèles
            </h2>
            <p>
              Tous sont comparés aux mêmes heures et aux mêmes hôpitaux. Un modèle à l'essai est mesuré sans être affiché.{" "}
              <a href={href("/verifier")}>Voir les résultats</a>
            </p>
            <ul className="modeles">
              {e.models.map((m) => (
                <li key={m.id}>
                  <strong>{m.name}</strong>
                  <span>{m.method}</span>
                  <span className="muted">{use(m)}</span>
                </li>
              ))}
            </ul>
          </section>

          <section aria-labelledby="chrono-titre">
            <h2 id="chrono-titre" className="h3">
              Pourquoi une prévision ne peut pas tricher
            </h2>
            <p>
              Elle n'utilise que des chiffres déjà connus, elle est enregistrée avant l'heure visée, et la base refuse qu'on la
              modifie.
            </p>
            <p>
              <code>known_at &lt;= cutoff_at &lt;= generated_at &lt; target_at</code>
            </p>
            <p className="note">
              {e.forecasting.forecasts !== null
                ? `${num(e.forecasting.forecasts, 0)} prévisions enregistrées, à ${e.forecasting.horizons_h.join(", ").replace(/, (\d+)$/, " et $1")} heures d'avance.`
                : null}{" "}
              <a href={href("/verifier/preuves/demo")}>Voir un exemple fictif de preuve</a>
            </p>
          </section>

          <section aria-labelledby="agent-titre">
            <h2 id="agent-titre" className="h3">
              Assistant
            </h2>
            <p>
              {e.agent.planner === "local_model"
                ? `Le modèle de langage ${e.agent.model} comprend la question, sur la machine du site.`
                : `Ici, des règles écrites d'avance comprennent la question. Le modèle de langage ${e.agent.model} s'installe à part.`}{" "}
              Les chiffres viennent toujours de la base, par {e.agent.tools.length} lectures permises et aucune écriture. Sans
              preuve, il ne répond pas.
            </p>
            <p className="note">
              Au plus {e.agent.max_tool_calls} lectures et {e.agent.deadline_s} secondes par question.
            </p>
          </section>
        </>
      ) : null}
      <p className="note">
        Réservé à l'exploitant : <a href={href("/administration")}>Administration</a>
      </p>
    </div>
  );
}

function Fait({ name, value, detail }: { name: string; value: string; detail?: string }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>
        {value}
        {detail ? <span className="case-detail"> {detail}</span> : null}
      </dd>
    </div>
  );
}
