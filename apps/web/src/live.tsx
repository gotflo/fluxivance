import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { request, type Engine } from "./data";

/**
 * Pouls partagé de la plateforme : une lecture de /engine toutes les 30 s (onglet visible).
 * `beat` augmente quand un nouveau relevé entre dans l'archive : les vues l'ajoutent à leurs clés
 * de lecture et se mettent à jour d'elles-mêmes, sans recharger la page.
 */
interface Live {
  engine: Engine | null;
  error?: string;
  beat: number;
  readAt?: number;
  refresh: () => void;
}

const LiveContext = createContext<Live>({ engine: null, beat: 0, refresh: () => undefined });
const PERIOD_MS = 30_000;

export function LiveProvider({ children, onArrival }: { children: ReactNode; onArrival?: (engine: Engine) => void }) {
  const [state, setState] = useState<Omit<Live, "refresh">>({ engine: null, beat: 0 });
  const lastObserved = useRef<string | null | undefined>(undefined);
  const arrival = useRef(onArrival);
  arrival.current = onArrival;
  const inflight = useRef<AbortController | null>(null);

  const read = useCallback(() => {
    inflight.current?.abort();
    const controller = new AbortController();
    inflight.current = controller;
    request<Engine>("/engine", {}, { signal: controller.signal })
      .then((engine) => {
        const observed = engine.archive.last_observed_at;
        const isNew = lastObserved.current !== undefined && observed !== lastObserved.current;
        lastObserved.current = observed;
        setState((prior) => ({ engine, beat: prior.beat + (isNew ? 1 : 0), readAt: Date.now() }));
        if (isNew) arrival.current?.(engine);
      })
      .catch((e: unknown) => {
        if (controller.signal.aborted) return;
        setState((prior) => ({ ...prior, error: e instanceof Error ? e.message : "Lecture impossible." }));
      });
  }, []);

  useEffect(() => {
    read();
    const id = window.setInterval(() => {
      if (document.visibilityState === "visible") read();
    }, PERIOD_MS);
    const wake = () => {
      if (document.visibilityState === "visible") read();
    };
    document.addEventListener("visibilitychange", wake);
    return () => {
      window.clearInterval(id);
      document.removeEventListener("visibilitychange", wake);
      inflight.current?.abort();
    };
  }, [read]);

  return <LiveContext.Provider value={{ ...state, refresh: read }}>{children}</LiveContext.Provider>;
}

export function useLive(): Live {
  return useContext(LiveContext);
}

/* ---------- Notifications discrètes ---------- */

export interface Toast {
  id: number;
  title: string;
  detail?: string;
}

export function useToasts() {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const next = useRef(1);
  const push = useCallback((title: string, detail?: string) => {
    const id = next.current++;
    setToasts((list) => [...list.slice(-2), { id, title, detail }]);
    window.setTimeout(() => setToasts((list) => list.filter((t) => t.id !== id)), 6500);
  }, []);
  const dismiss = useCallback((id: number) => setToasts((list) => list.filter((t) => t.id !== id)), []);
  return { toasts, push, dismiss };
}

export function Toasts({ toasts, dismiss }: { toasts: Toast[]; dismiss: (id: number) => void }) {
  return (
    <div className="toasts" role="status" aria-live="polite">
      {toasts.map((t) => (
        <div key={t.id} className="toast">
          <span className="toast-dot" aria-hidden />
          <div>
            <p className="toast-title">{t.title}</p>
            {t.detail ? <p className="toast-detail">{t.detail}</p> : null}
          </div>
          <button type="button" className="toast-close" onClick={() => dismiss(t.id)} aria-label="Fermer la notification">
            ×
          </button>
        </div>
      ))}
    </div>
  );
}
