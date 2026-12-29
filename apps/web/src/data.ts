import { GAP_MS } from "./charts/time";
import { num } from "./lib/format";

export const API = "/api/v1";
export const metrics = {
  patients_waiting: { label: "En attente d'un médecin", menu: "En attente", phrase: "attendent un médecin", unit: "personnes" },
  patients_present: { label: "Présents à l'urgence", menu: "Présents", phrase: "sont à l'urgence", unit: "personnes" },
  occupancy_pct: { label: "Civières occupées", menu: "Civières", phrase: "des civières occupées", unit: "%" },
} as const;
export type Metric = keyof typeof metrics;
export const METRICS = Object.keys(metrics) as Metric[];
export type Period = 1 | 7 | 30;

export interface Site {
  id: string;
  name: string;
  lat: number;
  lon: number;
}
export interface Territory {
  id: string;
  name: string;
  timezone: string;
}
export interface Latest {
  site_id: string;
  observed_at: string;
  known_at: string;
  age_min: number | null;
  stale: boolean;
  values: Record<string, number | null>;
  units?: Record<string, string>;
  attribution: string;
  source_id: string;
  quality_flags: string[];
  raw_sha256: string;
  revision: number;
}
export interface Point {
  observed_at: string;
  known_at: string;
  value: number | null;
  revision: number;
  raw_sha256: string;
  quality_flags?: string[];
  attribution?: string;
}
export interface Source {
  id: string;
  enabled: boolean;
  qualification_status: string;
  attribution?: string;
  url?: string;
  license_url?: string;
  checked_at?: string;
  scope?: string;
}
export interface Items<T> {
  items: T[];
  next_cursor?: string | null;
  status?: string;
  reason?: string;
}
export interface Health {
  status: "ok" | "stale" | "no_data" | string;
  latest_collection_at?: string | null;
  latest_observed_at?: string | null;
  latest_job_status?: string | null;
  as_of?: string;
}
export interface CollectionSlot {
  slot: string;
  runs: number;
  new: number;
  unchanged: number;
  failed: number;
}
export interface Collections {
  hours: number;
  slot_minutes: number;
  as_of: string;
  items: CollectionSlot[];
}
export interface Coverage {
  site_id: string;
  first_observed_at: string | null;
  last_observed_at: string | null;
  observations: number;
  revisions: number;
  hours_7d: number;
}
export type EvaluationStatus =
  | "awaiting_target"
  | "pending"
  | "verified"
  | "missing"
  | "invalid"
  | "conflict"
  | "abstained";
/** Ce que les listes affichent. Le reste d'une prévision se lit dans sa fiche de preuve. */
export interface ForecastBrief {
  id: string;
  horizon_h: number;
  model_version: string;
  generated_at: string;
  target_at: string;
  point: number | null;
  q10: number | null;
  q90: number | null;
  baseline: number | null;
  status: string;
  abstention_reason: string | null;
  evaluation_status: EvaluationStatus;
  role?: "reference" | "shadow";
  actual: number | null;
  error: number | null;
  abs_error: number | null;
  covered: boolean | null;
}
export interface ForecastItem extends ForecastBrief {
  run_id: string;
  site_id: string;
  metric: Metric;
  origin_at: string;
  cutoff_at: string;
  lead_min: number;
  risk: number | null;
  sha256: string;
  matched_at: string | null;
  evaluation_revision: number | null;
}

const ABSTENTIONS: Record<string, string> = {
  stale_input: "relevé trop ancien",
  missing_or_invalid_origin: "dernier relevé sans valeur",
  missing_seasonal_reference: "pas de valeur à l'heure de référence",
  incomplete_valid_week: "semaine de relevés incomplète",
  model_not_trained: "modèle non entraîné pour cette série",
};

/** Motif d'abstention lisible ; un code inconnu est montré tel quel plutôt que masqué. */
export const abstentionText = (code: string | null) => (code ? (ABSTENTIONS[code] ?? code) : undefined);
export interface ForecastList {
  status: "ok" | "awaiting_g1" | string;
  gate: string | null;
  message: string;
  items: ForecastBrief[];
  site_id?: string;
  unit?: string;
}
export interface MetricRow {
  site_id: string;
  metric: Metric;
  horizon_h: number;
  model_version: string;
  role: "reference" | "shadow";
  versions: number;
  eligible: number;
  verified: number;
  pending: number;
  missing: number;
  invalid: number;
  conflict: number;
  abstained: number;
  n: number;
  match_rate: number | null;
  mae: number | null;
  rmse: number | null;
  bias: number | null;
  interval_n: number;
  interval_coverage: number | null;
  interval_mean_width: number | null;
  baseline_n: number;
  baseline_mae: number | null;
  skill: number | null;
}
export interface MetricList {
  status: string;
  gate: string | null;
  message: string;
  items: MetricRow[];
}
export interface ProofInput {
  id: number;
  observed_at: string;
  known_at: string;
  revision: number;
  raw_sha256: string;
}
export interface ProofEvaluation {
  revision: number;
  evaluator_version: string;
  status: EvaluationStatus;
  matched_at: string | null;
  actual: number | null;
  error: number | null;
  abs_error: number | null;
  sq_error: number | null;
  covered: boolean | null;
  delta_seconds: number | null;
  reason: string | null;
  sha256: string;
  observation_id: number | null;
  observed_at: string | null;
  known_at: string | null;
  observation_revision: number | null;
  raw_sha256: string | null;
}
export interface Proof {
  forecast: ForecastItem;
  model: { version: string; family: string; configuration: Record<string, unknown>; created_at: string };
  features: {
    id: number;
    version: string;
    sha256: string;
    latest_known_at: string;
    values: Record<string, unknown>;
  };
  inputs: ProofInput[];
  evaluations: ProofEvaluation[];
  checks: Record<string, boolean | null>;
  attribution: string | null;
  source_id: string;
}
export interface DemoProof {
  synthetic: true;
  notice: string;
  generator: string;
  site: { id: string; name: string };
  forecasts: ForecastItem[];
  proof: Proof;
  history: Point[];
}
export interface CalendarDay {
  date: string;
  weekday: string;
  is_weekend: boolean;
  season: string;
  holiday: string | null;
  holiday_rule: string | null;
  start_utc: string;
  end_utc: string;
  hours_in_day: number;
}
export interface Context extends CalendarDay {
  territory: string;
  timezone: string;
  version: string;
  calendar_source: string;
  days: CalendarDay[];
  sources: Source[];
}

export type ModelState = "ready" | "awaiting_g1" | "weights_absent" | "weights_present" | "awaiting_corpus";
export interface EngineModel {
  id: string;
  name: string;
  family: "baseline" | "classical" | "deep";
  method: string;
  role: string;
  state: ModelState;
  repository?: string | null;
  revision?: string | null;
  license?: string | null;
  package?: string | null;
  weights_bytes?: number | null;
}
export interface Engine {
  as_of: string;
  collector: {
    status: "ok" | "late" | "failing" | "no_data";
    cadence_min: number;
    last_run_at: string | null;
    last_status: string | null;
    next_expected_at: string | null;
    runs_24h: number;
    failed_24h: number;
  };
  archive: {
    sites: number;
    observations: number;
    raw_snapshots: number;
    first_observed_at: string | null;
    last_observed_at: string | null;
    min_hours_7d: number;
    g1_target_hours: number;
  };
  forecasting: {
    ledger: "awaiting_g1" | "open";
    enabled: boolean;
    forecasts: number | null;
    evaluations: number | null;
    horizons_h: number[];
    contexts_h: number[];
  };
  agent: {
    model: string;
    planner: "deterministic" | "local_model";
    tools: string[];
    max_tool_calls: number;
    deadline_s: number;
    concurrency: number;
    write_tools: number;
  };
  models: EngineModel[];
  hardware: { audited_at: string | null; gpu: string | null; vram_mib: number | null; cuda_test: string | null } | null;
}

/** Ancien nom conservé : nombre fr-CA, « n. d. » pour une valeur absente (jamais 0). */
export const display = (value: number | null | undefined) => num(value);

const hospitalPrefix =
  /^H[ôo]pital\s+(?:(?:et centre de r[ée]adaptation|du CSSS|de la r[ée]gion)\s+)?(?:de\s+|d['\u2019])?/i;

export function siteLabel(site: Site): string {
  const place = site.name.replace(hospitalPrefix, "").trim() || site.name;
  if (place !== place.toLocaleUpperCase("fr-CA")) return place;
  return place
    .toLocaleLowerCase("fr-CA")
    .replace(
      /(^|[\s-])(\p{L})/gu,
      (_, separator: string, initial: string) => separator + initial.toLocaleUpperCase("fr-CA"),
    );
}

export function siteFullName(site: Site): string {
  if (site.name !== site.name.toLocaleUpperCase("fr-CA")) return site.name;
  const prefix = (site.name.match(hospitalPrefix)?.[0] ?? "").toLocaleLowerCase("fr-CA");
  return (
    prefix.charAt(0).toLocaleUpperCase("fr-CA") +
    prefix.slice(1).replace(/csss/g, "CSSS") +
    siteLabel(site)
  );
}

/** Ordre géographique d'ouest en est (longitude), jamais par valeur. */
export function geoOrder<T extends Site>(sites: T[]): T[] {
  return [...sites].sort((a, b) => a.lon - b.lon || a.id.localeCompare(b.id));
}

export function dateLabel(
  value: string | null | undefined,
  zone: string,
  opts: Intl.DateTimeFormatOptions,
) {
  if (!value || !Number.isFinite(Date.parse(value))) return "Non disponible";
  return new Intl.DateTimeFormat("fr-CA", { timeZone: zone, ...opts }).format(new Date(value));
}
/** Période récente, arrondie à dix minutes : les lecteurs proches demandent la même adresse et partagent la réponse. */
export function recentRange(days: number, now: number) {
  const slot = 600_000;
  return windowOf(days, Math.ceil(now / slot) * slot + 60_000);
}
export function windowOf(days: number, end: number) {
  return { from: new Date(end - days * 86_400_000).toISOString(), to: new Date(end).toISOString() };
}
export function apiPath(path: string, params: Record<string, string> = {}): string {
  const q = new URLSearchParams(params).toString();
  return API + path + (q ? "?" + q : "");
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly detail?: unknown,
  ) {
    super(message);
  }
}

export async function request<T>(
  path: string,
  params: Record<string, string> = {},
  init: RequestInit = {},
): Promise<T> {
  const response = await fetch(apiPath(path, params), {
    ...init,
    headers: { Accept: "application/json", ...init.headers },
  });
  if (!response.ok) {
    let detail: unknown;
    try {
      detail = (await response.json())?.detail;
    } catch {
      detail = undefined;
    }
    const message =
      response.status === 401 || response.status === 403
        ? "Accès refusé."
        : response.status === 429
          ? "Trop de requêtes : nouvelle tentative au prochain rafraîchissement."
          : response.status === 503
            ? "Archive momentanément indisponible."
            : "Réponse HTTP " + response.status + ".";
    throw new ApiError(message, response.status, detail);
  }
  return (await response.json()) as T;
}

export async function historyFor(
  site: Site,
  metric: Metric,
  range: { from: string; to: string },
  signal: AbortSignal,
) {
  const items: Point[] = [];
  const seen = new Set<string>();
  let cursor: string | null | undefined;
  do {
    const page: Items<Point> = await request(
      "/sites/" + encodeURIComponent(site.id) + "/history",
      { ...range, metric, limit: "1000", ...(cursor ? { cursor } : {}) },
      { signal },
    );
    items.push(...page.items);
    cursor = page.next_cursor;
    if (cursor) {
      if (seen.has(cursor)) throw new Error("Pagination répétée dans l'historique.");
      seen.add(cursor);
    }
  } while (cursor);
  return items;
}
export function latestRevisions(points: Point[]): Point[] {
  const selected = new Map<number, Point>();
  for (const row of points) {
    const timestamp = Date.parse(row.observed_at);
    if (!Number.isFinite(timestamp)) continue;
    const prior = selected.get(timestamp);
    if (!prior || row.revision > prior.revision) selected.set(timestamp, row);
  }
  return [...selected.entries()].sort(([a], [b]) => a - b).map(([, row]) => row);
}
export function chartPoints(points: Point[]): [number, number | null][] {
  const result: [number, number | null][] = [];
  let prior: number | undefined;
  for (const p of latestRevisions(points)) {
    const t = Date.parse(p.observed_at);
    // La rupture explicite n'est jamais un relevé et reste absente des exports.
    if (prior !== undefined && t - prior > GAP_MS) result.push([(t + prior) / 2, null]);
    result.push([t, p.value]);
    prior = t;
  }
  return result;
}
