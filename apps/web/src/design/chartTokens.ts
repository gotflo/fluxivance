// Valeurs identiques aux tokens CSS : le canevas d'ECharts ne lit pas les variables CSS.
export type Mode = "light" | "dark";

export const chartTokens = {
  light: {
    text: "#102C3C", muted: "#4A6170", subtle: "#5E7381", grid: "#E3E9EE", axis: "#5E7381",
    surface: "#FFFFFF", sealed: "#EEF8F6", obs: "#102C3C", fc: "#0B7F6D", fcBand: "#CFF5ED",
    fcHatch: "#2E9E89", gapHatch: "#7E909C", typical: "#E3E9EE", staleLine: "#E0A64B",
    outside: "#A3401C", abstain: "#545A84", border: "#D5DEE5", brand: "#0B7F6D",
    sites: ["#2A5DB0", "#9C5A12", "#C0306A", "#6B4E2E", "#6A5A8E"],
  },
  dark: {
    text: "#E9F1F3", muted: "#A7BAC3", subtle: "#8BA0AB", grid: "#1B3442", axis: "#8BA0AB",
    surface: "#0F2230", sealed: "#0E2A2F", obs: "#E9F1F3", fc: "#53DAC0", fcBand: "#1E4A50",
    fcHatch: "#3FB8A1", gapHatch: "#5E7A88", typical: "#16303D", staleLine: "#B9822F",
    outside: "#F28C64", abstain: "#AEB2E3", border: "#22404F", brand: "#53DAC0",
    sites: ["#86A9F2", "#D9A05B", "#F27FAE", "#C9AE8F", "#B7A6E8"],
  },
} as const;

export type ChartTokens = (typeof chartTokens)[Mode];

/** Forme obligatoire de chaque site, dans l'ordre géographique (d'ouest en est). */
export const siteSymbols = ["circle", "rect", "triangle", "diamond", "pin"] as const;
export const siteGlyphs = ["●", "■", "▲", "◆", "⬟"] as const;

export const FONT_SANS = "'Poppins', 'Segoe UI', system-ui, sans-serif";
export const FONT_MONO = "'Geist Mono Variable', 'Cascadia Mono', ui-monospace, Consolas, monospace";
