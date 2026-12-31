import { useState, type KeyboardEvent } from "react";
import { request, type Collections } from "../data";
import { age, clock } from "../lib/format";
import { battementSlots, battementSummary, type Slot } from "../lib/stats";
import { isStale, MINUTE } from "../charts/time";
import { useBeat } from "../live";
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
  const beat = useBeat();
  const observed = beat || null;
  const minutes = observed ? (now - Date.parse(observed)) / MINUTE : null;
  const stale = isStale(minutes);
  return (
    <div className={"fraicheur" + (stale ? " is-stale" : "")}>
      <p role="status">
        {observed ? (
          <>
            Chiffres de <time dateTime={observed}>{clock(observed, zone)}</time>, {age(minutes)}.{" "}
            {stale ? (
              "Le ministère n'a rien publié depuis."
            ) : (
              <span className="ordi">Le ministère en publie à peu près chaque heure.</span>
            )}
          </>
        ) : (
          beat === null ? "Un instant..." : "Heure des derniers chiffres inconnue."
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
  const collections = useResource<Collections>(
    "collections",
    (signal) => request("/health/collections", { hours: "24" }, { signal }),
    { refreshMs: 60_000 },
  );
  const [focus, setFocus] = useState<number | null>(null);
  const slots = collections.data ? battementSlots(collections.data.items, collections.data.as_of) : null;
  const summary = slots ? battementSummary(slots) : null;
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
    <div>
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
              Une barre par quart d'heure, depuis 24 heures. Les hautes : un nouveau relevé reçu.
              {summary?.failed ? ` ${summary.failed} lecture${summary.failed > 1 ? "s" : ""} en échec.` : ""}
            </>
          )}
        </p>
    </div>
  );
}
