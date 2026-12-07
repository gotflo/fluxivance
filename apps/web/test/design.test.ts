import assert from "node:assert/strict";
import test from "node:test";
import { axisMax, gapAreas, GAP_MS, isStale, jaugeMax, localTicks, STALE_MIN } from "../src/charts/time.ts";
import { geoOrder, type Point, type Proof } from "../src/data.ts";
import { age, clock, duration, isoUtc, num, pct, shortHash, signed, zoneAbbr } from "../src/lib/format.ts";
import { compareWithLedger, recompute, timelineChecks } from "../src/lib/proof.ts";
import { href, resolve } from "../src/lib/router.ts";
import { battementSlots, battementSummary, coverageMatrix, hourlyProfile } from "../src/lib/stats.ts";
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

test("formats fr-CA : heure locale, fuseau nommé, nombres, signe moins typographique", () => {
  const winter = Date.UTC(2026, 11, 6, 19, 5);
  const summer = Date.UTC(2026, 6, 6, 18, 5);
  assert.equal(clock(winter), "14 h 05");
  assert.equal(clock(summer), "14 h 05");
  assert.equal(zoneAbbr(winter), "HNE");
  assert.equal(zoneAbbr(summer), "HAE");
  assert.equal(isoUtc(winter), "2026-12-06T19:05:00Z");
  assert.equal(num(null), "—");
  assert.equal(num(0), "0");
  assert.match(num(1234.56), /^1\s234,6$/u);
  assert.equal(pct(125.34), "125,3 %");
  assert.equal(signed(3), "+3");
  assert.equal(signed(-2), "−2");
  assert.equal(duration(23), "23 min");
  assert.equal(duration(130), "2 h 10");
  assert.equal(age(5), "il y a 5 min");
  assert.equal(shortHash("2e97653a5d0d49dc70820f6bb154dcd76d8d6c72fc3b03d935bef876da5e7676"), "2e97…7676");
});

test("anciennes adresses redirigées vers les verbes, chemins inconnus vers l’accueil", () => {
  const cases: [string, string, string][] = [
    ["#/sites", "#/", "observer"],
    ["#/sites/51218394", "#/observer/51218394", "observer"],
    ["#/previsions", "#/anticiper", "anticiper"],
    ["#/validation", "#/verifier", "verifier"],
    ["#/contexte", "#/comprendre", "comprendre"],
    ["#/sources", "#/verifier/sources", "verifier"],
    ["#/assistant", "#/interroger", "interroger"],
    ["#/inconnu/zzz", "#/", "observer"],
  ];
  for (const [hash, canonical, verb] of cases) {
    const r = resolve(hash);
    assert.equal(r.canonical, canonical, hash);
    assert.equal(r.route.verb, verb, hash);
    assert.equal(r.redirected, true, hash);
  }
  const proof = resolve("#/verifier/preuves/demo?site=1");
  assert.equal(proof.redirected, false);
  assert.deepEqual(proof.route.parts, ["preuves", "demo"]);
  assert.equal(proof.route.query.get("site"), "1");
  assert.equal(href("/observer/a b", { t: "provenance", vide: "" }), "#/observer/a%20b?t=provenance");
});

test("trous : au-delà de 90 min sans publication ; un relevé publié vide n’est pas un trou", () => {
  const t0 = Date.UTC(2026, 0, 1);
  assert.equal(GAP_MS, 90 * 60_000);
  assert.deepEqual(gapAreas([t0, t0 + H, t0 + 2 * H, t0 + 4 * H]), [[t0 + 2 * H, t0 + 4 * H]]);
  assert.deepEqual(gapAreas([t0 + 85 * 60_000, t0]), []);
  assert.equal(STALE_MIN, 120);
  assert.equal(isStale(121), true);
  assert.equal(isStale(120), false);
  assert.equal(isStale(null), false);
});

test("échelles : comptes depuis 0, occupation jamais plafonnée à 100 %, jauge au-delà de la valeur", () => {
  assert.equal(axisMax([null, 0], false), 5);
  assert.equal(axisMax([12, 37, null], false), 40);
  assert.equal(axisMax([95], true), 110);
  assert.equal(axisMax([187.5], true), 190);
  assert.equal(jaugeMax(null), 150);
  assert.equal(jaugeMax(80), 150);
  assert.equal(jaugeMax(187.5), 200);
});

test("graduations à l’heure de Toronto, minuit local compris le jour du changement d’heure", () => {
  const start = Date.UTC(2026, 10, 1, 0);
  const ticks = localTicks(start, start + 48 * H, 24, "America/Toronto");
  // 1er nov. 2026 : retour à l'heure normale ; minuits locaux = 04:00 UTC (HAE) puis 05:00 UTC (HNE).
  assert.deepEqual(ticks, [Date.UTC(2026, 10, 1, 4), Date.UTC(2026, 10, 2, 5)]);
  const six = localTicks(Date.UTC(2026, 11, 6, 0), Date.UTC(2026, 11, 6, 23), 6, "America/Toronto");
  assert.deepEqual(six, [Date.UTC(2026, 11, 6, 5), Date.UTC(2026, 11, 6, 11), Date.UTC(2026, 11, 6, 17), Date.UTC(2026, 11, 6, 23)]);
});

test("ordre géographique d’ouest en est, indépendant des valeurs et du nom", () => {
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

test("fiche de preuve : recalcul identique au registre et contrôles d’ordre", () => {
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

test("sceau : glyphe déterministe, 32 rayons tirés de l’empreinte", () => {
  const sha = "2e97653a5d0d49dc70820f6bb154dcd76d8d6c72fc3b03d935bef876da5e7676";
  assert.equal(sealRays(sha).length, 32);
  assert.deepEqual(sealRays(sha), sealRays(sha));
  assert.equal(sealRays(sha)[0], 0x2e);
  assert.notDeepEqual(sealRays(sha), sealRays("f" + sha.slice(1)));
});
