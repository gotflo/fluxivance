// Profil horaire descriptif : médiane et plage P25 à P75 par heure locale. Ce n'est pas une prévision.
import type { EChartsOption } from "echarts";
import type { Metric } from "../data";
import { FONT_MONO, FONT_SANS, type ChartTokens } from "../design/chartTokens";
import { num, pct } from "../lib/format";
import { middleHalf, type ProfileHour } from "../lib/stats";

export function profileOption(
  profile: ProfileHour[],
  metric: Metric,
  t: ChartTokens,
  yMax: number,
  label: string,
  compact = false,
): EChartsOption {
  const hours = profile.map((p) => String(p.hour).padStart(2, "0") + " h");
  const fmt = (v: number | null) => (metric === "occupancy_pct" ? pct(v, 0) : num(v, 0));
  return {
    animation: false,
    backgroundColor: "transparent",
    aria: { enabled: false },
    textStyle: { fontFamily: FONT_SANS, color: t.muted },
    grid: compact ? { left: 36, right: 8, top: 10, bottom: 22 } : { left: 44, right: 12, top: 16, bottom: 40 },
    tooltip: {
      trigger: "axis",
      confine: true,
      backgroundColor: t.surface,
      borderColor: t.border,
      textStyle: { color: t.text, fontFamily: FONT_SANS, fontSize: 13 },
      formatter: (params: unknown) => {
        const list = Array.isArray(params) ? params : [params];
        const index = (list[0] as { dataIndex: number }).dataIndex;
        const p = profile[index];
        const half = middleHalf(p);
        return half
          ? `<strong>${label}, ${hours[index]}</strong><br/>Valeur du milieu : ${fmt(p.median)}<br/>Un jour sur deux entre ${fmt(half[0])} et ${fmt(half[1])}<br/>Sur ${p.n} jours`
          : `<strong>${label}, ${hours[index]}</strong><br/>Aucun relevé`;
      },
    },
    xAxis: {
      type: "category",
      data: hours,
      boundaryGap: false,
      axisLine: { lineStyle: { color: t.grid } },
      axisTick: { show: false },
      axisLabel: {
        color: t.axis,
        fontFamily: FONT_MONO,
        fontSize: compact ? 11 : 12,
        interval: compact ? 5 : 2,
      },
    },
    yAxis: {
      type: "value",
      min: 0,
      max: yMax,
      splitNumber: compact ? 1 : 4,
      interval: compact ? yMax : undefined,
      splitLine: { show: !compact, lineStyle: { color: t.grid } },
      axisLabel: { color: t.axis, fontFamily: FONT_MONO, fontSize: compact ? 11 : 12 },
    },
    series: [
      {
        id: "bas",
        type: "line",
        stack: "plage",
        data: profile.map((p) => p.p25),
        lineStyle: { opacity: 0 },
        symbol: "none",
        silent: true,
        connectNulls: false,
      },
      {
        id: "plage",
        name: "Un jour sur deux",
        type: "line",
        stack: "plage",
        data: profile.map((p) => (p.p25 === null || p.p75 === null ? null : p.p75 - p.p25)),
        lineStyle: { opacity: 0 },
        areaStyle: { color: t.typical, opacity: 1 },
        symbol: "none",
        silent: true,
        connectNulls: false,
      },
      {
        id: "mediane",
        name: "Médiane",
        type: "line",
        data: profile.map((p) => p.median),
        lineStyle: { color: t.obs, width: 2 },
        itemStyle: { color: t.obs },
        symbol: "circle",
        symbolSize: 4,
        showSymbol: !compact,
        connectNulls: false,
      },
    ],
  } as EChartsOption;
}
