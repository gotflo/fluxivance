import { Component, lazy, Suspense, useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import {
  CalendarClock,
  House,
  Scale,
  MessageSquareText,
  Moon,
  Sun,
  TrendingUp,
  type LucideIcon,
} from "lucide-react";
import { geoOrder, request, type Items, type Site, type Territory } from "./data";
import { Empty, Skeleton } from "./components/ui";
import { Palette } from "./components/Palette";
import { Fraicheur } from "./components/Battement";
import { useTheme } from "./design/theme";
import { LiveProvider, Toasts, useToasts } from "./live";
import { clock, DEFAULT_ZONE } from "./lib/format";
import { href, navigate, useRoute, type Verb } from "./lib/router";
import { useResource } from "./useResource";

const Territoire = lazy(() => import("./routes/Territoire").then((m) => ({ default: m.Territoire })));
const Etablissement = lazy(() => import("./routes/Etablissement").then((m) => ({ default: m.Etablissement })));
const Comprendre = lazy(() => import("./routes/Comprendre").then((m) => ({ default: m.Comprendre })));
const Anticiper = lazy(() => import("./routes/Anticiper").then((m) => ({ default: m.Anticiper })));
const Verifier = lazy(() => import("./routes/Verifier").then((m) => ({ default: m.Verifier })));
const Moteur = lazy(() => import("./routes/Moteur").then((m) => ({ default: m.Moteur })));
const Interroger = lazy(() => import("./routes/Interroger").then((m) => ({ default: m.Interroger })));
const APropos = lazy(() => import("./routes/APropos").then((m) => ({ default: m.APropos })));
const Administration = lazy(() => import("./routes/Administration").then((m) => ({ default: m.Administration })));

/** Une vue en échec ne vide pas la page : la navigation reste, avec un moyen de repartir. */
class ViewGuard extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="page">
        <Empty title="Cette page n'a pas pu s'afficher.">
          <button type="button" className="bouton" onClick={() => window.location.reload()}>
            Recharger la page
          </button>
        </Empty>
      </div>
    );
  }
}

interface NavItem {
  verb: Verb;
  label: string;
  path: string;
  icon: LucideIcon;
}

/** Quatre pages, nommées par ce qu'on y trouve. Les adresses gardent les verbes de la devise. */
const VERBS: NavItem[] = [
  { verb: "observer", label: "Accueil", path: "/", icon: House },
  { verb: "anticiper", label: "Prévisions", path: "/anticiper", icon: TrendingUp },
  { verb: "verifier", label: "Fiabilité", path: "/verifier", icon: Scale },
  { verb: "comprendre", label: "Habitudes", path: "/comprendre", icon: CalendarClock },
];

const MOBILE: NavItem[] = [
  ...VERBS,
  { verb: "interroger", label: "Question", path: "/interroger", icon: MessageSquareText },
];

const TITLES: Record<Verb, string> = {
  observer: "Accueil",
  comprendre: "Habitudes",
  anticiper: "Prévisions",
  verifier: "Fiabilité",
  moteur: "Fonctionnement technique",
  interroger: "Poser une question",
  "a-propos": "À propos",
  administration: "Administration",
};

const TERRITORY_KEY = "fx-territoire";

function storedTerritory(): string | null {
  try {
    return localStorage.getItem(TERRITORY_KEY);
  } catch {
    return null;
  }
}

export default function App() {
  const { toasts, push, dismiss } = useToasts();
  const [zoneForToast, setZoneForToast] = useState(DEFAULT_ZONE);
  const arrival = useCallback(
    (observedAt: string) => {
      push("Nouveaux chiffres publiés", `Relevé de ${clock(observedAt, zoneForToast)}. La page est à jour.`);
    },
    [push, zoneForToast],
  );
  return (
    <LiveProvider onArrival={arrival}>
      <Shell onZone={setZoneForToast} />
      <Toasts toasts={toasts} dismiss={dismiss} />
    </LiveProvider>
  );
}

function Shell({ onZone }: { onZone: (zone: string) => void }) {
  const route = useRoute();
  const [mode, setMode] = useTheme();
  const [palette, setPalette] = useState(false);
  const [chosen, setChosen] = useState<string | null>(storedTerritory);
  const territories = useResource("territories", (signal) => request<Items<Territory>>("/territories", {}, { signal }));
  const list = territories.data?.items ?? [];
  const territory = list.find((t) => t.id === chosen) ?? list.find((t) => t.id === "saguenay") ?? list[0];
  const zone = territory?.timezone ?? DEFAULT_ZONE;
  const sites = useResource(territory ? "sites|" + territory.id : null, async (signal) =>
    geoOrder((await request<Items<Site>>("/sites", { territory: territory!.id }, { signal })).items),
  );
  useEffect(() => onZone(zone), [zone, onZone]);

  // Titre de l'onglet et focus sur le contenu à chaque changement de vue (pas de requête).
  const main = useRef<HTMLElement>(null);
  const lastPath = useRef(route.path);
  useEffect(() => {
    document.title = `Fluxivance : ${TITLES[route.verb]}`;
    if (lastPath.current !== route.path) {
      lastPath.current = route.path;
      main.current?.focus({ preventScroll: true });
      window.scrollTo({ top: 0 });
    }
  }, [route.path, route.verb]);

  // Raccourcis (inactifs dans un champ) : Ctrl+K ou « / » pour la recherche ; « g » puis o, c, a, v, m ou i.
  useEffect(() => {
    let pending = 0;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "k" && (event.ctrlKey || event.metaKey)) {
        event.preventDefault();
        setPalette((open) => !open);
        return;
      }
      const target = event.target as HTMLElement | null;
      if (target && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName))) return;
      if (event.key === "/" && !event.ctrlKey) {
        event.preventDefault();
        setPalette(true);
        return;
      }
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      if (event.key === "g") {
        pending = Date.now();
        return;
      }
      if (pending && Date.now() - pending < 1200) {
        const next = { o: "/", c: "/comprendre", a: "/anticiper", v: "/verifier", m: "/moteur", i: "/interroger" }[
          event.key
        ];
        if (next) navigate(next);
      }
      pending = 0;
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const selectTerritory = (id: string) => {
    setChosen(id);
    try {
      localStorage.setItem(TERRITORY_KEY, id);
    } catch {
      /* choix limité à la session */
    }
  };

  const ready = territory && sites.data;
  const props = ready ? { route, territory, sites: sites.data!, zone } : null;
  const current = (verb: Verb) => (route.verb === verb ? "page" : undefined);
  const toggleTheme = () => setMode(mode === "dark" ? "light" : "dark");

  return (
    <div className="app">
      <a
        className="skip"
        href="#contenu"
        onClick={(e) => {
          e.preventDefault();
          main.current?.focus();
        }}
      >
        Aller au contenu
      </a>

      <header className="entete">
        <div className="entete-inner">
          <a className="marque" href={href("/")} aria-label="Fluxivance, accueil">
            <img src="/fluxivance-mark.svg" alt="" width={30} height={30} />
            <span className="marque-texte">
              <strong>Fluxivance</strong>
              <small>Predictive Healthcare Intelligence</small>
            </span>
          </a>
          <nav className="verbes" aria-label="Navigation principale">
            {VERBS.map((item) => (
              <a key={item.verb} href={href(item.path)} aria-current={current(item.verb)}>
                {item.label}
              </a>
            ))}
          </nav>
          <div className="entete-outils">
            {list.length > 1 ? (
              <label className="territoire-select">
                <span className="visually-hidden">Territoire</span>
                <select value={territory?.id} onChange={(e) => selectTerritory(e.target.value)}>
                  {list.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
                </select>
              </label>
            ) : null}
            <a className="interroger-bouton" href={href("/interroger")} aria-current={current("interroger")}>
              <MessageSquareText aria-hidden size={16} />
              <span>Poser une question</span>
            </a>
            <button
              type="button"
              className="theme-bouton"
              onClick={toggleTheme}
              aria-label={mode === "dark" ? "Passer au thème clair" : "Passer au thème sombre"}
              title={mode === "dark" ? "Thème clair" : "Thème sombre"}
            >
              {mode === "dark" ? <Sun aria-hidden size={17} /> : <Moon aria-hidden size={17} />}
            </button>
          </div>
        </div>
      </header>
      <Fraicheur zone={zone} />

      <main id="contenu" ref={main} tabIndex={-1}>
        {route.verb === "a-propos" ? (
          <ViewGuard key={route.verb}>
            <Suspense fallback={null}>
              <APropos />
            </Suspense>
          </ViewGuard>
        ) : territories.error && !territories.data ? (
          <div className="page">
            <Empty title="Le site ne répond pas pour le moment.">
              <p>
                Réessayez dans une minute en rechargeant la page ({territories.error}).
              </p>
            </Empty>
          </div>
        ) : !props ? (
          <div className="page">
            <Skeleton height={320} label="Chargement..." />
          </div>
        ) : (
          <ViewGuard key={route.verb}>
            <Suspense
              fallback={
                <div className="page">
                  <Skeleton height={320} label="Chargement..." />
                </div>
              }
            >
              {route.verb === "observer" && route.parts[0] ? (
                <Etablissement {...props} />
              ) : route.verb === "observer" ? (
                <Territoire {...props} />
              ) : route.verb === "comprendre" ? (
                <Comprendre {...props} />
              ) : route.verb === "anticiper" ? (
                <Anticiper {...props} />
              ) : route.verb === "verifier" ? (
                <Verifier {...props} />
              ) : route.verb === "moteur" ? (
                <Moteur {...props} />
              ) : route.verb === "interroger" ? (
                <Interroger {...props} />
              ) : (
                <Administration {...props} />
              )}
            </Suspense>
          </ViewGuard>
        )}
      </main>

      <footer className="pied">
        <div className="pied-inner">
          <div>
            <p>
              Données : ministère de la Santé et des Services sociaux, via{" "}
              <a href="https://patient.quebec" target="_blank" rel="noreferrer">
                patient.quebec
              </a>{" "}
              (
              <a href="https://creativecommons.org/licenses/by/4.0/deed.fr" target="_blank" rel="noreferrer">
                CC BY 4.0
              </a>
              ). Observatoire indépendant, sans affiliation avec le ministère ni les établissements.
            </p>
            <p>
              Fluxivance ne sert pas à choisir un lieu de soins. Urgence : <strong>911</strong>. Info-Santé :{" "}
              <strong>811</strong>.
            </p>
            <p>
              Un projet de gotflo.{" "}
              <a href="https://github.com/gotflo/fluxivance" target="_blank" rel="noreferrer">
                Voir le code
              </a>
            </p>
          </div>
          <p className="pied-liens">
            <a href={href("/verifier/sources")}>D'où viennent les chiffres</a>
            <a href={href("/moteur")}>Fonctionnement technique</a>
            <a href={href("/a-propos")}>À propos et vie privée</a>
          </p>
        </div>
      </footer>

      <nav className="barre-onglets" aria-label="Navigation mobile">
        {MOBILE.map((item) => {
          const Icon = item.icon;
          return (
            <a key={item.verb} href={href(item.path)} aria-current={current(item.verb)}>
              <Icon aria-hidden size={20} strokeWidth={1.8} />
              <span>{item.label}</span>
            </a>
          );
        })}
      </nav>

      <Palette open={palette} onClose={() => setPalette(false)} sites={sites.data ?? []} mode={mode} setMode={setMode} />
    </div>
  );
}
