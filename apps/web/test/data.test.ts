import assert from "node:assert/strict";
import test from "node:test";
import { describeTrace } from "../src/charts/trace.ts";
import { figure } from "../src/lib/clair.ts";
import { unverified } from "../src/lib/proof.ts";
import {
  apiPath,
  chartPoints,
  latestRevisions,
  historyFor,
  siteFullName,
  siteLabel,
  recentRange,
  windowOf,
  type Point,
} from "../src/data.ts";

// Fixture synthétique isolée des routes et du bundle du produit.
function point(hour: number, value: number | null, revision = 1): Point {
  const t = new Date(Date.UTC(2020, 0, 1, hour)).toISOString();
  return { observed_at: t, known_at: t, value, revision, raw_sha256: "synthetic" };
}
test("une lacune de plus de 90 min interrompt le tracé, zéro et null restent distincts", () => {
  const rows = [point(1, 0), point(2, null), point(4, 126)];
  const series = chartPoints(rows);
  assert.deepEqual(
    series.map((p) => p[1]),
    [0, null, null, 126],
  );
  assert.equal(series[2][0], Date.UTC(2020, 0, 1, 3));
  assert.equal(figure(null, "patients_waiting"), "n.\u00a0d.");
  assert.equal(figure(0, "patients_waiting"), "0");
  assert.equal(figure(126, "patients_waiting"), "126");
});
test("la révision la plus récente prévaut même si la pagination inverse l'ordre", () => {
  const rows = [point(2, 4), point(1, 1, 2), point(1, 0, 1)];
  assert.deepEqual(
    latestRevisions(rows).map((p) => p.value),
    [1, 4],
  );
  assert.equal(chartPoints(rows).length, 2);
});
test("deux lecteurs des mêmes dix minutes demandent la même période, qui couvre l'instant présent", () => {
  const now = Date.UTC(2026, 11, 20, 10, 41, 7);
  const range = recentRange(2, now);
  assert.deepEqual(recentRange(2, now + 500_000), range);
  assert.notDeepEqual(recentRange(2, now + 600_000), range);
  assert.ok(Date.parse(range.to) > now + 500_000);
  assert.equal(Date.parse(range.to) - Date.parse(range.from), 2 * 86_400_000);
});
test("l'export utilise le territoire temporel de la requête de courbe et le permis", () => {
  const end = Date.UTC(2026, 10, 2);
  const range = windowOf(7, end);
  assert.equal(Date.parse(range.to) - Date.parse(range.from), 7 * 86400000);
  const url = new URL(
    apiPath("/reports/export", {
      site_id: "site/synthétique",
      metric: "patients_waiting",
      type: "observations",
      ...range,
    }),
    "http://localhost",
  );
  assert.equal(url.searchParams.get("site_id"), "site/synthétique");
  assert.equal(url.searchParams.get("from"), range.from);
  assert.equal(url.pathname, "/api/v1/reports/export");
});
test("les libellés conservent la localité et les noms complets restent disponibles", () => {
  assert.equal(
    siteLabel({
      id: "synthetic",
      lat: 0,
      lon: 0,
      name: "Hôpital et centre de réadaptation de Jonquière",
    }),
    "Jonquière",
  );
  assert.equal(siteLabel({ id: "synthetic", lat: 0, lon: 0, name: "Hôpital de La Baie" }), "La Baie");
  const site = {
    id: "synthetic",
    lat: 0,
    lon: 0,
    name: "HÔPITAL ET CENTRE DE RÉADAPTATION DE JONQUIÈRE",
  };
  assert.equal(siteLabel(site), "Jonquière");
  assert.equal(siteFullName(site), "Hôpital et centre de réadaptation de Jonquière");
  assert.equal(siteLabel({ ...site, name: "HÔPITAL DE LA BAIE" }), "La Baie");
});

test("sept et trente jours demandent chaque page avec le même intervalle UTC", async (t) => {
  const calls: URL[] = [];
  t.mock.method(globalThis, "fetch", async (path: string) => {
    const url = new URL(path, "http://localhost");
    calls.push(url);
    return Response.json({
      items: [point(url.searchParams.has("cursor") ? 1 : 0, 0)],
      next_cursor: url.searchParams.has("cursor") ? null : "page2",
    });
  });
  for (const period of [7, 30] as const) {
    const range = windowOf(period, Date.UTC(2026, 2, 15));
    assert.equal(Date.parse(range.to) - Date.parse(range.from), period * 86400000);
    const points = await historyFor(
      { id: "synthetic", name: "Synthetic", lat: 0, lon: 0 },
      "patients_waiting",
      range,
      new AbortController().signal,
    );
    assert.equal(points.length, 2);
    const urls = calls.splice(0);
    assert.deepEqual(
      urls.map((url) => url.searchParams.get("cursor")),
      [null, "page2"],
    );
    for (const url of urls) {
      assert.equal(url.searchParams.get("from"), range.from);
      assert.equal(url.searchParams.get("to"), range.to);
    }
  }
});

test("la légende du graphique distingue un relevé publié sans valeur de zéro", () => {
  const caption = (values: (number | null)[]) =>
    describeTrace("Site", "patients_waiting", values.map((v, i) => point(i, v)), "UTC", "24 h", 0);
  assert.match(caption([4, null, null, 6]), /minimum 4.*2 relevés publiés sans chiffre \(ronds vides au bas de la courbe/);
  assert.match(caption([4, null, 6]), /1 relevé publié sans chiffre \(rond vide au bas/);
  assert.doesNotMatch(caption([0, 4]), /sans chiffre \(/);
});

test("seule une prévision encore ouverte annonce un relevé à venir", () => {
  for (const status of ["abstained", "invalid", "missing", "conflict"] as const) {
    const outcome = unverified(status, true, "06 h 50");
    assert.equal(outcome.tone, "manquante");
    assert.doesNotMatch(outcome.stamp + outcome.step + outcome.observed, /attendu|dès que/i);
  }
  assert.equal(unverified("awaiting_target", false, "06 h 50").stamp, "Enregistrée");
  assert.equal(unverified("pending", true, "06 h 50").stamp, "Chiffre réel attendu");
  assert.match(unverified("pending", true, "06 h 50").observed, /dès que le chiffre de 06 h 50 sera publié/);
});
