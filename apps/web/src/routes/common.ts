import { METRICS, type Metric, type Site, type Territory } from "../data";
import type { Route } from "../lib/router";

/** Contexte transmis à chaque écran. */
export interface ViewProps {
  route: Route;
  territory: Territory;
  sites: Site[];
  zone: string;
}

/** Mesure choisie, lue dans l'adresse ; « En attente » par défaut. */
export function metricOf(route: Route): Metric {
  const asked = route.query.get("m") as Metric;
  return METRICS.includes(asked) ? asked : "patients_waiting";
}

/** La même mesure, à reporter dans un lien vers une autre page. */
export const carried = (metric: Metric) => (metric === "patients_waiting" ? null : metric);
