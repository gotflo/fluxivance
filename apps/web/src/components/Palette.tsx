import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import {
  Compass,
  Cpu,
  Eye,
  FileCheck,
  Info,
  ListChecks,
  MessageSquareText,
  Moon,
  Search,
  ShieldCheck,
  Sun,
  Telescope,
  type LucideIcon,
} from "lucide-react";
import { siteLabel, type Site } from "../data";
import { navigate } from "../lib/router";
import { SiteMark } from "./ui";

interface Entry {
  id: string;
  group: string;
  label: string;
  hint?: string;
  icon?: LucideIcon;
  site?: number;
  run: () => void;
}

const fold = (text: string) =>
  text
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLocaleLowerCase("fr-CA");

/** Palette de commandes : Ctrl+K ou « / ». Pages, établissements, actions et question à l'agent. */
export function Palette({ open, onClose, sites, mode, setMode }: {
  open: boolean;
  onClose: () => void;
  sites: Site[];
  mode: "light" | "dark";
  setMode: (mode: "light" | "dark") => void;
}) {
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const list = useRef<HTMLUListElement>(null);

  useEffect(() => {
    if (!open) return;
    setQuery("");
    setActive(0);
    const id = window.setTimeout(() => input.current?.focus(), 10);
    return () => window.clearTimeout(id);
  }, [open]);

  const entries = useMemo<Entry[]>(() => {
    const go = (path: string, params?: Record<string, string>) => () => navigate(path, params);
    return [
      { id: "p-observer", group: "Pages", label: "Accueil", hint: "Les trois urgences", icon: Eye, run: go("/") },
      { id: "p-comprendre", group: "Pages", label: "Habitudes", hint: "Heures chargées, calendrier", icon: Compass, run: go("/comprendre") },
      { id: "p-anticiper", group: "Pages", label: "Prévisions", hint: "Les prochaines heures", icon: Telescope, run: go("/anticiper") },
      { id: "p-verifier", group: "Pages", label: "Fiabilité", hint: "Les prévisions étaient-elles justes ?", icon: ListChecks, run: go("/verifier") },
      { id: "p-moteur", group: "Pages", label: "Fonctionnement technique", hint: "Collecte, modèles", icon: Cpu, run: go("/moteur") },
      { id: "p-a-propos", group: "Pages", label: "À propos et vie privée", hint: "Le projet, ses limites", icon: Info, run: go("/a-propos") },
      { id: "p-interroger", group: "Pages", label: "Poser une question", icon: MessageSquareText, run: go("/interroger") },
      { id: "p-preuve", group: "Pages", label: "Exemple fictif de prévision vérifiée", icon: FileCheck, run: go("/verifier/preuves/demo") },
      { id: "p-sources", group: "Pages", label: "D'où viennent les chiffres", icon: ShieldCheck, run: go("/verifier/sources") },
      ...sites.map((site, i) => ({
        id: "s-" + site.id,
        group: "Hôpitaux",
        label: siteLabel(site),
        hint: site.name,
        site: i,
        run: go("/observer/" + site.id),
      })),
      {
        id: "a-theme",
        group: "Actions",
        label: mode === "dark" ? "Passer au thème clair" : "Passer au thème sombre",
        icon: mode === "dark" ? Sun : Moon,
        run: () => setMode(mode === "dark" ? "light" : "dark"),
      },
    ];
  }, [sites, mode, setMode]);

  const q = fold(query.trim());
  const shown = q
    ? entries.filter((e) => fold(e.label + " " + (e.hint ?? "")).includes(q))
    : entries;
  const ask: Entry | null =
    query.trim().length >= 2
      ? {
          id: "ask",
          group: "Question",
          label: `Demander : « ${query.trim()} »`,
          icon: MessageSquareText,
          run: () => navigate("/interroger", { q: query.trim() }),
        }
      : null;
  const all = ask ? [...shown, ask] : shown;
  const index = Math.min(active, Math.max(0, all.length - 1));

  useEffect(() => {
    list.current?.querySelector<HTMLElement>(`[data-index="${index}"]`)?.scrollIntoView({ block: "nearest" });
  }, [index]);

  if (!open) return null;

  const choose = (entry: Entry | undefined) => {
    if (!entry) return;
    onClose();
    entry.run();
  };

  const keys = (event: KeyboardEvent) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive((index + 1) % Math.max(1, all.length));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((index - 1 + all.length) % Math.max(1, all.length));
    } else if (event.key === "Enter") {
      event.preventDefault();
      choose(all[index]);
    } else if (event.key === "Escape") {
      event.preventDefault();
      onClose();
    }
  };

  let group = "";
  return (
    <div className="palette-voile" onMouseDown={onClose}>
      <div
        className="palette"
        role="dialog"
        aria-modal="true"
        aria-label="Recherche"
        onMouseDown={(e) => e.stopPropagation()}
      >
        <div className="palette-champ">
          <Search aria-hidden size={18} />
          <input
            ref={input}
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setActive(0);
            }}
            onKeyDown={keys}
            placeholder="Aller à une page, un hôpital, ou poser une question..."
            aria-label="Rechercher"
            role="combobox"
            aria-expanded="true"
            aria-controls="palette-liste"
            aria-activedescendant={all[index] ? "palette-" + all[index].id : undefined}
          />
          <kbd>Échap</kbd>
        </div>
        <ul className="palette-liste" id="palette-liste" role="listbox" ref={list}>
          {all.map((entry, i) => {
            const header = entry.group !== group ? (group = entry.group) : null;
            const Icon = entry.icon;
            return (
              <li key={entry.id} role="presentation">
                {header ? <p className="palette-groupe">{header}</p> : null}
                <div
                  id={"palette-" + entry.id}
                  role="option"
                  aria-selected={i === index}
                  data-index={i}
                  className="palette-option"
                  onMouseMove={() => setActive(i)}
                  onClick={() => choose(entry)}
                >
                  <span className="palette-icone">
                    {entry.site !== undefined ? <SiteMark index={entry.site} /> : Icon ? <Icon aria-hidden size={16} /> : null}
                  </span>
                  <span className="palette-texte">
                    {entry.label}
                    {entry.hint ? <span className="palette-hint">{entry.hint}</span> : null}
                  </span>
                </div>
              </li>
            );
          })}
          {!all.length ? <li className="palette-vide">Aucun résultat.</li> : null}
        </ul>
        <p className="palette-pied">
          <span>
            <kbd>Haut</kbd> <kbd>Bas</kbd> naviguer
          </span>
          <span>
            <kbd>Entrée</kbd> ouvrir
          </span>
          <span>
            <kbd>Ctrl</kbd> <kbd>K</kbd> ouvrir la recherche
          </span>
        </p>
      </div>
    </div>
  );
}
