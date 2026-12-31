// Courbe d'un hôpital : chiffres publiés, trous, dernier chiffre, puis la suite prévue.
import type {
  CustomSeriesRenderItemAPI,
  CustomSeriesRenderItemParams,
  CustomSeriesRenderItemReturn,
  EChartsOption,
} from "echarts";
import { abstentionText, chartPoints, latestRevisions, metrics, type ForecastBrief, type Metric, type Point } from "../data";
import { FONT_SANS, type ChartTokens } from "../design/chartTokens";
import { ABSENT, clock, dayLabel, duration, hourLabel, num, pct } from "../lib/format";
import { hatch } from "./patterns";
import { axisSteps, HOUR, MINUTE, gapAreas, localTicks, tickStep } from "./time";

export interface TraceInput {
  points: Point[];
  metric: Metric;
  zone: string;
  t: ChartTokens;
  start: number;
  end: number;
  now: number;
  /** Instant du dernier relevé : la ligne du pli. */
  fold: number | null;
  stale: boolean;
  yMax: number;
  /** Premier relevé archivé pour ce site : avant, la fenêtre est « avant l'archive », pas un trou. */
  archiveStart?: number | null;
  forecasts?: ForecastBrief[];
  motion: boolean;
  label: string;
}

const escape = (s: string) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);

export function valueText(metric: Metric, value: number | null | undefined): string {
  if (value === null || value === undefined) return "Aucune valeur publiée";
  return metric === "occupancy_pct" ? pct(value) : num(value, 0) + " " + metrics[metric].unit;
}

/** « jeu. 31 déc. 14 h 50 », pour les infobulles. */
const moment = (t: number, zone: string) => `${dayLabel(t, zone)} ${clock(t, zone)}`;

function lameRender(t: ChartTokens) {
  return (_params: CustomSeriesRenderItemParams, api: CustomSeriesRenderItemAPI): CustomSeriesRenderItemReturn => {
    const x = Number(api.value(0));
    const lo = api.value(1);
    const mid = api.value(2);
    const hi = api.value(3);
    const abstained = api.value(4) === 1;
    const [cx] = api.coord([x, 0]);
    const hourPx = (api.size?.([HOUR, 0]) as number[])[0];
    const w = Math.max(8, Math.min(24, hourPx * 0.6));
    if (abstained || typeof mid !== "number" || !Number.isFinite(mid)) {
      const top = api.coord([x, 0])[1] - 26;
      return {
        type: "group",
        children: [
          {
            type: "rect",
            shape: { x: cx - w / 2, y: top, width: w, height: 22 },
            style: { fill: "none", stroke: t.abstain, lineWidth: 1, lineDash: [3, 3] },
          },
          {
            type: "line",
            shape: { x1: cx - w / 2, y1: top + 22, x2: cx + w / 2, y2: top },
            style: { stroke: t.abstain, lineWidth: 1 },
          },
        ],
      };
    }
    const yMid = api.coord([x, mid])[1];
    const children: CustomSeriesRenderItemReturn[] = [];
    let size = 5;
    if (typeof lo === "number" && typeof hi === "number" && Number.isFinite(lo) && Number.isFinite(hi)) {
      const yHi = api.coord([x, hi])[1];
      const yLo = api.coord([x, lo])[1];
      children.push({
        type: "rect",
        shape: { x: cx - w / 2, y: yHi, width: w, height: Math.max(2, yLo - yHi) },
        style: { fill: hatch(t.fcHatch, 6, 1, t.fcBand), stroke: t.fc, lineWidth: 1 },
      });
      children.push({
        type: "line",
        shape: { x1: cx - w / 2 - 3, y1: yMid, x2: cx + w / 2 + 3, y2: yMid },
        style: { stroke: t.fc, lineWidth: 2, lineDash: [4, 3] },
      });
      size = 4;
    }
    children.push({
      type: "polygon",
      shape: { points: [[cx, yMid - size], [cx + size, yMid], [cx, yMid + size], [cx - size, yMid]] },
      style: { fill: t.surface, stroke: t.fc, lineWidth: 1.5 },
    });
    return { type: "group", children } as CustomSeriesRenderItemReturn;
  };
}

export function traceOption(input: TraceInput): EChartsOption {
  const { t, metric, zone, start, end, now, fold } = input;
  const rows = latestRevisions(input.points).filter((p) => {
    const at = Date.parse(p.observed_at);
    return at >= start - HOUR && at <= end;
  });
  const byTime = new Map(rows.map((p) => [Date.parse(p.observed_at), p]));
  const series = chartPoints(rows);
  const times = rows.map((p) => Date.parse(p.observed_at));
  const empties = rows.filter((p) => p.value === null).map((p) => [Date.parse(p.observed_at), 0]);
  const last = [...rows].reverse().find((p) => p.value !== null);
  const occupancy = metric === "occupancy_pct";
  const forecasts = input.forecasts ?? [];

  const areas: unknown[] = [];
  if (fold !== null) {
    areas.push([
      { xAxis: fold, itemStyle: { color: t.sealed }, label: { show: false } },
      { xAxis: end },
    ]);
  }
  const first = times.length ? Math.min(...times) : null;
  const archive = input.archiveStart ?? null;
  const before = archive !== null && archive > start ? Math.min(archive, first ?? archive) : null;
  if (before !== null) {
    areas.push([
      {
        xAxis: start,
        itemStyle: { color: t.typical, opacity: 0.6 },
        label: { show: true, formatter: "Avant le début du suivi", color: t.subtle, fontSize: 12, position: "insideTop" },
      },
      { xAxis: before },
    ]);
  }
  // Début de fenêtre sans relevé alors que l'archive existait : c'est un trou de collecte.
  const leading: [number, number][] =
    first !== null && first - (before ?? start) > 90 * MINUTE ? [[before ?? start, first]] : [];
  for (const [a, b] of [...leading, ...gapAreas(times)]) {
    // Libellé seulement si le trou est assez large pour l'écrire sans chevauchement.
    const showLabel = (b - a) / (end - start) >= 0.2;
    areas.push([
      {
        xAxis: a,
        itemStyle: { color: hatch(t.gapHatch, 6, 1), opacity: 0.55 },
        label: {
          show: showLabel,
          formatter: "Rien de publié",
          color: t.subtle,
          fontSize: 12,
          position: "insideTop",
        },
      },
      { xAxis: b },
    ]);
  }
  if (input.stale && fold !== null && now > fold) {
    areas.push([
      {
        xAxis: fold,
        itemStyle: { color: hatch(t.staleLine, 6, 1), opacity: 0.7 },
        label: {
          show: true,
          formatter: "Rien depuis " + duration((now - fold) / MINUTE),
          color: t.text,
          fontSize: 12,
          position: "insideTop",
        },
      },
      { xAxis: Math.min(now, end) },
    ]);
  }

  const lines: unknown[] = [];
  if (fold !== null) {
    lines.push({
      xAxis: fold,
      lineStyle: { color: t.obs, width: 1, type: "solid" },
      label: {
        show: true,
        formatter: "Dernier chiffre, " + clock(fold, zone),
        position: "end",
        align: "right",
        padding: [0, 6, 0, 0],
        distance: 2,
        color: t.muted,
        fontFamily: FONT_SANS,
        fontSize: 12,
      },
    });
  }
  if (occupancy) {
    lines.push({
      yAxis: 100,
      lineStyle: { color: t.muted, width: 1, type: [2, 3] },
      label: { show: false },
    });
  }

  const step = tickStep(end - start);
  const ticks = localTicks(start, end, step, zone);
  const lames = forecasts.map((f) => [
    Date.parse(f.target_at),
    f.q10,
    f.point,
    f.q90,
    f.status === "abstained" ? 1 : 0,
  ]);

  const tooltipHtml = (axisValue: number): string => {
    const near = [...byTime.entries()].reduce<[number, Point] | null>(
      (best, entry) =>
        Math.abs(entry[0] - axisValue) <= 40 * MINUTE &&
        (!best || Math.abs(entry[0] - axisValue) < Math.abs(best[0] - axisValue))
          ? entry
          : best,
      null,
    );
    const parts: string[] = [`<strong>${escape(input.label)}</strong>`];
    if (near) {
      const [at, p] = near;
      parts.push(escape(moment(at, zone)));
      parts.push(
        `<span class="tt-value">${escape(p.value === null ? "Publié sans chiffre" : valueText(metric, p.value))}</span>` +
          (p.revision > 1 ? ", corrigé depuis" : ""),
      );
    } else {
      parts.push(escape(moment(axisValue, zone)));
      parts.push(axisValue > (fold ?? now) ? "Pas encore publié" : "Rien de publié à cette heure");
    }
    for (const f of forecasts) {
      const target = Date.parse(f.target_at);
      if (Math.abs(target - axisValue) > 35 * MINUTE) continue;
      const interval = f.q10 !== null && f.q90 !== null ? ` (de ${num(f.q10, 0)} à ${num(f.q90, 0)})` : "";
      parts.push(
        f.status === "abstained"
          ? `Pas de prévision${f.abstention_reason ? " : " + escape(abstentionText(f.abstention_reason)!) : ""}`
          : `Prévu vers ${clock(target, zone)} : ${num(f.point, 0)}${interval}`,
      );
    }
    return parts.join("<br/>");
  };

  return {
    animation: input.motion,
    animationDuration: 0,
    animationDurationUpdate: input.motion ? 600 : 0,
    animationEasingUpdate: "cubicOut",
    backgroundColor: "transparent",
    aria: { enabled: false },
    textStyle: { fontFamily: FONT_SANS, color: t.muted },
    grid: { left: 44, right: 14, top: 28, bottom: 30 },
    tooltip: {
      trigger: "axis",
      confine: true,
      renderMode: "html",
      backgroundColor: t.surface,
      borderColor: t.border,
      textStyle: { color: t.text, fontFamily: FONT_SANS, fontSize: 13 },
      axisPointer: { type: "line", lineStyle: { color: t.subtle, type: "dashed" }, snap: false },
      formatter: (params: unknown) => {
        const list = Array.isArray(params) ? params : [params];
        const value = Number((list[0] as { axisValue?: number })?.axisValue);
        return tooltipHtml(Number.isFinite(value) ? value : now);
      },
    },
    xAxis: {
      type: "time",
      min: start,
      max: end,
      axisLine: { lineStyle: { color: t.grid } },
      axisTick: { show: true, customValues: ticks, lineStyle: { color: t.grid } },
      splitLine: { show: false },
      axisLabel: {
        customValues: ticks,
        color: t.axis,
        fontFamily: FONT_SANS,
        fontSize: 12,
        hideOverlap: true,
        formatter: (value: number) => (step >= 24 ? dayLabel(value, zone) : hourLabel(value, zone)),
      },
    },
    yAxis: {
      type: "value",
      min: 0,
      ...axisSteps(input.yMax, 5),
      splitLine: { show: true, lineStyle: { color: t.grid } },
      axisLabel: {
        color: t.axis,
        fontFamily: FONT_SANS,
        fontSize: 12,
        formatter: (v: number) => (occupancy ? num(v, 0) + " %" : num(v, 0)),
      },
    },
    series: [
      {
        id: "observe",
        name: "Observé",
        type: "line",
        data: series,
        connectNulls: false,
        showSymbol: series.length <= 24,
        symbol: "circle",
        symbolSize: 5,
        itemStyle: { color: t.obs },
        lineStyle: { color: t.obs, width: 2 },
        emphasis: { disabled: true },
        z: 4,
        markArea: { silent: true, data: areas as never },
        markLine: { silent: true, symbol: "none", data: lines as never },
      },
      {
        id: "dernier",
        name: "Dernier chiffre",
        type: "scatter",
        data: last ? [[Date.parse(last.observed_at), last.value]] : [],
        symbolSize: 8,
        itemStyle: { color: t.obs, borderColor: t.surface, borderWidth: 2 },
        z: 6,
        silent: true,
      },
      {
        id: "vide",
        name: "Publié sans chiffre",
        type: "scatter",
        data: empties,
        symbol: "emptyCircle",
        symbolSize: 7,
        itemStyle: { color: t.subtle },
        z: 5,
        silent: true,
      },
      {
        id: "lames",
        name: "Prévision",
        type: "custom",
        data: lames,
        renderItem: lameRender(t),
        encode: { x: 0, y: [1, 2, 3] },
        clip: false,
        z: 7,
      },
    ],
  } as EChartsOption;
}

/** Description déterministe d'une trace, pour le <figcaption> (le canevas est aria-hidden). */
export function describeTrace(
  label: string,
  metric: Metric,
  points: Point[],
  zone: string,
  windowLabel: string,
  sealed: number | null,
): string {
  const rows = latestRevisions(points);
  const values = rows.map((p) => p.value).filter((v): v is number => v !== null);
  const last = [...rows].reverse().find((p) => p.value !== null);
  const gaps = gapAreas(rows.map((p) => Date.parse(p.observed_at)));
  const what = metrics[metric].label.toLocaleLowerCase("fr-CA");
  if (!values.length) return `${label}, ${what}, ${windowLabel} : aucun chiffre publié.`;
  const fmt = (v: number) => (metric === "occupancy_pct" ? pct(v, 0) : num(v, 0));
  const gapText = gaps.length
    ? `${gaps.length} période${gaps.length > 1 ? "s" : ""} sans chiffre publié` +
      ` (${gaps
        .slice(0, 3)
        .map(([a, b]) => `${clock(a, zone)} à ${clock(b, zone)}`)
        .join(", ")}${gaps.length > 3 ? ", ..." : ""})`
    : "aucune période sans chiffre";
  const empty = rows.length - values.length;
  const emptyText = empty
    ? `${empty} relevé${empty > 1 ? "s" : ""} publié${empty > 1 ? "s" : ""} sans chiffre (rond${empty > 1 ? "s" : ""} vide${empty > 1 ? "s" : ""} au bas de la courbe, ce ne sont pas des zéros)`
    : "";
  const sealedText = sealed ? `${sealed} prévision${sealed > 1 ? "s" : ""} en cours` : sealed === 0 ? "aucune prévision en cours" : "";
  const facts = [
    `minimum ${fmt(Math.min(...values))}, maximum ${fmt(Math.max(...values))}, ` +
      `dernier relevé ${last ? fmt(last.value as number) + " à " + clock(last.observed_at, zone) : ABSENT}`,
    gapText,
    emptyText,
    sealedText,
  ].filter(Boolean);
  return `${label}, ${what}, ${windowLabel} : ${facts.join(" ; ")}.`;
}
