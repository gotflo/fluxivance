import { useEffect, useRef, useState } from "react";
import { useLive } from "./live";

export interface Resource<T> {
  data: T | null;
  /** Première lecture de cette clé en cours, sans donnée à afficher. */
  loading: boolean;
  /** Relecture périodique en cours : la donnée précédente reste affichée (stale-while-revalidate). */
  refreshing: boolean;
  error?: string;
  /** Instant de la dernière lecture réussie (ms). */
  readAt?: number;
  /** Instant de la dernière tentative échouée (ms). */
  failedAt?: number;
}

interface State<T> extends Resource<T> {
  key: string | null;
}

interface Options {
  /** Relecture périodique, en millisecondes ; suspendue quand l'onglet est caché. */
  refreshMs?: number;
}

/**
 * Lecture d'une ressource identifiée par une clé qui décrit toutes les entrées de la requête.
 * Une relecture de la même clé garde la donnée affichée ; une autre clé ne montre jamais la donnée
 * d'une vue différente (un autre site ou un autre indicateur). Un nouveau relevé relance toutes les lectures, sans
 * vider la page.
 */
export function useResource<T>(
  key: string | null,
  load: (signal: AbortSignal) => Promise<T>,
  options: Options = {},
): Resource<T> {
  const [state, setState] = useState<State<T>>({ key: null, data: null, loading: false, refreshing: false });
  const loader = useRef(load);
  loader.current = load;
  const [tick, setTick] = useState(0);
  const { beat } = useLive();

  useEffect(() => {
    if (key === null || beat === null) return;
    const controller = new AbortController();
    setState((prior) =>
      prior.key === key ? { ...prior, refreshing: true } : { key, data: null, loading: true, refreshing: false },
    );
    loader
      .current(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted)
          setState({ key, data, loading: false, refreshing: false, readAt: Date.now() });
      })
      .catch((e: unknown) => {
        if (controller.signal.aborted) return;
        setState((prior) => ({
          ...(prior.key === key ? prior : { key, data: null }),
          loading: false,
          refreshing: false,
          error: e instanceof Error ? e.message : "Le service est indisponible.",
          failedAt: Date.now(),
        }));
      });
    return () => controller.abort();
  }, [key, tick, beat]);

  useEffect(() => {
    if (!options.refreshMs || key === null) return;
    const id = window.setInterval(() => {
      if (document.visibilityState === "visible") setTick((n) => n + 1);
    }, options.refreshMs);
    return () => window.clearInterval(id);
  }, [options.refreshMs, key]);

  if (key === null) return { data: null, loading: false, refreshing: false };
  if (state.key !== key) return { data: null, loading: true, refreshing: false };
  return state;
}

/** Horloge périodique, pour les âges et comptes à rebours (sans animation). */
export function useNow(stepMs = 30_000): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), stepMs);
    return () => window.clearInterval(id);
  }, [stepMs]);
  return now;
}
