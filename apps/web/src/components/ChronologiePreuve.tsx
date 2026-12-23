import { CircleCheck, CircleX, CircleDashed } from "lucide-react";
import type { Proof } from "../data";
import { ABSENT, clock, dayLabel, duration, isoUtc } from "../lib/format";
import { latestVerified, timelineChecks, type Outcome } from "../lib/proof";

interface Moment {
  key: string;
  label: string;
  at: string | null;
  fold?: boolean;
  later?: boolean;
}

/** Chronologie : known_at <= cutoff_at <= generated_at < target_at, puis publication et évaluation. */
export function ChronologiePreuve({ proof, zone, outcome }: { proof: Proof; zone: string; outcome: Outcome }) {
  const f = proof.forecast;
  const verified = latestVerified(proof.evaluations);
  const moments: Moment[] = [
    { key: "known", label: "Dernier chiffre connu", at: proof.features.latest_known_at },
    { key: "cutoff", label: "Données figées", at: f.cutoff_at },
    { key: "generated", label: "Prévision enregistrée", at: f.generated_at },
    { key: "target", label: "Heure visée", at: f.target_at, fold: true },
    { key: "published", label: "Chiffre réel publié", at: verified?.known_at ?? null, later: true },
    { key: "matched", label: "Comparée", at: verified?.matched_at ?? null, later: true },
  ];
  const checks = timelineChecks(proof);
  const broken = checks.some((c) => c.ok === false);
  const lead = (Date.parse(f.target_at) - Date.parse(f.generated_at)) / 60_000;
  return (
    <div className="chrono">
      {broken && (
        <p className="alerte-cuivre" role="alert">
          Incohérence d'horodatage : à signaler. Un contrôle d'ordre a échoué dans le navigateur.
        </p>
      )}
      <ol className="chrono-axe">
        {moments.map((m) => (
          <li key={m.key} data-fold={m.fold ? "" : undefined} data-absent={m.at ? undefined : ""}>
            <span className="chrono-point" aria-hidden />
            <span className="chrono-label">{m.label}</span>
            {m.at ? (
              <time dateTime={m.at} title={isoUtc(m.at)}>
                {dayLabel(m.at, zone)} {clock(m.at, zone)}
              </time>
            ) : (
              <span className="muted">{m.later ? outcome.step : ABSENT}</span>
            )}
          </li>
        ))}
      </ol>
      <ul className="controles">
        <li>
          <CircleCheck aria-hidden size={16} /> Prévision faite {duration(lead)} avant l'heure visée
        </li>
        {checks.map((c) => (
          <li key={c.key} data-ok={c.ok === null ? "na" : String(c.ok)}>
            {c.ok === null ? (
              <CircleDashed aria-hidden size={16} />
            ) : c.ok ? (
              <CircleCheck aria-hidden size={16} />
            ) : (
              <CircleX aria-hidden size={16} />
            )}{" "}
            {c.label}
            {c.ok === null ? " : non applicable" + (outcome.tone === "scellee" ? " avant la publication du chiffre réel" : "") : ""}
          </li>
        ))}
      </ul>
    </div>
  );
}
