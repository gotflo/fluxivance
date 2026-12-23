import { ChartSpline, Database, MessageSquareText, Radio, Stamp, type LucideIcon } from "lucide-react";
import type { Engine } from "../data";
import { clock, num } from "../lib/format";
import { href } from "../lib/router";

interface Stage {
  key: string;
  verb: string;
  title: string;
  detail: string;
  state: "actif" | "attente" | "alerte";
  stateText: string;
  icon: LucideIcon;
  link: string;
}

export function stages(engine: Engine, zone: string): Stage[] {
  const c = engine.collector;
  const a = engine.archive;
  const f = engine.forecasting;
  const baselines = engine.models.filter((m) => m.family === "baseline").length;
  const deep = engine.models.filter((m) => m.family === "deep" && m.state !== "awaiting_corpus").length;
  const shadow = engine.models.filter((m) => m.family === "classical").length;
  const open = f.ledger === "open";
  return [
    {
      key: "collecte",
      verb: "Observer",
      title: "Collecte",
      detail: c.last_run_at
        ? `Toutes les ${c.cadence_min} min, dernier passage à ${clock(c.last_run_at, zone)}`
        : "Aucun passage enregistré",
      state: c.status === "ok" ? "actif" : c.status === "no_data" ? "attente" : "alerte",
      stateText: c.status === "ok" ? "En marche" : c.status === "late" ? "En retard" : c.status === "failing" ? "Échec" : "Arrêtée",
      icon: Radio,
      link: "/moteur",
    },
    {
      key: "archive",
      verb: "Comprendre",
      title: "Archive qualifiée",
      detail: `${num(a.raw_snapshots, 0)} instantanés bruts, ${num(a.observations, 0)} relevés, empreintes SHA-256`,
      state: a.observations ? "actif" : "attente",
      stateText: a.observations ? "Intègre" : "Vide",
      icon: Database,
      link: "/comprendre",
    },
    {
      key: "modeles",
      verb: "Anticiper",
      title: "Modèles",
      detail: `${baselines} références, ${shadow} modèle en ombre (LightGBM), ${deep} modèles de fondation (Chronos-2, TimesFM)`,
      state: open && f.enabled ? "actif" : "attente",
      stateText: open && f.enabled ? "En service" : "En attente de G1",
      icon: ChartSpline,
      link: "/anticiper",
    },
    {
      key: "registre",
      verb: "Vérifier",
      title: "Registre scellé",
      detail: open
        ? `${num(f.forecasts, 0)} prévisions scellées, ${num(f.evaluations, 0)} évaluations`
        : `Fenêtre G1 : ${a.min_hours_7d} h avec un lot sur ${a.g1_target_hours}`,
      state: open ? "actif" : "attente",
      stateText: open ? "Ouvert" : "Fermé jusqu'à G1",
      icon: Stamp,
      link: "/verifier",
    },
    {
      key: "agent",
      verb: "Interroger",
      title: "Agent",
      detail: `${engine.agent.planner === "local_model" ? engine.agent.model + ", " : ""}${engine.agent.tools.length} outils en lecture seule`,
      state: "actif",
      stateText: engine.agent.planner === "local_model" ? "Modèle local" : "Par règles",
      icon: MessageSquareText,
      link: "/interroger",
    },
  ];
}

/** La chaîne autonome de la plateforme, lue en direct. Statique : aucune animation en boucle. */
export function Boucle({ engine, zone, title = "La chaîne, en ce moment" }: { engine: Engine | null; zone: string; title?: string }) {
  return (
    <section className="boucle" aria-label={title}>
      <p className="boucle-titre">{title}</p>
      {engine ? (
        <ol>
          {stages(engine, zone).map((s) => {
            const Icon = s.icon;
            return (
              <li key={s.key} data-etat={s.state}>
                <span className="boucle-noeud" aria-hidden>
                  <Icon size={15} strokeWidth={2} />
                </span>
                <a className="boucle-corps" href={href(s.link)}>
                  <span className="boucle-verbe">{s.verb}</span>
                  <span className="boucle-ligne">
                    <strong>{s.title}</strong>
                    <span className="boucle-etat">{s.stateText}</span>
                  </span>
                  <span className="boucle-detail">{s.detail}</span>
                </a>
              </li>
            );
          })}
        </ol>
      ) : (
        <div className="skeleton" style={{ height: 260 }} role="status">
          <span>Lecture de l'état du moteur...</span>
        </div>
      )}
    </section>
  );
}
