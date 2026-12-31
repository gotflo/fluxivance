// Recalcul côté client de la fiche de preuve, à partir des seules valeurs affichées.
import type { EvaluationStatus, Proof, ProofEvaluation } from "../data";

/** Convention du registre : erreur = prévu (médiane) - observé. */
export interface Recomputed {
  error: number;
  absError: number;
  covered: boolean | null;
  baselineError: number | null;
}

export function recompute(
  point: number,
  actual: number,
  q10: number | null,
  q90: number | null,
  baseline: number | null,
): Recomputed {
  const error = point - actual;
  return {
    error,
    absError: Math.abs(error),
    covered: q10 !== null && q90 !== null ? q10 <= actual && actual <= q90 : null,
    baselineError: baseline !== null ? baseline - actual : null,
  };
}

export interface Comparison {
  identical: boolean;
  differences: string[];
  result: Recomputed | null;
}

const close = (a: number, b: number) => Math.abs(a - b) <= 1e-9;

/** Compare le recalcul aux valeurs inscrites au registre (dernière évaluation vérifiée). */
export function compareWithLedger(proof: Proof): Comparison {
  const f = proof.forecast;
  const verified = latestVerified(proof.evaluations);
  if (!verified || verified.actual === null || f.point === null) {
    return { identical: false, differences: ["Aucune évaluation vérifiée : rien à recalculer."], result: null };
  }
  const result = recompute(f.point, verified.actual, f.q10, f.q90, f.baseline);
  const differences: string[] = [];
  if (verified.error === null || !close(result.error, verified.error)) differences.push("erreur signée");
  if (verified.abs_error === null || !close(result.absError, verified.abs_error)) differences.push("erreur absolue");
  if (result.covered !== null && result.covered !== verified.covered) differences.push("appartenance à l'intervalle");
  return { identical: differences.length === 0, differences, result };
}

export function latestVerified(evaluations: ProofEvaluation[]): ProofEvaluation | null {
  const last = evaluations[evaluations.length - 1];
  return last && last.status === "verified" ? last : null;
}

export interface Outcome {
  stamp: string;
  /** Le même état en deux mots, pour une case de tableau. */
  short: string;
  tone: "scellee" | "manquante";
  /** Texte des étapes « Relevé publié » et « Évaluée ». */
  step: string;
  observed: string;
  error: string;
}

/**
 * Ce que la fiche annonce quand aucun relevé ne vérifie la prévision. Un dossier clos (invalide, manquant, en
 * conflit) ou une abstention ne promet pas de relevé à venir.
 */
export function unverified(status: EvaluationStatus, due: boolean, hour: string): Outcome {
  const closed = { tone: "manquante" as const, error: "Aucun calcul : la prévision n'entre pas dans les erreurs moyennes." };
  switch (status) {
    case "abstained":
      return {
        ...closed,
        stamp: "Pas de prévision",
        short: "sans objet",
        step: "sans objet",
        observed: "Il n'y a donc rien à comparer.",
      };
    case "invalid":
      return {
        ...closed,
        stamp: "Sans chiffre",
        short: "sans chiffre",
        step: "sans valeur",
        observed: `Le relevé de ${hour} a été publié sans chiffre : aucune comparaison possible.`,
      };
    case "missing":
      return {
        ...closed,
        stamp: "Jamais publié",
        short: "jamais publié",
        step: "jamais publié",
        observed: `Aucun chiffre n'a été publié pour ${hour} : aucune comparaison possible.`,
      };
    case "conflict":
      return {
        ...closed,
        stamp: "À examiner",
        short: "à examiner",
        step: "ambigu",
        observed: `Aucun relevé ne se rattache sans ambiguïté à l'échéance de ${hour}.`,
      };
    default:
      return {
        stamp: due ? "Chiffre réel attendu" : "Enregistrée",
        short: due ? "attendu" : "à venir",
        tone: "scellee",
        step: "après publication",
        observed: `La comparaison se fera dès que le chiffre de ${hour} sera publié.`,
        error: "Le calcul apparaîtra dès que le chiffre réel sera publié.",
      };
  }
}

export interface TimelineCheck {
  key: string;
  ok: boolean | null;
  label: string;
}

/** Contrôles d'ordre recalculés dans le navigateur : known_at <= cutoff_at <= generated_at < target_at. */
export function timelineChecks(proof: Proof): TimelineCheck[] {
  const f = proof.forecast;
  const t = (v: string | null | undefined) => (v ? Date.parse(v) : NaN);
  const cutoff = t(f.cutoff_at);
  const generated = t(f.generated_at);
  const target = t(f.target_at);
  const known = proof.inputs.map((i) => t(i.known_at));
  const verified = latestVerified(proof.evaluations);
  return [
    {
      key: "inputs",
      ok: known.length > 0 && known.every((k) => k <= cutoff),
      label: "Tous les chiffres utilisés étaient connus au moment du calcul (known_at <= cutoff_at)",
    },
    { key: "cutoff", ok: t(f.origin_at) <= cutoff && cutoff <= generated, label: "Données figées avant la prévision (cutoff_at <= generated_at)" },
    { key: "target", ok: generated < target, label: "Prévision faite avant l'heure visée (generated_at < target_at)" },
    {
      key: "published",
      ok: verified?.known_at ? t(verified.known_at) > generated : null,
      label: "Relevé de vérification publié après l'émission",
    },
  ];
}
