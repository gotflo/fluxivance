// Calculs descriptifs côté client, déterministes et testables. Aucune valeur n'est estimée ni comblée.
import { latestRevisions, type CollectionSlot, type Point } from "../data";
import { DEFAULT_ZONE, localDateKey, localHour } from "./format";

const HOUR = 3_600_000;

function quantile(sorted: number[], q: number): number {
  const pos = (sorted.length - 1) * q;
  const lo = Math.floor(pos);
  const hi = Math.ceil(pos);
  return sorted[lo] + (sorted[hi] - sorted[lo]) * (pos - lo);
}

export interface ProfileHour {
  hour: number;
  n: number;
  median: number | null;
  p25: number | null;
  p75: number | null;
}

/**
 * Moitié centrale des jours, en nombres entiers. Les relevés sont entiers : ramener les bornes vers l'intérieur ne
 * change aucun verdict, et la fourchette affichée ne contredit jamais la phrase qui l'accompagne.
 */
export function middleHalf(slot: ProfileHour): [number, number] | null {
  return slot.p25 === null || slot.p75 === null ? null : [Math.ceil(slot.p25), Math.floor(slot.p75)];
}

export type DayKind = "all" | "weekday" | "weekend";

function weekdayOf(t: number, zone: string): number {
  // 0 = dimanche ... 6 = samedi, au calendrier local.
  const [y, m, d] = localDateKey(t, zone).split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d)).getUTCDay();
}

/** Relevés des jours d'avant : le jour du dernier relevé ne compte pas dans sa propre habitude. */
export function earlierDays(points: Point[], zone = DEFAULT_ZONE): Point[] {
  if (!points.length) return points;
  const today = localDateKey(Math.max(...points.map((p) => Date.parse(p.observed_at))), zone);
  return points.filter((p) => localDateKey(Date.parse(p.observed_at), zone) !== today);
}

/** Profil horaire : médiane et P25 à P75 par heure locale, effectif n (relevés avec valeur). */
export function hourlyProfile(points: Point[], zone = DEFAULT_ZONE, kind: DayKind = "all"): ProfileHour[] {
  const buckets: number[][] = Array.from({ length: 24 }, () => []);
  for (const p of latestRevisions(points)) {
    if (p.value === null) continue;
    const t = Date.parse(p.observed_at);
    const weekday = weekdayOf(t, zone);
    const weekend = weekday === 0 || weekday === 6;
    if ((kind === "weekday" && weekend) || (kind === "weekend" && !weekend)) continue;
    buckets[localHour(t, zone)].push(p.value);
  }
  return buckets.map((values, hour) => {
    const sorted = [...values].sort((a, b) => a - b);
    return {
      hour,
      n: sorted.length,
      median: sorted.length ? quantile(sorted, 0.5) : null,
      p25: sorted.length ? quantile(sorted, 0.25) : null,
      p75: sorted.length ? quantile(sorted, 0.75) : null,
    };
  });
}

export type CellState = "releve" | "revise" | "vide" | "absent" | "avenir" | "inexistante";

export interface CoverageCell {
  hour: number;
  state: CellState;
  /** Nombre d'heures UTC qui portent cette heure locale (2 le jour du retour à l'heure normale). */
  span: number;
  start: number | null;
}

export interface CoverageRow {
  date: string;
  cells: CoverageCell[];
  covered: number;
  expected: number;
}

/**
 * Matrice heure par jour : clés en UTC, libellés locaux. Une heure locale couverte compte si au moins un
 * relevé y a été publié ; « inexistante » marque l'heure sautée au passage à l'heure avancée.
 */
export function coverageMatrix(points: Point[], end: number, days: number, zone = DEFAULT_ZONE): CoverageRow[] {
  const rows = latestRevisions(points);
  const published = new Map<number, Point[]>();
  for (const p of rows) {
    const hourStart = Math.floor(Date.parse(p.observed_at) / HOUR) * HOUR;
    published.set(hourStart, [...(published.get(hourStart) ?? []), p]);
  }
  const lastDay = localDateKey(end, zone);
  const firstStart = Math.floor((end - (days + 1) * 24 * HOUR) / HOUR) * HOUR;
  const grid = new Map<string, Map<number, number[]>>();
  for (let t = firstStart; t < end + 24 * HOUR; t += HOUR) {
    const day = localDateKey(t, zone);
    if (day > lastDay) break;
    const hours = grid.get(day) ?? new Map<number, number[]>();
    const h = localHour(t, zone);
    hours.set(h, [...(hours.get(h) ?? []), t]);
    grid.set(day, hours);
  }
  const dates = [...grid.keys()].sort().slice(-days);
  return dates.map((date) => {
    const hours = grid.get(date)!;
    let covered = 0;
    let expected = 0;
    const cells: CoverageCell[] = Array.from({ length: 24 }, (_, hour) => {
      const starts = hours.get(hour);
      if (!starts) return { hour, state: "inexistante", span: 0, start: null } as CoverageCell;
      if (starts[0] >= end) return { hour, state: "avenir", span: starts.length, start: starts[0] } as CoverageCell;
      expected += 1;
      const found = starts.flatMap((s) => published.get(s) ?? []);
      let state: CellState = "absent";
      if (found.length) {
        covered += 1;
        state = found.some((p) => p.revision > 1)
          ? "revise"
          : found.every((p) => p.value === null)
            ? "vide"
            : "releve";
      }
      return { hour, state, span: starts.length, start: starts[0] };
    });
    return { date, cells, covered, expected };
  });
}

export type SlotState = "nouveau" | "passage" | "echec" | "absent";

export interface Slot {
  start: number;
  state: SlotState;
  runs: number;
  fresh: number;
  failed: number;
}

/** Battement : 96 créneaux de 15 min jusqu'au créneau courant, à partir du résumé public des passages. */
export function battementSlots(items: CollectionSlot[], asOf: string | number, count = 96, slotMinutes = 15): Slot[] {
  const size = slotMinutes * 60_000;
  const now = typeof asOf === "number" ? asOf : Date.parse(asOf);
  const current = Math.floor(now / size) * size;
  const index = new Map(items.map((i) => [Date.parse(i.slot), i]));
  return Array.from({ length: count }, (_, k) => {
    const start = current - (count - 1 - k) * size;
    const item = index.get(start);
    const runs = item?.runs ?? 0;
    const fresh = item?.new ?? 0;
    const failed = item?.failed ?? 0;
    const state: SlotState = fresh > 0 ? "nouveau" : runs === 0 ? "absent" : failed >= runs ? "echec" : "passage";
    return { start, state, runs, fresh, failed };
  });
}

export function battementSummary(slots: Slot[]) {
  return {
    runs: slots.reduce((s, x) => s + x.runs, 0),
    fresh: slots.filter((x) => x.state === "nouveau").length,
    failed: slots.filter((x) => x.state === "echec").length,
    absent: slots.filter((x) => x.state === "absent").length,
  };
}
