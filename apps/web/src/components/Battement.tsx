import { useState, type KeyboardEvent } from "react";
import { request, type Collections, type Health } from "../data";
import { age, clock, duration, zoneAbbr } from "../lib/format";
import { battementSlots, battementSummary, type Slot } from "../lib/stats";
import { isStale, MINUTE } from "../charts/time";
import { useLive } from "../live";
import { useNow, useResource } from "../useResource";

const STATES: Record<Slot["state"], string> = {
  nouveau: "nouveau relevé reçu",
  passage: "passage sans nouveauté",
  echec: "échec de lecture",
  absent: "aucun passage du collecteur",
};

/** Sous l'en-tête : l'heure des chiffres affichés, en une phrase. */
export function Fraicheur({ zone }: { zone: string }) {
  const now = useNow(30_000);
  const { beat } = useLive();
  const observed = beat || null;
  const minutes = observed ? (now - Date.parse(observed)) / MINUTE : null;
  const stale = isStale(minutes);
  return (
    <div className={"fraicheur" + (stale ? " is-stale" : "")}>
      <p>
        {observed ? (
          <>
            Chiffres de <time dateTime={observed}>{clock(observed, zone)}</time>, {age(minutes)}.{" "}
            {stale ? "Le ministère n'a rien publié depuis." : "Les prochains arrivent dans l'heure."}
          </>
        ) : (
          beat === null ? "Lecture des derniers chiffres..." : "Heure des derniers chiffres inconnue."
        )}
      </p>
    </div>
  );
}

/**
 * Journal de la collecte : 96 créneaux de 15 min (24 h). Chaque créneau est une forme ;
 * aucune pulsation, aucun point « en direct ».
 */
export function Battement({ zone }: { zone: string }) {
  const now = useNow(30_000);
  const collections = useResource<Collections>(
    "collections",
    (signal) => request("/health/collections", { hours: "24" }, { signal }),
    { refreshMs: 60_000 },
  );
  const health = useResource<Health>("health", (signal) => request("/health", {}, { signal }), {
    refreshMs: 60_000,
  });
  const [focus, setFocus] = useState<number | null>(null);
  const slots = collections.data ? battementSlots(collections.data.items, collections.data.as_of) : null;
  const summary = slots ? battementSummary(slots) : null;
  const observed = health.data?.latest_observed_at ?? null;
  const collected = health.data?.latest_collection_at ?? null;
  const observedAge = observed ? (now - Date.parse(observed)) / MINUTE : null;
  const stale = isStale(observedAge);
  const active = focus !== null && slots ? slots[focus] : null;

  const keys = (event: KeyboardEvent) => {
    if (!slots) return;
    const delta = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (event.key === "End") setFocus(slots.length - 1);
    if (event.key === "Home") setFocus(0);
    if (!delta) return;
    event.preventDefault();
    setFocus((f) => Math.max(0, Math.min(slots.length - 1, (f ?? slots.length - 1) + delta)));
  };

  return (
    <div className={"battement-bar" + (stale ? " is-stale" : "")}>
      <div className="battement-inner">
        {slots ? (
          <div
            className="battement"
            role="img"
            tabIndex={0}
            onKeyDown={keys}
            onBlur={() => setFocus(null)}
            aria-label={
              `24 h de collecte : ${summary!.runs} passages, ${summary!.fresh} créneaux avec nouveau relevé, ` +
              `${summary!.failed} échecs, ${summary!.absent} créneaux sans passage.`
            }
            onMouseLeave={() => setFocus(null)}
          >
            {slots.map((slot, i) => (
              <i
                key={slot.start}
                data-s={slot.state}
                data-focus={i === focus ? "" : undefined}
                onMouseEnter={() => setFocus(i)}
              />
            ))}
          </div>
        ) : (
          <div className="battement battement--attente" aria-hidden />
        )}
        <p className="battement-texte" aria-live="polite">
          {active ? (
            <>
              <time dateTime={new Date(active.start).toISOString()}>
                {clock(active.start, zone)} à {clock(active.start + 15 * MINUTE, zone)}
              </time>, {STATES[active.state]}
              {active.runs ? `, ${active.runs} passage${active.runs > 1 ? "s" : ""}` : ""}
            </>
          ) : (
            <>
              <span className={stale ? "battement-perime" : undefined}>
                Relevé MSSS{" "}
                {observed ? (
                  <>
                    <time dateTime={observed}>{clock(observed, zone)}</time>, {age(observedAge)}
                    {stale ? ` (seuil : ${duration(120)})` : ""}
                  </>
                ) : (
                  "non disponible"
                )}
              </span>
              <span className="battement-sep" aria-hidden />
              <span className="battement-collecte">
                Collecte{" "}
                {collected ? (
                  <>
                    <time dateTime={collected}>{clock(collected, zone)}</time> {zoneAbbr(collected, zone)}, prochaine
                    vers {clock(Date.parse(collected) + 15 * MINUTE, zone)}
                  </>
                ) : (
                  "non disponible"
                )}
              </span>
            </>
          )}
        </p>
      </div>
    </div>
  );
}
