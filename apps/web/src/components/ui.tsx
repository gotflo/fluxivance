import { useId, useRef, type KeyboardEvent, type ReactNode } from "react";
import {
  Ban,
  CircleDashed,
  CircleSlash,
  ClockExclamationPoint,
  FlaskConical,
  Hourglass,
  LockKeyhole,
  Stamp,
  TriangleExclamationPoint,
  Unplug,
  type LucideIcon,
} from "lucide-react";
import { metrics, METRICS, siteLabel, type Metric, type Site } from "../data";
import { habitText, type Habit } from "../lib/clair";
import { num } from "../lib/format";
import { replaceQuery, type Route } from "../lib/router";

/* Étiquette d'état : icône et libellé toujours, couleur en renfort */

export type TagKind =
  | "stale"
  | "nodata"
  | "unavailable"
  | "sealed"
  | "abstained"
  | "synthetic"
  | "pending"
  | "verified"
  | "missing"
  | "invalid"
  | "conflict";

const TAGS: Record<TagKind, { icon: LucideIcon; label: string; tone: string }> = {
  stale: { icon: ClockExclamationPoint, label: "Chiffres anciens", tone: "stale" },
  nodata: { icon: CircleDashed, label: "Aucun chiffre publié", tone: "pending" },
  unavailable: { icon: Unplug, label: "Lecture impossible", tone: "pending" },
  sealed: { icon: LockKeyhole, label: "Enregistrée", tone: "sealed" },
  abstained: { icon: CircleSlash, label: "Pas de prévision", tone: "abstain" },
  synthetic: { icon: FlaskConical, label: "Exemple fictif", tone: "synthetic" },
  pending: { icon: Hourglass, label: "Chiffre réel attendu", tone: "pending" },
  verified: { icon: Stamp, label: "Comparée", tone: "verified" },
  missing: { icon: CircleDashed, label: "Jamais publié", tone: "missing" },
  invalid: { icon: Ban, label: "Publié sans chiffre", tone: "stale" },
  conflict: { icon: TriangleExclamationPoint, label: "À examiner", tone: "outside" },
};

export function StatusTag({ kind, detail, label }: { kind: TagKind; detail?: ReactNode; label?: string }) {
  const tag = TAGS[kind];
  const Icon = tag.icon;
  return (
    <span className={"tag tag--" + tag.tone}>
      <Icon aria-hidden size={14} strokeWidth={2} />
      <span>
        {label ?? tag.label}
        {detail ? <>, {detail}</> : null}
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

/* Identité d'un hôpital : une forme et une couleur, dans l'ordre géographique, jamais selon ses chiffres */

const SHAPES = [
  <circle cx="6" cy="6" r="5.5" />,
  <rect x="1" y="1" width="10" height="10" />,
  <path d="M6 0.5 11.5 11H0.5Z" />,
  <path d="M6 0 12 6 6 12 0 6Z" />,
  <path d="M6 0.3 12 4.7 9.7 11.7H2.3L0 4.7Z" />,
];

export function SiteMark({ index }: { index: number }) {
  const slot = Math.min(index, SHAPES.length - 1);
  return (
    <svg className="site-mark" viewBox="0 0 12 12" style={{ fill: `var(--site-${slot + 1})` }} aria-hidden>
      {SHAPES[slot]}
    </svg>
  );
}

/* Sceau d'empreinte : glyphe déterministe, sans valeur cryptographique */

export function sealRays(sha256: string): number[] {
  return (sha256.match(/[0-9a-f]{2}/gi) ?? []).slice(0, 32).map((h) => parseInt(h, 16));
}

export function Sceau({ sha256, size = 72 }: { sha256: string; size?: number }) {
  const bytes = sealRays(sha256);
  const c = size / 2;
  const r0 = size * 0.28;
  const r1 = size * 0.46;
  return (
    <svg
      className="sceau"
      viewBox={`0 0 ${size} ${size}`}
      width={size}
      height={size}
      role="img"
      aria-label={`Sceau de l'empreinte ${sha256.slice(0, 8)}...${sha256.slice(-4)}`}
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
    </svg>
  );
}

/* Bandeau synthétique : non masquable */

export function BandeauSynthetique({ detail }: { detail?: string }) {
  return (
    <div className="bandeau-synthetique" role="note">
      <FlaskConical aria-hidden size={16} />
      <strong>EXEMPLE FICTIF (données synthétiques) : aucun résultat réel.</strong>
      {detail ? <span> {detail}</span> : null}
    </div>
  );
}

/* Dix pastilles : cadrage fréquentiel de l'intervalle 80 % */

export function DixPastilles({ q10, q90, actual }: { q10: number; q90: number; actual?: number | null }) {
  const where =
    actual === null || actual === undefined ? null : actual < q10 ? 0 : actual > q90 ? 9 : 4.5;
  const sentence =
    `Huit fois sur dix, le chiffre réel devrait tomber entre ${num(q10, 0)} et ${num(q90, 0)}` +
    (where === null
      ? "."
      : where === 4.5
        ? `. Cette fois, il y est : ${num(actual)}.`
        : `. Cette fois, il est ${where === 0 ? "au-dessous" : "au-dessus"} : ${num(actual)}.`);
  return (
    <div className="pastilles" role="img" aria-label={sentence}>
      <div className="pastilles-rangee" aria-hidden>
        {Array.from({ length: 10 }, (_, i) => (
          <i key={i} data-bord={i === 0 || i === 9 ? "" : undefined} />
        ))}
        {where !== null && <b className="pastilles-repere" style={{ left: `calc(${where} * 10% + 5%)` }} />}
      </div>
      <p>{sentence}</p>
    </div>
  );
}

/* Réglages : un choix parmi quelques-uns */

/** Les flèches du clavier passent d'un choix à l'autre, comme pour des boutons radio ordinaires. */
export function useRadioKeys<T>(values: T[], onChange: (value: T) => void) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const onKeyDown = (event: KeyboardEvent, index: number) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    const next = (index + step + values.length) % values.length;
    onChange(values[next]);
    refs.current[next]?.focus();
  };
  return { refs, onKeyDown };
}

export function Segmented<T extends string | number>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: { value: T; label: ReactNode }[];
  onChange: (value: T) => void;
}) {
  const id = useId();
  const { refs, onKeyDown } = useRadioKeys(options.map((o) => o.value), onChange);
  return (
    <div className="segmented" role="radiogroup" aria-labelledby={id}>
      <span id={id} className="visually-hidden">
        {label}
      </span>
      {options.map((o, index) => (
        <button
          key={String(o.value)}
          ref={(el) => {
            refs.current[index] = el;
          }}
          type="button"
          role="radio"
          aria-checked={o.value === value}
          tabIndex={o.value === value ? 0 : -1}
          onClick={() => onChange(o.value)}
          onKeyDown={(e) => onKeyDown(e, index)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** Le même choix de mesure sur toutes les pages ; il suit le visiteur d'une page à l'autre (« m » dans l'adresse). */
export function ChoixMesure({ route, metric }: { route: Route; metric: Metric }) {
  return (
    <Segmented
      label="Montrer"
      value={metric}
      options={METRICS.map((m) => ({ value: m, label: metrics[m].menu }))}
      onChange={(m) => replaceQuery(route, { m: m === "patients_waiting" ? null : m })}
    />
  );
}

/** Passer d'un hôpital à l'autre sans repasser par l'accueil. */
export function ChoixHopital({ sites, current, to }: { sites: Site[]; current: string; to: (id: string) => string }) {
  return (
    <nav className="segmented" aria-label="Choisir l'hôpital">
      {sites.map((s, index) => (
        <a key={s.id} href={to(s.id)} aria-current={s.id === current ? "true" : undefined}>
          <SiteMark index={index} /> {siteLabel(s)}
        </a>
      ))}
    </nav>
  );
}

/** Les parties d'une même page, sous forme de liens. */
export function Sections({ label, value, tabs }: { label: string; value: string; tabs: { value: string; label: string; href: string }[] }) {
  return (
    <nav className="segmented sections" aria-label={label}>
      {tabs.map((t) => (
        <a key={t.value} href={t.href} aria-current={t.value === value ? "page" : undefined}>
          {t.label}
        </a>
      ))}
    </nav>
  );
}

/* États de page */

/** « a-t-il » et « Peut-on » ne se coupent pas en fin de ligne. */
const whole = (title: string) =>
  title.split(/(\S+-\S+)/).map((part, i) => (i % 2 ? <span key={i} className="insecable">{part}</span> : part));

export function PageHead({ title, before, children }: { title: ReactNode; before?: ReactNode; children?: ReactNode }) {
  return (
    <header className="page-head">
      {before}
      <h1>{typeof title === "string" ? whole(title) : title}</h1>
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

/** Une lecture a échoué. `kept` : des chiffres lus plus tôt restent à l'écran. */
export function ReadError({ message, kept }: { message?: string; kept?: boolean }) {
  if (!message) return null;
  return (
    <p className="read-error" role="status">
      <Unplug aria-hidden size={16} />
      <span>
        {message} Nouvel essai dans une minute.{kept ? " En attendant, voici les derniers reçus." : ""}
      </span>
    </p>
  );
}

/** La fourchette passe à la ligne d'un bloc, sans laisser un mot seul. */
export function Habitude({ usual, metric }: { usual: Habit; metric: Metric }) {
  const [verdict, range] = habitText(usual, metric);
  return (
    <>
      {verdict} <span className="bloc-ligne">{range}</span>
    </>
  );
}

export function Skeleton({ height = 96, label = "Un instant..." }: { height?: number; label?: string }) {
  return (
    <div className="skeleton" style={{ height }} role="status">
      <span>{label}</span>
    </div>
  );
}
