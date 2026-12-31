// Phrases simples tirées des mesures. Chaque phrase reprend une valeur publiée ou un calcul sur l'archive.
import type { ForecastBrief, Metric, MetricRow, Point } from "../data";
import { DEFAULT_ZONE, localHour, num, pct } from "./format";
import { hourlyProfile, middleHalf, type ProfileHour } from "./stats";

/** En dessous de dix relevés à la même heure, « d'habitude » ne veut rien dire. */
const HABIT_MIN = 10;

export interface Habit {
  low: number;
  high: number;
  n: number;
  text: string;
}

/** Compare le dernier relevé aux relevés précédents de la même heure ; la moitié centrale compte comme habituelle. */
export function habit(points: Point[], latestAt: string | undefined, value: number | null | undefined, zone = DEFAULT_ZONE): Habit | null {
  if (!latestAt || typeof value !== "number") return null;
  const before = points.filter((p) => Date.parse(p.observed_at) < Date.parse(latestAt));
  const slot = hourlyProfile(before, zone)[localHour(Date.parse(latestAt), zone)];
  const half = middleHalf(slot);
  if (slot.n < HABIT_MIN || !half) return null;
  const [low, high] = half;
  const text = value > high ? "plus que d'habitude" : value < low ? "moins que d'habitude" : "comme d'habitude";
  return { low, high, n: slot.n, text };
}

/** « Plus que d'habitude », puis « (entre 14 et 22) » : deux morceaux, pour couper la ligne au bon endroit. */
export function habitText(usual: Habit, metric: Metric): [string, string] {
  const unit = metric === "occupancy_pct" ? "\u00a0%" : "";
  const range = usual.low === usual.high ? num(usual.low, 0) : `entre ${num(usual.low, 0)} et ${num(usual.high, 0)}`;
  return [`${usual.text[0].toUpperCase()}${usual.text.slice(1)}`, `(${range}${unit})`];
}

/** Sept jours au moins à la même heure avant de la nommer la plus chargée ou la plus calme. */
const WEEK_MIN = 7;

/**
 * L'heure la plus chargée et la plus calme, si assez d'heures sont connues. À valeur du milieu égale, les gros jours
 * départagent.
 */
export function extremes(profile: ProfileHour[]): { most: ProfileHour; least: ProfileHour } | null {
  const known = profile.filter((p) => p.n >= WEEK_MIN && p.median !== null);
  if (known.length < 12) return null;
  const compare = (a: ProfileHour, b: ProfileHour) =>
    Math.round(a.median as number) - Math.round(b.median as number) || (a.p75 ?? 0) - (b.p75 ?? 0);
  return {
    most: known.reduce((top, p) => (compare(p, top) > 0 ? p : top)),
    least: known.reduce((low, p) => (compare(p, low) < 0 ? p : low)),
  };
}

/** « vers 14 h », « vers minuit ». */
export const aroundHour = (hour: number) => (hour === 0 ? "vers minuit" : hour === 12 ? "vers midi" : `vers ${hour}\u00a0h`);

/** Combien de jours derrière un profil : « D'après 11 à 17 jours, selon l'heure. » */
export function daysText(profile: ProfileHour[]): string {
  const counts = profile.map((p) => p.n).filter((n) => n > 0);
  const low = Math.min(...counts);
  const high = Math.max(...counts);
  if (!counts.length) return "Pas encore de jour complet.";
  return low === high ? `D'après ${high} jour${high > 1 ? "s" : ""}.` : `D'après ${low} à ${high} jours, selon l'heure.`;
}

const MODELS: Record<string, string> = {
  persistence: "Dernier chiffre répété",
  "daily-naive": "Même heure, la veille",
  "weekly-naive": "Même heure, une semaine avant",
  lightgbm: "LightGBM (à l'essai)",
};

/** Le même nom au milieu d'une phrase : la majuscule tombe, sauf pour un nom propre. */
export const modelInText = (version: string) => {
  const name = modelName(version);
  return /^(Dernier|Même)/.test(name) ? name[0].toLowerCase() + name.slice(1) : name;
};

export const modelName = (version: string) => MODELS[version.replace(/-v\d+$/, "").replace(/^lightgbm.*/, "lightgbm")] ?? version;

export interface TypicalError {
  error: number;
  n: number;
}

/** Erreur moyenne d'un modèle à un horizon, pondérée par le nombre de prévisions comparées. */
export function typicalError(rows: MetricRow[], model: string, horizon: number, site?: string): TypicalError | null {
  const kept = rows.filter(
    (r) => r.model_version === model && r.horizon_h === horizon && r.mae !== null && r.n > 0 && (!site || r.site_id === site),
  );
  const n = kept.reduce((sum, r) => sum + r.n, 0);
  if (!n) return null;
  return { error: kept.reduce((sum, r) => sum + (r.mae as number) * r.n, 0) / n, n };
}

/** Le même écart en trois mots : « à 4 près ». */
export function margin(error: number, metric: Metric): string {
  const rounded = Math.max(1, Math.round(error));
  const unit = metric === "occupancy_pct" ? ` point${rounded > 1 ? "s" : ""}` : "";
  return `à ${num(rounded, 0)}${unit} près`;
}

/** « 4 personnes environ » : un écart moyen, arrondi à l'entier, jamais annoncé comme nul. */
export function errorText(error: number, metric: Metric = "patients_waiting"): string {
  const rounded = Math.max(1, Math.round(error));
  const unit = metric === "occupancy_pct" ? "point" : "personne";
  return `${num(rounded, 0)}\u00a0${unit}${rounded > 1 ? "s" : ""} ${error < 1 ? "au plus" : "environ"}`;
}

/** La mesure seule : « 15 », « 63 % », « n. d. ». */
export function figure(value: number | null | undefined, metric: Metric): string {
  return metric === "occupancy_pct" ? pct(value, 0) : num(value, 0);
}

/** Une valeur du milieu : « 30 environ », mais « 0 » tout court. */
export const about = (value: number | null, metric: Metric) =>
  Math.round(value ?? 0) === 0 ? figure(value, metric) : `${figure(value, metric)} environ`;

/** Une mesure écrite avec son unité : « 15 personnes », « 63 % ». */
export function amount(value: number | null | undefined, metric: Metric): string {
  if (typeof value !== "number") return "aucun chiffre";
  if (metric === "occupancy_pct") return `${num(value, 0)}\u00a0%`;
  return `${num(value, 0)}\u00a0personne${Math.round(value) > 1 ? "s" : ""}`;
}

/** « C'est 8 de trop. » */
export function gapSentence(gap: number, metric: Metric): string {
  const size = Math.round(Math.abs(gap));
  if (size === 0) return "La prévision était juste.";
  const unit = metric === "occupancy_pct" ? `point${size > 1 ? "s" : ""}` : `personne${size > 1 ? "s" : ""}`;
  return `La prévision était trop ${gap > 0 ? "haute" : "basse"} de ${num(size, 0)}\u00a0${unit}.`;
}

export const REFERENCE = "persistence-v1";

/** Les prévisions encore à venir d'une méthode, prises dans son dernier calcul, de la plus proche à la plus lointaine. */
export function currentRun(items: ForecastBrief[], model: string, now: number): ForecastBrief[] {
  const waiting = items.filter((f) => f.model_version === model && f.evaluation_status === "awaiting_target");
  const last = waiting.reduce((m, f) => (f.generated_at > m ? f.generated_at : m), "");
  return waiting
    .filter((f) => f.generated_at === last && Date.parse(f.target_at) > now)
    .sort((a, b) => a.horizon_h - b.horizon_h);
}

/** La prévision montrée en premier : celle de la référence à trois heures, sinon la plus proche à venir. */
export function nextForecast(items: ForecastBrief[], now: number): ForecastBrief | null {
  const open = items
    .filter((f) => f.model_version === REFERENCE && f.point !== null && Date.parse(f.target_at) > now)
    .sort((a, b) => Date.parse(a.target_at) - Date.parse(b.target_at));
  return open.find((f) => f.horizon_h === 3) ?? open[0] ?? null;
}
