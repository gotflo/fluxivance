import { useId, useRef, type CSSProperties, type KeyboardEvent, type ReactNode } from "react";
import {
  Ban,
  BadgeCheck,
  CircleDashed,
  CircleSlash,
  ClockExclamationPoint,
  FlaskConical,
  Hourglass,
  LockKeyhole,
  Radio,
  Stamp,
  TriangleExclamationPoint,
  Unplug,
  type LucideIcon,
} from "lucide-react";
import { siteGlyphs } from "../design/chartTokens";
import { jaugeMax } from "../charts/time";
import { clock, num, pct } from "../lib/format";

/* ---------- Étiquette d'état : icône et libellé toujours, couleur en renfort ---------- */

export type TagKind =
  | "fresh"
  | "stale"
  | "nodata"
  | "unavailable"
  | "sealed"
  | "experimental"
  | "qualified"
  | "abstained"
  | "synthetic"
  | "pending"
  | "awaiting_target"
  | "verified"
  | "missing"
  | "invalid"
  | "conflict";

const TAGS: Record<TagKind, { icon: LucideIcon; label: string; tone: string }> = {
  fresh: { icon: Radio, label: "À jour", tone: "fresh" },
  stale: { icon: ClockExclamationPoint, label: "Périmé", tone: "stale" },
  nodata: { icon: CircleDashed, label: "Aucun relevé publié", tone: "pending" },
  unavailable: { icon: Unplug, label: "Lecture impossible", tone: "pending" },
  sealed: { icon: LockKeyhole, label: "Scellée", tone: "sealed" },
  experimental: { icon: FlaskConical, label: "Expérimental, non qualifié", tone: "experimental" },
  qualified: { icon: BadgeCheck, label: "Qualifié", tone: "qualified" },
  abstained: { icon: CircleSlash, label: "Abstention", tone: "abstain" },
  synthetic: { icon: FlaskConical, label: "Synthétique, démonstration logicielle", tone: "synthetic" },
  pending: { icon: Hourglass, label: "En attente du relevé", tone: "pending" },
  awaiting_target: { icon: LockKeyhole, label: "Scellée", tone: "sealed" },
  verified: { icon: Stamp, label: "Vérifiée", tone: "verified" },
  missing: { icon: CircleDashed, label: "Manquante", tone: "missing" },
  invalid: { icon: Ban, label: "Invalide", tone: "stale" },
  conflict: { icon: TriangleExclamationPoint, label: "Conflit", tone: "outside" },
};

export function StatusTag({ kind, detail, label }: { kind: TagKind; detail?: ReactNode; label?: string }) {
  const tag = TAGS[kind];
  const Icon = tag.icon;
  return (
    <span className={"tag tag--" + tag.tone}>
      <Icon aria-hidden size={14} strokeWidth={2} />
      <span>
        {label ?? tag.label}
        {detail ? <> · {detail}</> : null}
      </span>
    </span>
  );
}

export function evaluationTag(status: string): TagKind {
  return (
    {
      awaiting_target: "sealed",
      pending: "pending",
      verified: "verified",
      missing: "missing",
      invalid: "invalid",
      conflict: "conflict",
      abstained: "abstained",
    } as Record<string, TagKind>
  )[status] ?? "pending";
}

/* ---------- Identité d'un site : forme obligatoire selon l'ordre géographique ---------- */

export function SiteMark({ index, title }: { index: number; title?: string }) {
  const slot = Math.min(index, siteGlyphs.length - 1);
  return (
    <span
      className="site-mark"
      style={{ color: `var(--site-${slot + 1})` } as CSSProperties}
      aria-hidden={title ? undefined : true}
      title={title}
    >
      {siteGlyphs[slot]}
    </span>
  );
}

/* ---------- Jauge à débordement : occupation > 100 % possible, sans rouge ---------- */

export function Jauge({ value, compact = false }: { value: number | null | undefined; compact?: boolean }) {
  const max = jaugeMax(value);
  const has = typeof value === "number" && Number.isFinite(value);
  const over = has ? Math.max(0, (value as number) - 100) : 0;
  const label = has
    ? `Occupation des civières : ${pct(value)} des civières fonctionnelles` +
      (over > 0 ? `, soit ${num(over)} points au-delà de 100 %` : "")
    : "Occupation des civières : aucune valeur publiée";
  return (
    <div
      className={"jauge" + (compact ? " jauge--compact" : "") + (has ? "" : " jauge--vide")}
      style={{ "--v": has ? value : 0, "--max": max } as CSSProperties}
      role="img"
      aria-label={label}
    >
      <div className="jauge-piste">
        <span className="jauge-dans" />
        <span className="jauge-au-dela" />
        <i className="jauge-100" />
      </div>
      {!compact && (
        <div className="jauge-graduations" aria-hidden>
          <span>0</span>
          <span style={{ left: `calc(100 / ${max} * 100%)` }}>100 %</span>
          <span className="jauge-capacite" style={{ left: `calc(100 / ${max} * 100%)` }}>
            capacité fonctionnelle
          </span>
        </div>
      )}
    </div>
  );
}

/* ---------- Sceau d'empreinte : glyphe déterministe, sans valeur cryptographique ---------- */

export function sealRays(sha256: string): number[] {
  return (sha256.match(/[0-9a-f]{2}/gi) ?? []).slice(0, 32).map((h) => parseInt(h, 16));
}

export function Sceau({ sha256, size = 72, verified = false }: { sha256: string; size?: number; verified?: boolean }) {
  const bytes = sealRays(sha256);
  const c = size / 2;
  const r0 = size * 0.28;
  const r1 = size * 0.46;
  return (
    <svg
      className={"sceau" + (verified ? " sceau--verifie" : "")}
      viewBox={`0 0 ${size} ${size}`}
      width={size}
      height={size}
      role="img"
      aria-label={`Sceau de l’empreinte ${sha256.slice(0, 8)}…${sha256.slice(-4)}`}
    >
      <circle cx={c} cy={c} r={r1 + 3} fill="none" stroke="currentColor" strokeWidth={1} />
      {bytes.map((b, i) => {
        const a = (i / 32) * 2 * Math.PI - Math.PI / 2;
        const len = r0 + (r1 - r0) * (0.2 + 0.8 * (b / 255));
        return (
          <line
            key={i}
            x1={c + r0 * Math.cos(a)}
            y1={c + r0 * Math.sin(a)}
            x2={c + len * Math.cos(a)}
            y2={c + len * Math.sin(a)}
            stroke="currentColor"
            strokeWidth={1.6}
            strokeLinecap="round"
          />
        );
      })}
      <text x={c} y={c + size * 0.06} textAnchor="middle" fontFamily="DM Mono, monospace" fontSize={size * 0.17} fill="currentColor">
        {sha256.slice(0, 4)}
      </text>
    </svg>
  );
}

export function Tampon({ children, kind }: { children: ReactNode; kind: "scellee" | "verifiee" | "manquante" | "synthetique" }) {
  return <span className={"tampon tampon--" + kind}>{children}</span>;
}

/* ---------- Bandeau synthétique : non masquable ---------- */

export function BandeauSynthetique({ detail }: { detail?: string }) {
  return (
    <div className="bandeau-synthetique" role="note">
      <FlaskConical aria-hidden size={16} />
      <strong>DONNÉES SYNTHÉTIQUES : démonstration du logiciel. Aucun résultat réel.</strong>
      {detail ? <span> {detail}</span> : null}
    </div>
  );
}

/* ---------- Dix pastilles : cadrage fréquentiel de l'intervalle 80 % ---------- */

export function DixPastilles({
  q10,
  q90,
  actual,
}: {
  q10: number | null;
  q90: number | null;
  actual?: number | null;
}) {
  if (q10 === null || q90 === null) {
    return <p className="muted">Ce modèle n’émet pas d’intervalle : aucun cadrage fréquentiel à afficher.</p>;
  }
  const where =
    actual === null || actual === undefined ? null : actual < q10 ? 0 : actual > q90 ? 9 : 4.5;
  const sentence =
    `Si l’intervalle est bien calibré, 8 relevés sur 10 tombent entre ${num(q10, 0)} et ${num(q90, 0)}` +
    (where === null
      ? "."
      : where === 4.5
        ? ` ; le relevé observé (${num(actual)}) est tombé dans l’intervalle.`
        : ` ; le relevé observé (${num(actual)}) est tombé ${where === 0 ? "au-dessous" : "au-dessus"} de l’intervalle.`);
  return (
    <div className="pastilles" role="img" aria-label={sentence}>
      <div className="pastilles-rangee" aria-hidden>
        {Array.from({ length: 10 }, (_, i) => (
          <i key={i} data-bord={i === 0 || i === 9 ? "" : undefined} />
        ))}
        {where !== null && <b className="pastilles-repere" style={{ left: `calc(${where} * 10% + 5%)` }}>▼</b>}
      </div>
      <p>{sentence}</p>
    </div>
  );
}

/* ---------- Contrôles : bascule segmentée et onglets accessibles ---------- */

export function Segmented<T extends string | number>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: { value: T; label: ReactNode; disabled?: boolean; title?: string }[];
  onChange: (value: T) => void;
}) {
  const id = useId();
  return (
    <div className="segmented" role="radiogroup" aria-labelledby={id}>
      <span id={id} className="segmented-label">
        {label}
      </span>
      <div className="segmented-options">
        {options.map((o) => (
          <button
            key={String(o.value)}
            type="button"
            role="radio"
            aria-checked={o.value === value}
            disabled={o.disabled}
            title={o.title}
            onClick={() => onChange(o.value)}
          >
            {o.label}
          </button>
        ))}
      </div>
    </div>
  );
}

export function Tabs<T extends string>({
  label,
  value,
  tabs,
  onChange,
}: {
  label: string;
  value: T;
  tabs: { value: T; label: ReactNode; href?: string }[];
  onChange?: (value: T) => void;
}) {
  const refs = useRef<(HTMLElement | null)[]>([]);
  const move = (event: KeyboardEvent, index: number) => {
    const delta = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!delta) return;
    event.preventDefault();
    const next = (index + delta + tabs.length) % tabs.length;
    refs.current[next]?.focus();
  };
  return (
    <div className="tabs" role="tablist" aria-label={label}>
      {tabs.map((tab, index) =>
        tab.href ? (
          <a
            key={tab.value}
            ref={(el) => {
              refs.current[index] = el;
            }}
            role="tab"
            aria-selected={tab.value === value}
            tabIndex={tab.value === value ? 0 : -1}
            href={tab.href}
            onKeyDown={(e) => move(e, index)}
          >
            {tab.label}
          </a>
        ) : (
          <button
            key={tab.value}
            ref={(el) => {
              refs.current[index] = el;
            }}
            type="button"
            role="tab"
            aria-selected={tab.value === value}
            tabIndex={tab.value === value ? 0 : -1}
            onClick={() => onChange?.(tab.value)}
            onKeyDown={(e) => move(e, index)}
          >
            {tab.label}
          </button>
        ),
      )}
    </div>
  );
}

/* ---------- États de page ---------- */

export function PageHead({ verb, title, children }: { verb: string; title: ReactNode; children?: ReactNode }) {
  return (
    <header className="page-head">
      <p className="eyebrow">{verb}</p>
      <h1>{title}</h1>
      {children ? <div className="page-lede">{children}</div> : null}
    </header>
  );
}

export function Empty({ title, children, icon: Icon = CircleDashed }: { title: string; children?: ReactNode; icon?: LucideIcon }) {
  return (
    <div className="empty">
      <Icon aria-hidden size={20} />
      <div>
        <p className="empty-title">{title}</p>
        {children}
      </div>
    </div>
  );
}

export function ReadError({ message, at, zone }: { message?: string; at?: number; zone?: string }) {
  if (!message) return null;
  return (
    <p className="read-error" role="status">
      <Unplug aria-hidden size={14} /> Lecture impossible{at ? ` à ${clock(at, zone)}` : ""} : {message} Les dernières
      valeurs lues restent affichées et datées.
    </p>
  );
}

export function Skeleton({ height = 96, label = "Lecture des relevés…" }: { height?: number; label?: string }) {
  return (
    <div className="skeleton" style={{ height }} role="status">
      <span>{label}</span>
    </div>
  );
}
