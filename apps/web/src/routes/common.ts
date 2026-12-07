import type { Site, Territory } from "../data";
import type { Route } from "../lib/router";

/** Contexte transmis à chaque écran. */
export interface ViewProps {
  route: Route;
  territory: Territory;
  sites: Site[];
  zone: string;
}

export function siteIndex(sites: Site[], id: string): number {
  return Math.max(0, sites.findIndex((s) => s.id === id));
}
