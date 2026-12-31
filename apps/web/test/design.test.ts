import assert from "node:assert/strict";
import test from "node:test";
import { axisMax, axisSteps, gapAreas, GAP_MS, isStale, localTicks, STALE_MIN } from "../src/charts/time.ts";
import { geoOrder, type ForecastItem, type MetricRow, type Point, type Proof } from "../src/data.ts";
import {
  aroundHour,
  currentRun,
  daysText,
  errorText,
  extremes,
  gapSentence,
  habit,
  habitText,
  margin,
  modelName,
  nextForecast,
  typicalError,
} from "../src/lib/clair.ts";
import { age, clock, duration, hourLabel, isoUtc, num, pct, shortHash, signed } from "../src/lib/format.ts";
import { compareWithLedger, recompute, timelineChecks } from "../src/lib/proof.ts";
import { lede, partOfDay, valueBefore } from "../src/lib/latest.ts";
import { href, resolve } from "../src/lib/router.ts";
import { battementSlots, battementSummary, coverageMatrix, earlierDays, hourlyProfile, middleHalf } from "../src/lib/stats.ts";
import { sealRays } from "../src/components/ui.tsx";

// Fixtures synthétiques : aucune ne décrit un établissement réel.
const H = 3_600_000;
const point = (iso: string, value: number | null, revision = 1): Point => ({
  observed_at: iso,
  known_at: iso,
  value,
  revision,
  raw_sha256: "synthetic",
});

test("formats fr-CA : heure locale, nombres, valeur absente", () => {
  const winter = Date.UTC(2026, 11, 6, 19, 5);
  const summer = Date.UTC(2026, 6, 6, 18, 5);
  assert.equal(clock(winter), "14 h 05");
  assert.equal(clock(summer), "14 h 05");
  assert.equal(clock(Date.UTC(2026, 11, 6, 11, 5)), "6 h 05");
  assert.equal(hourLabel(Date.UTC(2026, 11, 6, 5)), "0\u00a0h");
  assert.equal(isoUtc(winter), "2026-12-06T19:05:00Z");
  assert.equal(num(null), "n.\u00a0d.");
  assert.equal(num(0), "0");
  assert.match(num(1234.56), /^1\s234,6$/u);
  assert.equal(pct(125.34), "125,3 %");
  assert.equal(signed(3), "+3");
  assert.equal(signed(-2), "-2");
  assert.equal(duration(23), "23 min");
  assert.equal(duration(130), "2 h 10");
  assert.equal(age(5), "il y a 5 min");
  assert.equal(shortHash("2e97653a5d0d49dc70820f6bb154dcd76d8d6c72fc3b03d935bef876da5e7676"), "2e97...7676");
});

test("moment de la journée : l'heure locale du relevé, été comme hiver", () => {
  const zone = "America/Toronto";
  const at = (iso: string) => partOfDay(Date.parse(iso), zone);
  assert.equal(at("2026-12-23T07:50:00Z"), "Cette nuit");
  assert.equal(at("2026-12-23T13:50:00Z"), "Ce matin");
  assert.equal(at("2026-12-23T19:50:00Z"), "Cet après-midi");
  assert.equal(at("2026-12-24T00:50:00Z"), "Ce soir");
  assert.equal(at("2026-07-06T16:05:00Z"), "Cet après-midi");
  const site = { id: "s1", name: "Synthétique" } as never;
  const latest = { observed_at: "2026-12-23T19:50:00Z", values: { patients_waiting: 4 } } as never;
  const said = (now: string, results = [{ site, latest, missing: false }]) => {
    const l = lede(results, "Essai", zone, Date.parse(now));
    return [l.opening, l.figure, l.rest].filter(Boolean).join(" ");
  };
  assert.equal(said("2026-12-23T20:50:00Z"), "Cet après-midi, 4 personnes attendent un médecin à l'urgence de Essai.");
  // Un chiffre de plus de deux heures ne se fait pas passer pour l'instant présent.
  assert.match(said("2026-12-23T23:50:00Z"), /^Au dernier chiffre publié, 4 personnes/);
  assert.equal(said("2026-12-23T20:50:00Z", []), "Aucun chiffre publié pour le moment.");
});

test("anciennes adresses redirigées vers la page équivalente, chemin inconnu annoncé comme tel", () => {
  const cases: [string, string, string][] = [
    ["#/sites", "#/", "observer"],
    ["#/sites/51218394", "#/observer/51218394", "observer"],
    ["#/previsions", "#/", "observer"],
    ["#/anticiper", "#/", "observer"],
    ["#/anticiper?site=51218394&m=occupancy_pct&d=3&modele=x", "#/observer/51218394?m=occupancy_pct", "observer"],
    ["#/validation", "#/verifier", "verifier"],
    ["#/contexte", "#/comprendre", "comprendre"],
    ["#/sources", "#/verifier/sources", "verifier"],
    ["#/assistant", "#/interroger", "interroger"],
  ];
  for (const [hash, canonical, verb] of cases) {
    const r = resolve(hash);
    assert.equal(r.canonical, canonical, hash);
    assert.equal(r.route.verb, verb, hash);
    assert.equal(r.redirected, true, hash);
  }
  const unknown = resolve("#/inconnu/zzz");
  assert.deepEqual([unknown.route.verb, unknown.redirected], ["inconnue", false]);
  const proof = resolve("#/verifier/preuves/demo?site=1");
  assert.equal(proof.redirected, false);
  assert.deepEqual(proof.route.parts, ["preuves", "demo"]);
  assert.equal(proof.route.query.get("site"), "1");
  assert.equal(href("/observer/a b", { t: "provenance", vide: "" }), "#/observer/a%20b?t=provenance");
});

test("trous : au-delà de 90 min sans publication ; un relevé publié vide n'est pas un trou", () => {
  const t0 = Date.UTC(2026, 0, 1);
  assert.equal(GAP_MS, 90 * 60_000);
  assert.deepEqual(gapAreas([t0, t0 + H, t0 + 2 * H, t0 + 4 * H]), [[t0 + 2 * H, t0 + 4 * H]]);
  assert.deepEqual(gapAreas([t0 + 85 * 60_000, t0]), []);
  assert.equal(STALE_MIN, 120);
  assert.equal(isStale(121), true);
  assert.equal(isStale(120), false);
  assert.equal(isStale(null), false);
});

test("échelles : comptes depuis 0, occupation jamais plafonnée à 100 %, graduations rondes", () => {
  assert.equal(axisMax([null, 0], false), 5);
  assert.equal(axisMax([12, 37, null], false), 40);
  assert.equal(axisMax([95], true), 110);
  assert.equal(axisMax([187.5], true), 190);
  for (const top of [5, 9, 40, 45, 110, 190, 1234]) {
    for (const count of [2, 5]) {
      const { max, interval } = axisSteps(top, count);
      assert.ok(max >= top && max / interval <= count && Number.isInteger(max / interval), `${top} en ${count}`);
    }
  }
});

test("graduations à l'heure de Toronto, minuit local compris le jour du changement d'heure", () => {
  const start = Date.UTC(2026, 10, 1, 0);
  const ticks = localTicks(start, start + 48 * H, 24, "America/Toronto");
  // 1er nov. 2026 : retour à l'heure normale ; minuits locaux = 04:00 UTC (HAE) puis 05:00 UTC (HNE).
  assert.deepEqual(ticks, [Date.UTC(2026, 10, 1, 4), Date.UTC(2026, 10, 2, 5)]);
  const six = localTicks(Date.UTC(2026, 11, 6, 0), Date.UTC(2026, 11, 6, 23), 6, "America/Toronto");
  assert.deepEqual(six, [Date.UTC(2026, 11, 6, 5), Date.UTC(2026, 11, 6, 11), Date.UTC(2026, 11, 6, 17), Date.UTC(2026, 11, 6, 23)]);
});

test("ordre géographique d'ouest en est, indépendant des valeurs et du nom", () => {
  const sites = [
    { id: "b", name: "Est", lat: 0, lon: -70.9 },
    { id: "a", name: "Ouest", lat: 0, lon: -71.2 },
    { id: "c", name: "Centre", lat: 0, lon: -71.0 },
  ];
  assert.deepEqual(geoOrder(sites).map((s) => s.id), ["a", "c", "b"]);
});

test("battement : 96 créneaux, nouveauté, passage, échec et absence distincts", () => {
  const asOf = "2026-12-06T19:07:00Z";
  const slots = battementSlots(
    [
      { slot: "2026-12-06T19:00:00Z", runs: 1, new: 1, unchanged: 0, failed: 0 },
      { slot: "2026-12-06T18:45:00Z", runs: 1, new: 0, unchanged: 1, failed: 0 },
      { slot: "2026-12-06T18:30:00Z", runs: 1, new: 0, unchanged: 0, failed: 1 },
    ],
    asOf,
  );
  assert.equal(slots.length, 96);
  assert.equal(slots[95].start, Date.parse("2026-12-06T19:00:00Z"));
  assert.deepEqual(slots.slice(-4).map((s) => s.state), ["absent", "echec", "passage", "nouveau"]);
  assert.deepEqual(battementSummary(slots), { runs: 3, fresh: 1, failed: 1, absent: 93 });
});

test("matrice de couverture : relevé, révision, publication vide, trou et à venir", () => {
  const end = Date.UTC(2026, 11, 6, 17, 30); // 12 h 30 HNE
  const rows = coverageMatrix(
    [
      point("2026-12-06T13:50:00Z", 4),
      point("2026-12-06T14:50:00Z", 5, 2),
      point("2026-12-06T15:50:00Z", null),
    ],
    end,
    1,
    "America/Toronto",
  );
  assert.equal(rows.length, 1);
  assert.equal(rows[0].date, "2026-12-06");
  const s = rows[0].cells.map((c) => c.state);
  assert.deepEqual([s[8], s[9], s[10], s[11], s[12], s[13]], ["releve", "revise", "vide", "absent", "absent", "avenir"]);
  assert.equal(rows[0].covered, 3);
  assert.equal(rows[0].expected, 13);
});

test("profil horaire : médiane et quartiles par heure locale, valeurs nulles exclues", () => {
  const profile = hourlyProfile(
    [point("2026-12-01T14:00:00Z", 2), point("2026-12-02T14:00:00Z", 4), point("2026-12-03T14:00:00Z", null)],
    "America/Toronto",
  );
  assert.equal(profile[9].n, 2);
  assert.equal(profile[9].median, 3);
  assert.equal(profile[10].median, null);
});

test("fiche de preuve : recalcul identique au registre et contrôles d'ordre", () => {
  assert.deepEqual(recompute(24, 26, null, null, 27), { error: -2, absError: 2, covered: null, baselineError: 1 });
  assert.equal(recompute(10, 12, 8, 11, null).covered, false);
  const proof = {
    forecast: {
      origin_at: "2026-11-30T18:50:00Z",
      cutoff_at: "2026-11-30T18:55:00Z",
      generated_at: "2026-11-30T18:55:00Z",
      target_at: "2026-11-30T21:50:00Z",
      point: 24,
      q10: null,
      q90: null,
      baseline: 27,
    },
    inputs: [{ known_at: "2026-11-30T18:52:00Z" }],
    evaluations: [{ status: "verified", actual: 26, error: -2, abs_error: 2, covered: null, known_at: "2026-11-30T21:52:00Z" }],
  } as unknown as Proof;
  assert.equal(compareWithLedger(proof).identical, true);
  assert.ok(timelineChecks(proof).every((c) => c.ok === true));
  const tampered = { ...proof, evaluations: [{ ...proof.evaluations[0], error: -3 }] } as Proof;
  assert.deepEqual(compareWithLedger(tampered).differences, ["erreur signée"]);
  const late = { ...proof, inputs: [{ known_at: "2026-11-30T19:00:00Z" }] } as unknown as Proof;
  assert.equal(timelineChecks(late).find((c) => c.key === "inputs")?.ok, false);
});

test("sceau : glyphe déterministe, 32 rayons tirés de l'empreinte", () => {
  const sha = "2e97653a5d0d49dc70820f6bb154dcd76d8d6c72fc3b03d935bef876da5e7676";
  assert.equal(sealRays(sha).length, 32);
  assert.deepEqual(sealRays(sha), sealRays(sha));
  assert.equal(sealRays(sha)[0], 0x2e);
  assert.notDeepEqual(sealRays(sha), sealRays("f" + sha.slice(1)));
});

test("phrases : « d'habitude » compare à la même heure, et se tait sans dix jours", () => {
  const at = (day: number) => new Date(Date.UTC(2026, 11, day, 17, 50)).toISOString();
  const month = [10, 12, 14, 16, 18, 20, 22, 24, 26, 28].map((v, i) => point(at(i + 1), v));
  const now = at(12);
  assert.equal(habit(month, now, 30)?.text, "plus que d'habitude");
  assert.equal(habit(month, now, 11)?.text, "moins que d'habitude");
  assert.equal(habitText(habit(month, now, 19)!, "patients_waiting").join(" "), "Comme d'habitude (entre 15 et 23)");
  // Aux bornes, la phrase et la fourchette disent la même chose.
  assert.equal(habitText(habit(month, now, 23)!, "patients_waiting").join(" "), "Comme d'habitude (entre 15 et 23)");
  assert.equal(habitText(habit(month, now, 24)!, "patients_waiting").join(" "), "Plus que d'habitude (entre 15 et 23)");
  assert.equal(habitText(habit(month, now, 14)!, "occupancy_pct").join(" "), "Moins que d'habitude (entre 15 et 23\u00a0%)");
  const flat = month.map((p) => ({ ...p, value: 11 }));
  assert.equal(habitText(habit(flat, now, 11)!, "patients_waiting").join(" "), "Comme d'habitude (11)");
  assert.equal(habit(month.slice(1), now, 30), null);
  assert.equal(habit(month, now, null), null);
  // Le relevé du jour ne compte pas dans sa propre habitude.
  assert.equal(habit([...month.slice(1), point(now, 30)], now, 30), null);
});

test("phrases : chiffre d'avant, écart moyen et verdict restent ceux des mesures", () => {
  const day = [point("2026-12-06T14:50:00Z", 9), point("2026-12-06T15:50:00Z", null), point("2026-12-06T17:50:00Z", 12)];
  assert.equal(valueBefore(day, "2026-12-06T17:50:00Z", 3), 9);
  // Ni un chiffre manquant ni un autre moment ne servent de comparaison.
  assert.equal(valueBefore(day, "2026-12-06T17:50:00Z", 2), null);
  assert.equal(valueBefore(day, "2026-12-06T17:50:00Z", 1), null);
  assert.equal(errorText(0.4), "1\u00a0personne au plus");
  assert.equal(errorText(5.08), "5\u00a0personnes environ");
  assert.equal(gapSentence(8, "patients_waiting"), "La prévision était trop haute de 8\u00a0personnes.");
  assert.equal(gapSentence(-1, "occupancy_pct"), "La prévision était trop basse de 1\u00a0point.");
  assert.equal(gapSentence(0.2, "patients_waiting"), "La prévision était juste.");
  assert.equal(modelName("daily-naive-v2"), "Même heure, la veille");
  assert.equal(modelName("lightgbm-2026w51"), "LightGBM (à l'essai)");
  const row = (site_id: string, n: number, mae: number | null) =>
    ({ site_id, n, mae, horizon_h: 3, metric: "patients_waiting", model_version: "persistence-v1" }) as MetricRow;
  assert.deepEqual(typicalError([row("a", 10, 2), row("b", 30, 6), row("c", 0, null)], "persistence-v1", 3), { error: 5, n: 40 });
  assert.equal(typicalError([row("c", 0, null)], "persistence-v1", 3), null);
});

test("phrases : la prévision montrée est à trois heures, sinon la plus proche ; l'heure chargée demande assez de jours", () => {
  const now = Date.UTC(2026, 11, 6, 12);
  const f = (horizon_h: number, model_version = "persistence-v1") =>
    ({ horizon_h, model_version, point: 4, target_at: new Date(now + horizon_h * H).toISOString() }) as ForecastItem;
  assert.equal(nextForecast([f(1), f(3), f(6), f(3, "lightgbm")], now)?.horizon_h, 3);
  assert.equal(nextForecast([f(6), f(1)], now)?.horizon_h, 1);
  assert.equal(nextForecast([f(1)], now + 2 * H), null);
  // La courbe ne garde que le dernier calcul, et seulement ce qui reste à venir.
  const run = (horizon_h: number, made: number, status = "awaiting_target") =>
    ({ ...f(horizon_h), generated_at: new Date(now - made * H).toISOString(), evaluation_status: status }) as ForecastItem;
  const items = [run(6, 0), run(3, 0), run(1, 0, "verified"), run(3, 1), { ...run(1, 0), model_version: "lightgbm" }];
  assert.deepEqual(currentRun(items, "persistence-v1", now).map((i) => i.horizon_h), [3, 6]);
  assert.deepEqual(currentRun(items, "persistence-v1", now + 4 * H).map((i) => i.horizon_h), [6]);
  const hours = (n: number) =>
    Array.from({ length: 24 }, (_, hour) => ({ hour, n, median: hour === 18 ? 30 : 10, p25: 5, p75: 35 }));
  assert.equal(extremes(hours(12))?.most.hour, 18);
  assert.equal(extremes(hours(6)), null);
  const quiet = hours(12).map((h) => (h.hour === 5 ? { ...h, median: 3 } : h));
  assert.equal(extremes(quiet)?.least.hour, 5);
  assert.deepEqual([0, 7, 12].map(aroundHour), ["vers minuit", "vers 7\u00a0h", "vers midi"]);
  // À égalité, l'heure des plus gros jours passe devant la première venue.
  assert.equal(extremes(hours(12).map((h) => ({ ...h, median: 15, p75: h.hour === 16 ? 40 : 20 })))?.most.hour, 16);
  assert.equal(daysText(hours(12)), "D'après 12 jours.");
  assert.equal(daysText(hours(12).map((h) => (h.hour > 1 ? h : { ...h, n: h.hour * 7 }))), "D'après 7 à 12 jours, selon l'heure.");
  assert.equal(margin(4.4, "patients_waiting"), "à 4 près");
  assert.equal(margin(0.2, "occupancy_pct"), "à 1 point près");
});

test("phrases : la page des habitudes et l'accueil donnent la même fourchette à la même heure", () => {
  const month = Array.from({ length: 12 }, (_, i) => point(new Date(Date.UTC(2026, 11, i + 1, 20, 50)).toISOString(), 4 + i));
  const now = new Date(Date.UTC(2026, 11, 13, 20, 50)).toISOString();
  const all = [...month, point(now, 60)];
  const slot = hourlyProfile(earlierDays(all))[15];
  const usual = habit(all, now, 60);
  assert.deepEqual([middleHalf(slot), slot.n], [[usual?.low, usual?.high], 12]);
});
