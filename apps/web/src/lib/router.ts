import { useEffect, useLayoutEffect, useRef, useState } from "react";

export type Verb =
  | "observer"
  | "comprendre"
  | "verifier"
  | "moteur"
  | "interroger"
  | "a-propos"
  | "administration"
  | "inconnue";

export interface Route {
  verb: Verb;
  /** Segments après le verbe : ["jonquiere-id"], ["preuves", "uuid"], ["sources"]... */
  parts: string[];
  query: URLSearchParams;
  path: string;
}

// Anciennes adresses du site : elles restent valides et mènent à la vue équivalente.
const LEGACY: [RegExp, string][] = [
  [/^\/sites\/?$/, "/"],
  [/^\/sites\/([^/]+)\/?$/, "/observer/$1"],
  [/^\/previsions\/?$/, "/"],
  [/^\/anticiper\/?$/, "/"],
  [/^\/validation\/?$/, "/verifier"],
  [/^\/contexte\/?$/, "/comprendre"],
  [/^\/sources\/?$/, "/verifier/sources"],
  [/^\/assistant\/?$/, "/interroger"],
];

const VERBS: Verb[] = [
  "observer",
  "comprendre",
  "verifier",
  "moteur",
  "interroger",
  "a-propos",
  "administration",
];

/** Lit une adresse « #/chemin?requête » ; retourne aussi la forme canonique après redirection. */
export function resolve(hash: string): { route: Route; canonical: string; redirected: boolean } {
  const raw = hash.replace(/^#/, "") || "/";
  const [pathPart, queryPart = ""] = raw.split("?", 2);
  let path = ("/" + pathPart).replace(/\/{2,}/g, "/");
  if (path.length > 1) path = path.replace(/\/$/, "");
  const query = new URLSearchParams(queryPart);
  let redirected = false;
  // La page Prévisions n'existe plus : ce qui est prévu se lit sur la page de chaque hôpital.
  if (path === "/anticiper" && query.get("site")) {
    path = "/observer/" + query.get("site");
    for (const old of ["site", "d", "modele"]) query.delete(old);
    redirected = true;
  }
  for (const [pattern, target] of LEGACY) {
    if (pattern.test(path)) {
      path = path.replace(pattern, target);
      redirected = true;
      break;
    }
  }
  const segments = path.split("/").filter(Boolean).map(decodeURIComponent);
  let verb: Verb = "observer";
  let parts: string[] = [];
  if (segments.length && (VERBS as string[]).includes(segments[0])) {
    verb = segments[0] as Verb;
    parts = segments.slice(1);
  } else if (segments.length) {
    verb = "inconnue";
  }
  const rest = query.toString();
  const canonical = "#" + path + (rest ? "?" + rest : "");
  return { route: { verb, parts, query, path }, canonical, redirected };
}

/** Lien interne : href("/verifier/preuves", { site: "51218394" }). */
export function href(path: string, params: Record<string, string | number | undefined | null> = {}): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") query.set(key, String(value));
  }
  const encoded = path
    .split("/")
    .map((s) => (s ? encodeURIComponent(s) : s))
    .join("/");
  const q = query.toString();
  return "#" + encoded + (q ? "?" + q : "");
}

export function navigate(path: string, params: Record<string, string | number | undefined | null> = {}) {
  window.location.hash = href(path, params).slice(1);
}

/** Met à jour la requête de la vue courante sans ajouter d'entrée d'historique. */
export function replaceQuery(route: Route, changes: Record<string, string | number | undefined | null>) {
  const query = new URLSearchParams(route.query);
  for (const [key, value] of Object.entries(changes)) {
    if (value === undefined || value === null || value === "") query.delete(key);
    else query.set(key, String(value));
  }
  const q = query.toString();
  const next = "#" + route.path + (q ? "?" + q : "");
  history.replaceState(history.state, "", next);
  window.dispatchEvent(new HashChangeEvent("hashchange"));
}

export function useRoute(): Route {
  const read = () => {
    const { route, canonical, redirected } = resolve(window.location.hash);
    if (redirected) history.replaceState(history.state, "", canonical);
    return route;
  };
  const [route, setRoute] = useState<Route>(read);
  useEffect(() => {
    const update = () => setRoute(read());
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return route;
}

/**
 * Une page neuve s'ouvre en haut ; le bouton Retour ramène là où on lisait. Le navigateur ne sait pas le faire seul :
 * les chiffres arrivent après l'affichage, et la page n'a pas encore sa hauteur.
 */
export function useScrollMemory(route: Route) {
  const places = useRef(new Map<string, number>());
  const entry = useRef("");
  const path = useRef<string | null>(null);

  useEffect(() => {
    history.scrollRestoration = "manual";
    const keep = () => places.current.set(entry.current, window.scrollY);
    window.addEventListener("scroll", keep, { passive: true });
    return () => window.removeEventListener("scroll", keep);
  }, []);

  useLayoutEffect(() => {
    const known = (history.state as { page?: string } | null)?.page;
    entry.current = known ?? crypto.randomUUID();
    if (!known) history.replaceState({ page: entry.current }, "");
    const moved = path.current !== null && path.current !== route.path;
    path.current = route.path;
    if (!moved) return;
    const target = known ? (places.current.get(known) ?? 0) : 0;
    window.scrollTo({ top: target });
    if (!target) return;
    let frame = 0;
    // La page peut encore changer de hauteur quand ses chiffres arrivent : on tient la place trois secondes.
    const until = performance.now() + 3000;
    const stop = () => {
      cancelAnimationFrame(frame);
      for (const kind of GESTURES) window.removeEventListener(kind, stop);
    };
    const again = () => {
      if (performance.now() > until) return stop();
      if (Math.abs(window.scrollY - target) > 1) window.scrollTo({ top: target });
      frame = requestAnimationFrame(again);
    };
    for (const kind of GESTURES) window.addEventListener(kind, stop, { passive: true });
    frame = requestAnimationFrame(again);
    return stop;
  }, [route]);
}

/** Dès que la personne bouge elle-même la page, on ne la ramène plus. */
const GESTURES = ["wheel", "touchstart", "keydown", "pointerdown"] as const;
