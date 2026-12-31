import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { request, type Health } from "./data";

/**
 * Pouls partagé du site : une lecture de /health toutes les 30 s (onglet visible). Vaut l'heure du dernier relevé,
 * `null` avant la première lecture, chaîne vide si on ne la connaît pas. Toutes les ressources la suivent : les
 * chiffres d'une page et l'heure écrite en haut viennent ainsi du même relevé.
 */
const LiveContext = createContext<string | null>(null);
const PERIOD_MS = 30_000;

export function LiveProvider({ children }: { children: ReactNode }) {
  const [beat, setBeat] = useState<string | null>(null);
  const inflight = useRef<AbortController | null>(null);

  const read = useCallback(() => {
    inflight.current?.abort();
    const controller = new AbortController();
    inflight.current = controller;
    request<Health>("/health", {}, { signal: controller.signal })
      .then((health) => setBeat(health.latest_observed_at ?? ""))
      .catch(() => {
        if (!controller.signal.aborted) setBeat((prior) => prior ?? "");
      });
  }, []);

  useEffect(() => {
    const readIfVisible = () => {
      if (document.visibilityState === "visible") read();
    };
    read();
    const id = window.setInterval(readIfVisible, PERIOD_MS);
    document.addEventListener("visibilitychange", readIfVisible);
    return () => {
      window.clearInterval(id);
      document.removeEventListener("visibilitychange", readIfVisible);
      inflight.current?.abort();
    };
  }, [read]);

  return <LiveContext.Provider value={beat}>{children}</LiveContext.Provider>;
}

/** Heure du dernier relevé publié. */
export function useBeat(): string | null {
  return useContext(LiveContext);
}
