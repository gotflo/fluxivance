// Formats fr-CA : « 14 h 05 », « 6 déc. 2026 », « 1 234,5 », « 125,3 % », fuseau nommé (HNE ou HAE).
export const DEFAULT_ZONE = "America/Toronto";
export const NBSP = " ";
/** Valeur absente : « n. d. » (non disponible), jamais 0. */
export const ABSENT = "n." + NBSP + "d.";

const formatters = new Map<string, Intl.DateTimeFormat>();

function dtf(zone: string, options: Intl.DateTimeFormatOptions): Intl.DateTimeFormat {
  const key = zone + JSON.stringify(options);
  let formatter = formatters.get(key);
  if (!formatter) {
    formatter = new Intl.DateTimeFormat("fr-CA", { timeZone: zone, ...options });
    formatters.set(key, formatter);
  }
  return formatter;
}

/** Instant en millisecondes, ou null si la valeur est absente ou illisible. */
export function ms(value: string | number | null | undefined): number | null {
  if (value === null || value === undefined || value === "") return null;
  const t = typeof value === "number" ? value : Date.parse(value);
  return Number.isFinite(t) ? t : null;
}

function guard(value: string | number | null | undefined, render: (t: number) => string) {
  const t = ms(value);
  return t === null ? ABSENT : render(t);
}

/** « 14 h 05 » à l'heure locale du territoire. */
export function clock(value: string | number | null | undefined, zone = DEFAULT_ZONE): string {
  return guard(value, (t) =>
    dtf(zone, { hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(t),
  );
}

/** « 14 h » : graduation horaire. */
export function hourLabel(value: string | number, zone = DEFAULT_ZONE): string {
  return guard(value, (t) => localHour(t, zone).toString().padStart(2, "0") + NBSP + "h");
}

/** « dim. 6 déc. » */
export function dayLabel(value: string | number | null | undefined, zone = DEFAULT_ZONE): string {
  return guard(value, (t) => dtf(zone, { weekday: "short", day: "numeric", month: "short" }).format(t));
}

/** « 6 déc. 2026 » */
export function shortDate(value: string | number | null | undefined, zone = DEFAULT_ZONE): string {
  return guard(value, (t) => dtf(zone, { day: "numeric", month: "short", year: "numeric" }).format(t));
}

/** « samedi 6 décembre 2026 » */
export function longDate(value: string | number | null | undefined, zone = DEFAULT_ZONE): string {
  return guard(value, (t) =>
    dtf(zone, { weekday: "long", day: "numeric", month: "long", year: "numeric" }).format(t),
  );
}

/** « 6 déc. 14 h 05 » */
export function stamp(value: string | number | null | undefined, zone = DEFAULT_ZONE): string {
  return guard(value, (t) => dtf(zone, { day: "numeric", month: "short" }).format(t) + " " + clock(t, zone));
}

/** Abréviation du fuseau à cet instant : HNE ou HAE pour America/Toronto. */
export function zoneAbbr(value: string | number | null | undefined, zone = DEFAULT_ZONE): string {
  return guard(value, (t) => {
    const part = dtf(zone, { timeZoneName: "short" })
      .formatToParts(t)
      .find((p) => p.type === "timeZoneName");
    return part?.value ?? zone;
  });
}

export const ZONE_NAMES: Record<string, string> = {
  HNE: "Heure normale de l'Est (UTC-5)",
  HAE: "Heure avancée de l'Est (UTC-4)",
};

/** « 19:05 UTC » : complément de l'heure locale dans les infobulles. */
export function utcClock(value: string | number | null | undefined): string {
  return guard(value, (t) => new Date(t).toISOString().slice(11, 16) + " UTC");
}

/** ISO 8601 en UTC, suffixe Z. */
export function isoUtc(value: string | number | null | undefined): string {
  return guard(value, (t) => new Date(t).toISOString().replace(".000Z", "Z"));
}

/** Heure locale (0 à 23) : les décalages du fuseau sont des heures entières. */
export function localHour(t: number, zone = DEFAULT_ZONE): number {
  // fr-CA écrit « 14 h » : on lit la seule partie « hour ».
  const part = dtf(zone, { hour: "2-digit", hourCycle: "h23" })
    .formatToParts(t)
    .find((p) => p.type === "hour");
  return Number(part?.value ?? NaN) % 24;
}

/** Date civile locale « 2026-12-06 ». */
export function localDateKey(t: number, zone = DEFAULT_ZONE): string {
  return dtf(zone, { year: "numeric", month: "2-digit", day: "2-digit" }).format(t);
}

/** Durée lisible : « 23 min », « 2 h 10 », « 3 j 4 h ». */
export function duration(minutes: number | null | undefined): string {
  if (minutes === null || minutes === undefined || !Number.isFinite(minutes)) return ABSENT;
  const m = Math.max(0, Math.round(minutes));
  if (m < 60) return m + NBSP + "min";
  if (m < 48 * 60) {
    const h = Math.floor(m / 60);
    const rest = m % 60;
    return h + NBSP + "h" + (rest ? " " + String(rest).padStart(2, "0") : "");
  }
  const d = Math.floor(m / 1440);
  const h = Math.floor((m % 1440) / 60);
  return d + NBSP + "j" + (h ? " " + h + NBSP + "h" : "");
}

/** « il y a 23 min » */
export function age(minutes: number | null | undefined): string {
  const text = duration(minutes);
  return text === ABSENT ? "âge inconnu" : "il y a " + text;
}

const numbers = new Map<number, Intl.NumberFormat>();

/** Nombre fr-CA ; null et non-fini donnent « n. d. » (jamais 0). */
export function num(value: number | null | undefined, digits = 1): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return ABSENT;
  let formatter = numbers.get(digits);
  if (!formatter) {
    formatter = new Intl.NumberFormat("fr-CA", { maximumFractionDigits: digits });
    numbers.set(digits, formatter);
  }
  return formatter.format(value);
}

/** « 125,3 % » avec espace insécable. */
export function pct(value: number | null | undefined, digits = 1): string {
  const text = num(value, digits);
  return text === ABSENT ? text : text + NBSP + "%";
}

/** « +3 » ou « -2 » : écart signé. */
export function signed(value: number | null | undefined, digits = 1): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return ABSENT;
  return (value > 0 ? "+" : "") + num(value, digits);
}

/** « 2e97...7676 » */
export function shortHash(sha: string | null | undefined, head = 4, tail = 4): string {
  if (!sha) return ABSENT;
  return sha.length <= head + tail + 1 ? sha : sha.slice(0, head) + "..." + sha.slice(-tail);
}

export function minutesBetween(a: number | null, b: number | null): number | null {
  return a === null || b === null ? null : (b - a) / 60_000;
}
