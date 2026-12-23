import type { CSSProperties } from "react";
import {
  ChartSpline,
  CalendarDays,
  Cpu,
  Database,
  LayoutGrid,
  Lock,
  MessageSquareText,
  ShieldCheck,
  Stamp,
  type LucideIcon,
} from "lucide-react";
import type { Engine, EngineModel } from "../data";
import { Battement } from "../components/Battement";
import { Boucle } from "../components/Boucle";
import { PageHead, Skeleton } from "../components/ui";
import { LiveDot } from "../components/visuals";
import { useLive } from "../live";
import { ABSENT, clock, num, shortDate } from "../lib/format";
import { href } from "../lib/router";
import type { ViewProps } from "./common";

const MODEL_STATE: Record<EngineModel["state"], { text: string; tone: string }> = {
  ready: { text: "Prêt", tone: "actif" },
  awaiting_g1: { text: "Prêt, en attente de G1", tone: "attente" },
  weights_absent: { text: "Poids non installés", tone: "attente" },
  weights_present: { text: "Poids installés", tone: "actif" },
  awaiting_corpus: { text: "Pas encore essayé", tone: "attente" },
};

const FAMILY_TEXT: Record<EngineModel["family"], string> = {
  baseline: "Référence statistique",
  classical: "Apprentissage classique",
  deep: "Deep learning",
};

const TOOL_TEXT: Record<string, string> = {
  get_latest: "Dernier relevé",
  compare_sites: "Relevés côte à côte",
  get_usual: "Comparaison avec les jours d'avant",
  get_history: "Historique",
  get_forecasts: "Prévisions scellées",
  get_proof: "Fiche de preuve",
  get_metrics: "Scores prospectifs",
  get_model_comparison: "Comparaison des modèles",
  get_context: "Calendrier et contexte",
  get_source_status: "État des sources",
};

interface Module {
  name: string;
  role: string;
  icon: LucideIcon;
  lines: string[];
  state: "actif" | "attente" | "alerte";
  stateText: string;
  link: string;
}

function modules(engine: Engine, zone: string): Module[] {
  const c = engine.collector;
  const a = engine.archive;
  const f = engine.forecasting;
  const deep = engine.models.filter((m) => m.family === "deep");
  const installed = deep.filter((m) => m.state === "weights_present").length;
  const open = f.ledger === "open";
  return [
    {
      name: "Data",
      role: "Collecte et archive brute",
      icon: Database,
      lines: [
        `Passage toutes les ${c.cadence_min} min, dernier à ${c.last_run_at ? clock(c.last_run_at, zone) : ABSENT}`,
        `${num(c.runs_24h, 0)} passages en 24 h, dont ${num(c.failed_24h, 0)} en échec`,
        `${num(a.raw_snapshots, 0)} instantanés conservés tels que reçus, avec empreinte SHA-256`,
      ],
      state: c.status === "ok" ? "actif" : c.status === "no_data" ? "attente" : "alerte",
      stateText: c.status === "ok" ? "En marche" : c.status === "late" ? "En retard" : c.status === "failing" ? "Échec" : "Arrêté",
      link: "/verifier/sources",
    },
    {
      name: "Context",
      role: "Calendrier et variables externes",
      icon: CalendarDays,
      lines: [
        "Jours ouvrables, week-ends, fériés et changements d'heure, règles versionnées",
        "Météo étudiée puis écartée, faute de gain. Entraves routières non utilisées",
      ],
      state: "actif",
      stateText: "Calendrier actif",
      link: "/comprendre",
    },
    {
      name: "Neural",
      role: "Modèles de prévision",
      icon: ChartSpline,
      lines: [
        `${engine.models.filter((m) => m.family === "baseline").length} références statistiques, toujours évaluées en parallèle`,
        "LightGBM en ombre : mesuré aux mêmes échéances, non affiché",
        `${deep.filter((m) => m.revision).length} modèles de deep learning épinglés (révision, licence, empreinte), ${installed} installé${installed > 1 ? "s" : ""}`,
        `Horizons ${f.horizons_h.join(", ")} h, contextes ${f.contexts_h.join(", ")} h, quantiles 10 à 90`,
      ],
      state: open && f.enabled ? "actif" : "attente",
      stateText: open && f.enabled ? "En service" : "En attente de G1",
      link: "/anticiper",
    },
    {
      name: "Verify",
      role: "Registre scellé et évaluation",
      icon: Stamp,
      lines: [
        "Chaque prévision est scellée par empreinte avant son échéance, sans réécriture possible",
        open
          ? `${num(f.forecasts, 0)} prévisions, ${num(f.evaluations, 0)} évaluations au relevé publié`
          : `Ouverture après la décision G1 : ${a.min_hours_7d} h avec un lot sur ${a.g1_target_hours}`,
      ],
      state: open ? "actif" : "attente",
      stateText: open ? "Ouvert" : "Fermé jusqu'à G1",
      link: "/verifier",
    },
    {
      name: "Agent",
      role: "Questions en langage naturel",
      icon: MessageSquareText,
      lines: [
        engine.agent.planner === "local_model" ? `Compréhension par ${engine.agent.model}, en local` : "Compréhension par règles, sans modèle de langage",
        `${engine.agent.tools.length} outils en lecture seule, ${engine.agent.write_tools || "aucun"} outil d'écriture`,
        `Au plus ${engine.agent.max_tool_calls} appels et ${engine.agent.deadline_s} s par question, ${engine.agent.concurrency} questions à la fois`,
      ],
      state: "actif",
      stateText: engine.agent.planner === "local_model" ? "Modèle local" : "Par règles",
      link: "/interroger",
    },
    {
      name: "Insight",
      role: "Cette interface",
      icon: LayoutGrid,
      lines: [
        "Lecture seule de l'API, sans compte ni traceur",
        "Mise à jour automatique à chaque nouveau relevé",
      ],
      state: "actif",
      stateText: "En ligne",
      link: "/",
    },
  ];
}

export function Moteur({ zone }: ViewProps) {
  const { engine, error } = useLive();
  return (
    <div className="page moteur">
      <PageHead title="Fonctionnement technique">
        <p>
          Cette page s'adresse aux curieux de technique : état de la collecte, des modèles et du registre, lu en direct
          dans la base.
        </p>
      </PageHead>
      <Battement zone={zone} />

      {!engine ? (
        <Skeleton height={360} label={error ? "État du moteur indisponible." : "Lecture de l'état du moteur..."} />
      ) : (
        <>
          <section className="modules" aria-label="Modules de la plateforme">
            {modules(engine, zone).map((m, i) => {
              const Icon = m.icon;
              return (
                <a key={m.name} className="module" data-etat={m.state} href={href(m.link)} style={{ "--i": i } as CSSProperties}>
                  <span className="module-tete">
                    <span className="module-icone" aria-hidden>
                      <Icon size={18} strokeWidth={1.8} />
                    </span>
                    <span className="module-nom">
                      <small>Fluxivance</small> {m.name}
                    </span>
                    <span className="module-etat">
                      <LiveDot state={m.state === "actif" ? "ok" : m.state === "alerte" ? "late" : "off"} />
                      {m.stateText}
                    </span>
                  </span>
                  <span className="module-role">{m.role}</span>
                  <span className="module-lignes">
                    {m.lines.map((line) => (
                      <span key={line}>{line}</span>
                    ))}
                  </span>
                </a>
              );
            })}
          </section>

          <div className="moteur-grille">
            <section className="bloc">
              <Boucle engine={engine} zone={zone} title="La chaîne autonome" />
            </section>
            <section className="bloc chronologie-bloc" aria-labelledby="chrono-titre">
              <p className="eyebrow">Garantie anti-fuite</p>
              <h2 id="chrono-titre" className="section-titre">
                La chronologie d'une prévision
              </h2>
              <ol className="chrono-regle">
                <li>
                  <code>known_at</code>
                  <span>Le relevé est connu de l'archive</span>
                </li>
                <li>
                  <code>cutoff_at</code>
                  <span>Les données sont figées</span>
                </li>
                <li>
                  <code>generated_at</code>
                  <span>Le modèle émet et scelle</span>
                </li>
                <li data-strict>
                  <code>target_at</code>
                  <span>L'heure prédite arrive</span>
                </li>
              </ol>
              <p className="chrono-formule">
                <code>known_at &lt;= cutoff_at &lt;= generated_at &lt; target_at</code>
              </p>
              <p className="muted">
                Aucune donnée future n'entre dans une prévision, aucune prévision n'est réécrite. Toutes les heures sont
                en UTC, le calendrier suit America/Toronto.
              </p>
            </section>
          </div>

          <section className="bloc" aria-labelledby="modeles-titre">
            <div className="section-tete">
              <div>
                <p className="eyebrow">Fluxivance Neural</p>
                <h2 id="modeles-titre" className="section-titre">
                  Les modèles, côte à côte
                </h2>
              </div>
              <p className="section-note">
                Mêmes sites, mêmes cibles, mêmes origines. Le champion est choisi sur des scores mesurés ; un modèle qui n'a
                pas encore fait ses preuves reste en ombre : il est mesuré, ses prévisions ne sont pas affichées.
              </p>
            </div>
            <p className="modeles-titre">Deep learning</p>
            <ul className="modeles">
              {engine.models
                .filter((m) => m.family === "deep")
                .map((m, i) => (
                  <ModelCard key={m.id} model={m} index={i} />
                ))}
            </ul>
            <p className="modeles-titre">Apprentissage classique</p>
            <ul className="modeles">
              {engine.models
                .filter((m) => m.family === "classical")
                .map((m, i) => (
                  <ModelCard key={m.id} model={m} index={i} />
                ))}
            </ul>
            <p className="modeles-titre">Références statistiques, toujours évaluées en parallèle</p>
            <ul className="modeles modeles--references">
              {engine.models
                .filter((m) => m.family === "baseline")
                .map((m, i) => (
                  <ModelCard key={m.id} model={m} index={i} />
                ))}
            </ul>
          </section>

          <div className="moteur-grille">
            <section className="bloc agent-bloc" aria-labelledby="agent-titre">
              <p className="eyebrow">Fluxivance Agent</p>
              <h2 id="agent-titre" className="section-titre">
                {engine.agent.model}
              </h2>
              <p className="muted">
                Un graphe d'outils planifie la réponse, interroge le registre, puis compose une réponse qui cite ses pièces.
                Sans preuve, l'agent s'abstient. Il refuse tout triage, diagnostic ou conseil de lieu de soins.
              </p>
              <ul className="outils">
                {engine.agent.tools.map((tool) => (
                  <li key={tool}>
                    <Lock aria-hidden size={12} />
                    <span>{TOOL_TEXT[tool] ?? tool}</span>
                    <code>{tool}</code>
                  </li>
                ))}
              </ul>
              <dl className="chiffres">
                <div>
                  <dt>Appels d'outils</dt>
                  <dd className="num">{engine.agent.max_tool_calls} au plus</dd>
                </div>
                <div>
                  <dt>Délai maximal</dt>
                  <dd className="num">{engine.agent.deadline_s} s</dd>
                </div>
                <div>
                  <dt>Outils d'écriture</dt>
                  <dd className="num">{engine.agent.write_tools}</dd>
                </div>
                <div>
                  <dt>Planification</dt>
                  <dd>{engine.agent.planner === "local_model" ? "Modèle local" : "Déterministe"}</dd>
                </div>
              </dl>
              <a className="bouton bouton--plein" href={href("/interroger")}>
                Poser une question
              </a>
            </section>
            <section className="bloc" aria-labelledby="pouls-titre">
              <p className="eyebrow">Fluxivance Data</p>
              <h2 id="pouls-titre" className="section-titre">
                Pouls de la collecte
              </h2>
              <dl className="chiffres">
                <div>
                  <dt>Relevés archivés</dt>
                  <dd className="num">{num(engine.archive.observations, 0)}</dd>
                </div>
                <div>
                  <dt>Instantanés bruts</dt>
                  <dd className="num">{num(engine.archive.raw_snapshots, 0)}</dd>
                </div>
                <div>
                  <dt>Archive depuis</dt>
                  <dd>{engine.archive.first_observed_at ? shortDate(engine.archive.first_observed_at, zone) : ABSENT}</dd>
                </div>
                <div>
                  <dt>Établissements</dt>
                  <dd className="num">{engine.archive.sites}</dd>
                </div>
              </dl>
              {engine.hardware ? (
                <div className="materiel">
                  <Cpu aria-hidden size={16} />
                  <p>
                    Poste d'entraînement audité{" "}
                    {engine.hardware.audited_at ? `le ${shortDate(engine.hardware.audited_at, zone)}` : ""} :{" "}
                    {engine.hardware.gpu ?? "GPU non détecté"}
                    {engine.hardware.vram_mib ? `, ${num(engine.hardware.vram_mib / 1024, 0)} Go de mémoire vidéo` : ""}
                    {engine.hardware.cuda_test ? `, test CUDA ${engine.hardware.cuda_test === "PASS" ? "réussi" : "en échec"}` : ""}.
                  </p>
                </div>
              ) : null}
              <p className="muted garde">
                <ShieldCheck aria-hidden size={14} /> Données agrégées et publiques uniquement. Aucune donnée de patient,
                aucun dossier médical.
              </p>
            </section>
          </div>
        </>
      )}
      <p className="muted">
        Réservé à l'exploitant : <a href={href("/administration")}>Administration</a>
      </p>
    </div>
  );
}

function ModelCard({ model, index }: { model: EngineModel; index: number }) {
  const state = MODEL_STATE[model.state];
  return (
    <li className="modele" data-famille={model.family} data-etat={state.tone} style={{ "--i": index } as CSSProperties}>
      <p className="modele-famille">{FAMILY_TEXT[model.family]}</p>
      <h3>{model.name}</h3>
      <p className="modele-methode">{model.method}</p>
      <p className="modele-etat">
        <LiveDot state={state.tone === "actif" ? "ok" : "off"} /> {state.text}
      </p>
      <dl>
        <div>
          <dt>Rôle</dt>
          <dd>{model.role}</dd>
        </div>
        {model.repository ? (
          <div>
            <dt>Dépôt</dt>
            <dd className="num">
              {model.repository}
              {model.revision ? <span className="hash"> @{model.revision.slice(0, 7)}</span> : null}
            </dd>
          </div>
        ) : null}
        {model.weights_bytes ? (
          <div>
            <dt>Poids</dt>
            <dd className="num">{num(model.weights_bytes / 1e6, 0)} Mo</dd>
          </div>
        ) : null}
        {model.license ? (
          <div>
            <dt>Licence</dt>
            <dd>{model.license}</dd>
          </div>
        ) : null}
        {model.package ? (
          <div>
            <dt>Paquet</dt>
            <dd className="num">{model.package}</dd>
          </div>
        ) : null}
      </dl>
    </li>
  );
}
