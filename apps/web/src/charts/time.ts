// Grammaire temporelle commune, sans DOM : testable sous Node.
import { DEFAULT_ZONE, localDateKey, localHour } from "../lib/format";

export const HOUR = 3_600_000;
export const MINUTE = 60_000;
/** Un relevé est périmé au-delà de 120 min (seuil du cahier). */
export const STALE_MIN = 120;
/** Un trou commence après 90 min sans relevé : la cadence est horaire, la publication a de la gigue. */
export const GAP_MS = 90 * MINUTE;
/** Profondeur de la zone scellée à droite du pli (horizon maximal +6 h, plus une marge). */
export const SEALED_MS = 7 * HOUR;

/**
 * Intervalles sans publication, à hachurer. On passe les instants de **toutes** les publications,
 * y compris celles sans valeur : un relevé publié vide n'est pas un trou de collecte.
 */
export function gapAreas(times: number[], maxStep = GAP_MS): [number, number][] {
  const sorted = [...times].filter(Number.isFinite).sort((a, b) => a - b);
  const areas: [number, number][] = [];
  for (let i = 1; i < sorted.length; i++) {
    if (sorted[i] - sorted[i - 1] > maxStep) areas.push([sorted[i - 1], sorted[i]]);
  }
  return areas;
}

export function isStale(ageMinutes: number | null | undefined): boolean {
  return typeof ageMinutes === "number" && ageMinutes > STALE_MIN;
}

/**
 * Graduations placées à l'heure locale du territoire, quel que soit le fuseau du navigateur.
 * `stepHours` = 24 place une graduation à chaque minuit local.
 */
export function localTicks(min: number, max: number, stepHours: number, zone = DEFAULT_ZONE): number[] {
  const ticks: number[] = [];
  const start = Math.ceil(min / HOUR) * HOUR;
  for (let t = start; t <= max; t += HOUR) {
    if (stepHours >= 24) {
      // Première heure d'un jour civil local : minuit, ou 01 h si minuit n'existe pas ce jour-là.
      if (localDateKey(t, zone) !== localDateKey(t - HOUR, zone)) ticks.push(t);
    } else if (localHour(t, zone) % stepHours === 0) {
      ticks.push(t);
    }
  }
  return ticks;
}

/** Pas de graduation adapté à la fenêtre affichée. */
export function tickStep(spanMs: number): number {
  if (spanMs <= 36 * HOUR) return 6;
  if (spanMs <= 3 * 24 * HOUR) return 12;
  return 24;
}

/**
 * Échelle verticale. Les comptes partent de 0 ; l'occupation n'est jamais plafonnée à 100 %.
 */
export function axisMax(values: (number | null | undefined)[], occupancy: boolean): number {
  const finite = values.filter((v): v is number => typeof v === "number" && Number.isFinite(v));
  const top = finite.length ? Math.max(...finite) : 0;
  if (occupancy) return Math.max(110, Math.ceil(top / 10) * 10);
  if (top <= 0) return 5;
  const step = top <= 10 ? 2 : top <= 50 ? 5 : top <= 200 ? 10 : 50;
  return Math.ceil((top * 1.08) / step) * step;
}

/** Graduations rondes : au plus `count` intervalles, et le haut de l'échelle tombe sur l'une d'elles. */
export function axisSteps(top: number, count: number): { max: number; interval: number } {
  const interval = [1, 2, 5, 10, 20, 25, 50, 100, 200, 500].find((step) => step * count >= top) ?? Math.ceil(top / count);
  return { max: Math.ceil(top / interval) * interval, interval };
}
