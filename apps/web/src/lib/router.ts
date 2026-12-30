import { useEffect, useState } from "react";

export type Verb =
  | "observer"
  | "comprendre"
  | "anticiper"
  | "verifier"
  | "moteur"
  | "interroger"
  | "a-propos"
  | "administration";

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
  [/^\/previsions\/?$/, "/anticiper"],
  [/^\/validation\/?$/, "/verifier"],
  [/^\/contexte\/?$/, "/comprendre"],
  [/^\/sources\/?$/, "/verifier/sources"],
  [/^\/assistant\/?$/, "/interroger"],
];

const VERBS: Verb[] = [
  "observer",
  "comprendre",
  "anticiper",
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
  let redirected = false;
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
    // Chemin inconnu : accueil, sans inventer de vue.
    redirected = true;
    path = "/";
  }
  const query = new URLSearchParams(queryPart);
  const canonical = "#" + path + (queryPart ? "?" + queryPart : "");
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
  history.replaceState(null, "", next);
  window.dispatchEvent(new HashChangeEvent("hashchange"));
}

export function useRoute(): Route {
  const read = () => {
    const { route, canonical, redirected } = resolve(window.location.hash);
    if (redirected) history.replaceState(null, "", canonical);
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
