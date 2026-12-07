import { useSyncExternalStore } from "react";
import { chartTokens, type ChartTokens, type Mode } from "./chartTokens";

const KEY = "fx-theme";
const listeners = new Set<() => void>();

function stored(): string | null {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

function currentMode(): Mode {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

function apply(mode: Mode, persist: boolean) {
  document.documentElement.dataset.theme = mode;
  if (persist) {
    try {
      localStorage.setItem(KEY, mode);
    } catch {
      /* stockage refusé : le choix vaut pour la session */
    }
  }
  listeners.forEach((listener) => listener());
}

function subscribeTheme(listener: () => void) {
  listeners.add(listener);
  const media = matchMedia("(prefers-color-scheme: dark)");
  // La préférence système s'applique tant que la personne n'a rien choisi.
  const follow = () => {
    if (!stored()) apply(media.matches ? "dark" : "light", false);
  };
  media.addEventListener("change", follow);
  return () => {
    listeners.delete(listener);
    media.removeEventListener("change", follow);
  };
}

export function useTheme(): [Mode, (mode: Mode) => void] {
  const mode = useSyncExternalStore(subscribeTheme, currentMode, () => "light" as Mode);
  return [mode, (next: Mode) => apply(next, true)];
}

export function useChartTokens(): ChartTokens {
  const [mode] = useTheme();
  return chartTokens[mode];
}

const motionQuery = "(prefers-reduced-motion: reduce)";

function subscribeMotion(listener: () => void) {
  const media = matchMedia(motionQuery);
  media.addEventListener("change", listener);
  return () => media.removeEventListener("change", listener);
}

export function useReducedMotion(): boolean {
  return useSyncExternalStore(
    subscribeMotion,
    () => matchMedia(motionQuery).matches,
    () => true,
  );
}
