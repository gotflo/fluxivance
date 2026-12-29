// Option ECharts d'une trace temporelle « Pli cacheté » : observé, pli, trous, péremption, zone scellée, lames.
import type {
  CustomSeriesRenderItemAPI,
  CustomSeriesRenderItemParams,
  CustomSeriesRenderItemReturn,
  EChartsOption,
} from "echarts";
import { abstentionText, chartPoints, latestRevisions, metrics, type ForecastBrief, type Metric, type Point } from "../data";
import { FONT_MONO, FONT_SANS, type ChartTokens } from "../design/chartTokens";
import { ABSENT, clock, dayLabel, duration, hourLabel, num, pct, utcClock, zoneAbbr } from "../lib/format";
import { hatch } from "./patterns";
import { HOUR, MINUTE, gapAreas, localTicks, tickStep } from "./time";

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
  compact?: boolean;
  synthetic?: boolean;
  motion: boolean;
  label: string;
}

const escape = (s: string) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);

export function valueText(metric: Metric, value: number | null | undefined): string {
  if (value === null || value === undefined) return "Aucune valeur publiée";
  return metric === "occupancy_pct" ? pct(value) : num(value, 0) + " " + metrics[metric].unit;
}

/** Instant local et UTC, pour les infobulles. */
export function bothClocks(t: number, zone: string): string {
  return `${dayLabel(t, zone)} ${clock(t, zone)} ${zoneAbbr(t, zone)} (${utcClock(t)})`;
}

function lameRender(t: ChartTokens, compact: boolean, crowded: boolean) {
  return (_params: CustomSeriesRenderItemParams, api: CustomSeriesRenderItemAPI): CustomSeriesRenderItemReturn => {
    const x = Number(api.value(0));
    const lo = api.value(1);
    const mid = api.value(2);
    const hi = api.value(3);
    const h = api.value(4);
    const abstained = api.value(6) === 1;
    const unsealed = api.value(7) === 1;
    const [cx, yBase] = api.coord([x, 0]);
    const hourPx = (api.size?.([HOUR, 0]) as number[])[0];
    const w = Math.max(8, Math.min(compact ? 16 : 24, hourPx * 0.6));
    const label = {
      type: "text" as const,
      style: {
        // Étiquettes qui se chevaucheraient (deux jours de prévisions passées, écran étroit) : l'infobulle les donne.
        text: (unsealed && crowded) || (hourPx < 18 && Number(h) < 6) ? "" : `+${h} h`,
        x: cx,
        y: yBase + 4,
        align: "center" as const,
        verticalAlign: "top" as const,
        fill: t.muted,
        font: `500 ${compact ? 11 : 12}px ${FONT_MONO}`,
      },
    };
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
          ...(compact ? [] : [label]),
        ],
      };
    }
    const yMid = api.coord([x, mid])[1];
    const children: CustomSeriesRenderItemReturn[] = [];
    if (typeof lo === "number" && typeof hi === "number" && Number.isFinite(lo) && Number.isFinite(hi)) {
      const yHi = api.coord([x, hi])[1];
      const yLo = api.coord([x, lo])[1];
      children.push({
        type: "rect",
        shape: { x: cx - w / 2, y: yHi, width: w, height: Math.max(2, yLo - yHi) },
        style: { fill: hatch(t.fcHatch, 6, 1, t.fcBand), stroke: t.fc, lineWidth: 1, opacity: unsealed ? 0.35 : 1 },
      });
    }
    children.push({
      type: "line",
      shape: { x1: cx - w / 2 - 3, y1: yMid, x2: cx + w / 2 + 3, y2: yMid },
      style: { stroke: t.fc, lineWidth: 2, lineDash: [4, 3], opacity: unsealed ? 0.5 : 1 },
    });
    children.push({
      type: "polygon",
      shape: { points: [[cx, yMid - 4], [cx + 4, yMid], [cx, yMid + 4], [cx - 4, yMid]] },
      style: { fill: t.surface, stroke: t.fc, lineWidth: 1.5 },
    });
    if (!compact) children.push(label);
    return { type: "group", children } as CustomSeriesRenderItemReturn;
  };
}

function agrafeRender(t: ChartTokens) {
  return (_params: CustomSeriesRenderItemParams, api: CustomSeriesRenderItemAPI): CustomSeriesRenderItemReturn => {
    const x = Number(api.value(0));
    const [cx, yPred] = api.coord([x, Number(api.value(1))]);
    const yObs = api.coord([x, Number(api.value(2))])[1];
    return {
      type: "group",
      children: [
        { type: "line", shape: { x1: cx, y1: yPred, x2: cx, y2: yObs }, style: { stroke: t.muted, lineWidth: 1 } },
        { type: "line", shape: { x1: cx - 3, y1: yPred, x2: cx + 3, y2: yPred }, style: { stroke: t.muted, lineWidth: 1 } },
      ],
    };
  };
}

export function traceOption(input: TraceInput): EChartsOption {
  const { t, metric, zone, start, end, now, fold, compact = false } = input;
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
        label: { show: !compact, formatter: "Avant l'archive", color: t.subtle, fontSize: 12, position: "insideTop" },
      },
      { xAxis: before },
    ]);
  }
  // Début de fenêtre sans relevé alors que l'archive existait : c'est un trou de collecte.
  const leading: [number, number][] =
    first !== null && first - (before ?? start) > 90 * MINUTE ? [[before ?? start, first]] : [];
  for (const [a, b] of [...leading, ...gapAreas(times)]) {
    // Libellé seulement si le trou est assez large pour l'écrire sans chevauchement
    // (en piste compacte, seulement s'il occupe au moins le tiers de la fenêtre).
    const share = (b - a) / (end - start);
    const showLabel = compact ? share >= 0.33 : share >= 0.1;
    areas.push([
      {
        xAxis: a,
        itemStyle: { color: hatch(t.gapHatch, 6, 1), opacity: 0.55 },
        label: {
          show: showLabel,
          formatter: "Aucun relevé",
          color: t.subtle,
          fontSize: compact ? 11 : 12,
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
          show: !compact,
          formatter: "Sans nouveau relevé depuis " + duration((now - fold) / MINUTE),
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
        show: !compact,
        formatter: "Dernier relevé, " + clock(fold, zone),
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
      label: { show: true, formatter: "100 %", position: "insideStartTop", color: t.muted, fontSize: 11 },
    });
  }

  const step = tickStep(end - start);
  const ticks = localTicks(start, end, step, zone);
  const lames = forecasts.map((f) => [
    Date.parse(f.target_at),
    f.q10,
    f.point,
    f.q90,
    f.horizon_h,
    f.id,
    f.status === "abstained" ? 1 : 0,
    f.actual !== null ? 1 : 0,
  ]);
  const issues = forecasts.filter((f) => f.actual !== null && f.point !== null);

  const tooltipHtml = (axisValue: number): string => {
    const near = [...byTime.entries()].reduce<[number, Point] | null>(
      (best, entry) =>
        Math.abs(entry[0] - axisValue) <= 40 * MINUTE &&
        (!best || Math.abs(entry[0] - axisValue) < Math.abs(best[0] - axisValue))
          ? entry
          : best,
      null,
    );
    const head = input.synthetic ? "Synthétique, " : "";
    const parts: string[] = [`<strong>${escape(head + input.label)}</strong>`];
    if (near) {
      const [at, p] = near;
      parts.push(escape(bothClocks(at, zone)));
      parts.push(
        `<span class="tt-value">${escape(p.value === null ? "Publié sans chiffre" : valueText(metric, p.value))}</span>` +
          (p.revision > 1 ? ", corrigé depuis" : ""),
      );
    } else {
      parts.push(escape(bothClocks(axisValue, zone)));
      parts.push(axisValue > (fold ?? now) ? "Pas encore publié" : "Rien de publié à cette heure");
    }
    for (const f of forecasts) {
      const target = Date.parse(f.target_at);
      if (Math.abs(target - axisValue) > 35 * MINUTE) continue;
      const interval = f.q10 !== null && f.q90 !== null ? ` (de ${num(f.q10, 0)} à ${num(f.q90, 0)})` : "";
      parts.push(
        f.status === "abstained"
          ? `+${f.horizon_h} h, pas de prévision${f.abstention_reason ? " : " + escape(abstentionText(f.abstention_reason)!) : ""}`
          : `+${f.horizon_h} h, prévu ${num(f.point, 0)}${interval}` +
              (f.actual !== null ? `, réel ${num(f.actual, 0)}` : ""),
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
    grid: compact
      ? { left: 36, right: 10, top: 10, bottom: 22 }
      : { left: 48, right: 18, top: 28, bottom: 30 },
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
        fontFamily: FONT_MONO,
        fontSize: compact ? 11 : 12,
        hideOverlap: true,
        formatter: (value: number) => (step >= 24 ? dayLabel(value, zone) : hourLabel(value, zone)),
      },
    },
    yAxis: {
      type: "value",
      min: 0,
      max: input.yMax,
      interval: compact ? input.yMax : undefined,
      splitNumber: compact ? 1 : 4,
      splitLine: { show: !compact, lineStyle: { color: t.grid } },
      axisLabel: {
        color: t.axis,
        fontFamily: FONT_MONO,
        fontSize: compact ? 11 : 12,
        formatter: (v: number) => (occupancy ? num(v, 0) + " %" : num(v, 0)),
      },
    },
    graphic: input.synthetic
      ? [
          {
            type: "text",
            left: "center",
            top: "middle",
            rotation: -0.25,
            silent: true,
            style: { text: "SYNTHÉTIQUE", fill: t.text, opacity: 0.08, font: `600 ${compact ? 28 : 48}px ${FONT_SANS}` },
          },
        ]
      : [],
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
        name: "Dernier relevé",
        type: "scatter",
        data: last ? [[Date.parse(last.observed_at), last.value]] : [],
        symbolSize: 8,
        itemStyle: { color: t.obs, borderColor: t.surface, borderWidth: 2 },
        label: {
          show: !compact,
          position: "left",
          distance: 8,
          // Au-dessus du tracé : à gauche du point, une série stable passerait sur le chiffre.
          offset: [0, -11],
          formatter: () => (last ? (occupancy ? pct(last.value, 0) : num(last.value, 0)) : ""),
          color: t.text,
          fontFamily: FONT_MONO,
          fontSize: 13,
          fontWeight: 500,
        },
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
        renderItem: lameRender(t, compact, lames.length > 6),
        encode: { x: 0, y: [1, 2, 3] },
        clip: false,
        z: 7,
      },
      {
        id: "agrafes",
        name: "Écart",
        type: "custom",
        data: issues.map((f) => [Date.parse(f.target_at), f.point, f.actual]),
        renderItem: agrafeRender(t),
        encode: { x: 0, y: [1, 2] },
        silent: true,
        z: 8,
      },
      {
        id: "issues",
        name: "Chiffre réel",
        type: "scatter",
        data: issues.map((f) => ({
          value: [Date.parse(f.target_at), f.actual],
          symbol: f.covered === false ? "emptyCircle" : "circle",
          itemStyle: { color: f.covered === false ? t.outside : t.obs, borderColor: f.covered === false ? t.outside : t.surface, borderWidth: f.covered === false ? 2 : 1 },
        })),
        symbolSize: 9,
        z: 9,
        silent: true,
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
