import { ApiError, latestRevisions, request, type Latest, type Point, type Site } from "../data";
import { HOUR, isStale, MINUTE } from "../charts/time";
import { age, duration, localHour } from "./format";

export type LatestResult = { site: Site; latest: Latest | null; missing: boolean; error?: string };

export function freshness(result: LatestResult | undefined, now: number) {
  if (!result) return { kind: "pending" as const, detail: undefined, age: null };
  if (result.error) return { kind: "unavailable" as const, detail: undefined, age: null };
  if (!result.latest) return { kind: "nodata" as const, detail: undefined, age: null };
  const minutes = (now - Date.parse(result.latest.observed_at)) / MINUTE;
  return isStale(minutes)
    ? { kind: "stale" as const, detail: "rien depuis " + duration(minutes), age: minutes }
    : { kind: "fresh" as const, detail: age(minutes), age: minutes };
}

export async function latestAll(sites: Site[], signal: AbortSignal): Promise<LatestResult[]> {
  return Promise.all(
    sites.map(async (site) => {
      try {
        const latest = await request<Latest>("/sites/" + encodeURIComponent(site.id) + "/latest", {}, { signal });
        return { site, latest, missing: false };
      } catch (e) {
        if (e instanceof ApiError && e.status === 404) return { site, latest: null, missing: true };
        if (signal.aborted) throw e;
        return { site, latest: null, missing: false, error: e instanceof Error ? e.message : "Erreur" };
      }
    }),
  );
}

/** Le chiffre publié tant d'heures avant celui-ci, à 20 minutes près. Jamais estimé : `null` s'il manque. */
export function valueBefore(points: Point[], latestAt: string | undefined, hours: number): number | null {
  if (!latestAt) return null;
  const target = Date.parse(latestAt) - hours * HOUR;
  return latestRevisions(points).find((p) => Math.abs(Date.parse(p.observed_at) - target) <= 20 * MINUTE)?.value ?? null;
}

const COUNTS = ["aucune", "une", "deux", "trois", "quatre", "cinq", "six"];

/** Moment de la journée du relevé, en heure locale du territoire. */
export function partOfDay(t: number, zone: string): string {
  const hour = localHour(t, zone);
  if (hour >= 5 && hour < 12) return "Ce matin";
  if (hour >= 12 && hour < 18) return "Cet après-midi";
  if (hour >= 18 && hour < 23) return "Ce soir";
  return "Cette nuit";
}

export interface Lede {
  opening: string;
  figure: string | null;
  rest: string;
  latestAt: number | null;
  counted: number;
}

/**
 * Phrase d'accroche calculée à partir des seuls relevés publiés : somme des personnes en attente
 * d'un médecin sur les établissements qui ont publié une valeur. Rien n'est extrapolé.
 */
export function lede(results: LatestResult[], territoryName: string, zone: string, now: number): Lede {
  const valid = results.filter((r) => r.latest && typeof r.latest.values.patients_waiting === "number");
  const total = results.length;
  if (!valid.length) {
    // Une panne de lecture n'est pas une absence de publication : le message d'erreur, juste dessous, le dit.
    const opening = results.some((r) => r.error) ? "Le site reste ouvert, les chiffres reviendront." : "Aucun chiffre publié pour le moment.";
    return { opening, figure: null, rest: "", latestAt: null, counted: 0 };
  }
  const latestAt = Math.max(...valid.map((r) => Date.parse(r.latest!.observed_at)));
  const stale = isStale((now - latestAt) / MINUTE);
  const sum = valid.reduce((acc, r) => acc + (r.latest!.values.patients_waiting as number), 0);
  const people = sum === 1 ? "1 personne" : `${sum.toLocaleString("fr-CA")} personnes`;
  const verb = sum === 1 ? "attend" : "attendent";
  const where =
    valid.length === total
      ? total === 1
        ? `à l'urgence de ${territoryName}`
        : `dans les ${COUNTS[total] ?? total} urgences`
      : `dans ${COUNTS[valid.length] ?? valid.length} des ${COUNTS[total] ?? total} urgences`;
  return {
    opening: stale ? "Au dernier chiffre publié," : partOfDay(latestAt, zone) + ",",
    figure: people,
    rest: `${verb} un médecin ${where}.`,
    latestAt,
    counted: valid.length,
  };
}
