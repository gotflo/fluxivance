// Recalcul côté client de la fiche de preuve, à partir des seules valeurs affichées.
import type { Proof, ProofEvaluation } from "../data";

/** Convention du registre : erreur = prévu (médiane) − observé. */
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
  if (result.covered !== null && result.covered !== verified.covered) differences.push("appartenance à l’intervalle");
  return { identical: differences.length === 0, differences, result };
}

export function latestVerified(evaluations: ProofEvaluation[]): ProofEvaluation | null {
  const last = evaluations[evaluations.length - 1];
  return last && last.status === "verified" ? last : null;
}

export interface TimelineCheck {
  key: string;
  ok: boolean | null;
  label: string;
}

/** Contrôles d'ordre recalculés dans le navigateur : known_at ≤ cutoff_at ≤ generated_at < target_at. */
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
      label: "Toutes les entrées étaient connues au cutoff (known_at ≤ cutoff_at)",
    },
    { key: "cutoff", ok: t(f.origin_at) <= cutoff && cutoff <= generated, label: "Cutoff avant l’émission (cutoff_at ≤ generated_at)" },
    { key: "target", ok: generated < target, label: "Émise avant l’échéance (generated_at < target_at)" },
    {
      key: "published",
      ok: verified?.known_at ? t(verified.known_at) > generated : null,
      label: "Relevé de vérification publié après l’émission",
    },
  ];
}
