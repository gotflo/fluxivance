import { Component, lazy, Suspense, useEffect, useRef, useState, type ReactNode } from "react";
import { CalendarClock, House, MessageSquareText, Moon, Scale, Sun, type LucideIcon } from "lucide-react";
import { geoOrder, request, siteLabel, type Items, type Site, type Territory } from "./data";
import { Empty, PageHead, ReadError, Skeleton } from "./components/ui";
import { Fraicheur } from "./components/Battement";
import { useTheme } from "./design/theme";
import { LiveProvider } from "./live";
import { DEFAULT_ZONE } from "./lib/format";
import { href, useRoute, useScrollMemory, type Route, type Verb } from "./lib/router";
import { carried, metricOf } from "./routes/common";
import { Territoire } from "./routes/Territoire";
import { useResource } from "./useResource";

const Etablissement = lazy(() => import("./routes/Etablissement").then((m) => ({ default: m.Etablissement })));
const Comprendre = lazy(() => import("./routes/Comprendre").then((m) => ({ default: m.Comprendre })));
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
        <PageHead title="Cette page n'a pas pu s'afficher." />
        <button type="button" className="bouton" onClick={() => window.location.reload()}>
          Recharger la page
        </button>
      </div>
    );
  }
}

interface NavItem {
  verb: Verb;
  label: string;
  /** Nom raccourci de la barre du bas, sur téléphone. */
  short?: string;
  path: string;
  icon: LucideIcon;
}

/** Quatre entrées, les mêmes partout. Ce qui est prévu se lit sur l'accueil et sur la page de chaque hôpital. */
const MENU: NavItem[] = [
  { verb: "observer", label: "Accueil", path: "/", icon: House },
  { verb: "comprendre", label: "Habitudes", path: "/comprendre", icon: CalendarClock },
  { verb: "verifier", label: "Fiabilité", path: "/verifier", icon: Scale },
  { verb: "interroger", label: "Poser une question", short: "Question", path: "/interroger", icon: MessageSquareText },
];

function titleOf(route: Route, sites: Site[], territory?: Territory): string {
  if (route.verb === "observer") {
    const site = sites.find((s) => s.id === route.parts[0]);
    return site ? siteLabel(site) : `Les urgences de ${territory?.name ?? "Saguenay"}`;
  }
  if (route.verb === "verifier" && route.parts[0] === "sources") return "D'où viennent les chiffres";
  return {
    comprendre: "Habitudes",
    verifier: "Fiabilité",
    moteur: "Fonctionnement technique",
    interroger: "Poser une question",
    "a-propos": "À propos",
    administration: "Administration",
    inconnue: "Page introuvable",
  }[route.verb];
}

const TERRITORY_KEY = "fx-territoire";

function storedTerritory(): string | null {
  try {
    return localStorage.getItem(TERRITORY_KEY);
  } catch {
    return null;
  }
}

export default function App() {
  return (
    <LiveProvider>
      <Shell />
    </LiveProvider>
  );
}

function Shell() {
  const route = useRoute();
  useScrollMemory(route);
  const [mode, setMode] = useTheme();
  const [chosen, setChosen] = useState<string | null>(storedTerritory);
  const territories = useResource("territories", (signal) => request<Items<Territory>>("/territories", {}, { signal }));
  const list = territories.data?.items ?? [];
  const territory = list.find((t) => t.id === chosen) ?? list.find((t) => t.id === "saguenay") ?? list[0];
  const zone = territory?.timezone ?? DEFAULT_ZONE;
  const sites = useResource(territory ? "sites|" + territory.id : null, async (signal) =>
    geoOrder((await request<Items<Site>>("/sites", { territory: territory!.id }, { signal })).items),
  );
  const title = titleOf(route, sites.data ?? [], territory);

  // Titre de l'onglet et focus sur le contenu à chaque changement de vue (pas de requête).
  const main = useRef<HTMLElement>(null);
  const lastPath = useRef(route.path);
  useEffect(() => {
    document.title = `${title} : Fluxivance`;
    if (lastPath.current !== route.path) {
      lastPath.current = route.path;
      main.current?.focus({ preventScroll: true });
    }
  }, [route.path, title]);

  const selectTerritory = (id: string) => {
    setChosen(id);
    try {
      localStorage.setItem(TERRITORY_KEY, id);
    } catch {
      /* choix limité à la session */
    }
  };

  const props = territory && sites.data ? { route, territory, sites: sites.data, zone } : null;
  const failure = territories.error ?? sites.error;
  // La mesure choisie suit d'une page à l'autre.
  const target = (item: NavItem) =>
    href(item.path, item.verb === "comprendre" || item.verb === "verifier" ? { m: carried(metricOf(route)) } : {});
  const current = (verb: Verb) => (route.verb === verb && route.parts[0] !== "sources" ? "page" : undefined);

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
            <strong>Fluxivance</strong>
          </a>
          <nav className="verbes" aria-label="Navigation principale">
            {MENU.map((item) => (
              <a key={item.verb} href={target(item)} aria-current={current(item.verb)}>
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
            <button
              type="button"
              className="theme-bouton"
              onClick={() => setMode(mode === "dark" ? "light" : "dark")}
              aria-label={mode === "dark" ? "Passer au thème clair" : "Passer au thème sombre"}
              title={mode === "dark" ? "Thème clair" : "Thème sombre"}
            >
              {mode === "dark" ? <Sun aria-hidden size={18} /> : <Moon aria-hidden size={18} />}
            </button>
          </div>
        </div>
      </header>
      <Fraicheur zone={zone} />

      <main id="contenu" ref={main} tabIndex={-1}>
        <ViewGuard key={route.verb}>
          <Suspense fallback={<Attente />}>
            {route.verb === "a-propos" ? (
              <APropos />
            ) : route.verb === "inconnue" ? (
              <div className="page">
                <PageHead title="Cette page n'existe pas.">
                  <p>L'adresse a peut-être changé.</p>
                </PageHead>
                <a className="bouton bouton--plein" href={href("/")}>
                  Revenir à l'accueil
                </a>
              </div>
            ) : !props ? (
              failure ? (
                <div className="page">
                  <PageHead title={title} />
                  <ReadError message={failure} />
                </div>
              ) : territories.data && !territory ? (
                <div className="page">
                  <Empty title="Aucun territoire suivi pour le moment." />
                </div>
              ) : (
                <Attente />
              )
            ) : route.verb === "observer" ? (
              route.parts[0] ? <Etablissement key={route.parts[0]} {...props} /> : <Territoire {...props} />
            ) : route.verb === "comprendre" ? (
              <Comprendre {...props} />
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
      </main>

      <footer className="pied">
        <div className="pied-inner">
          <div>
            <p>
              Urgence : <strong>911</strong>. Info-Santé : <strong>811</strong>. Fluxivance ne sert pas à choisir un lieu de
              soins.
            </p>
            <p>
              Données : ministère de la Santé et des Services sociaux, via{" "}
              <a href="https://patient.quebec" target="_blank" rel="noreferrer">
                patient.quebec
              </a>{" "}
              (
              <a href="https://creativecommons.org/licenses/by/4.0/deed.fr" target="_blank" rel="noreferrer">
                CC BY 4.0
              </a>
              ). Projet indépendant de gotflo, sans lien avec le ministère ni les hôpitaux.
            </p>
          </div>
          <nav className="pied-liens" aria-label="En savoir plus">
            <a href={href("/a-propos")}>À propos et vie privée</a>
            <a href={href("/verifier/sources")}>D'où viennent les chiffres</a>
            <a href={href("/moteur")}>Fonctionnement technique</a>
            <a href="https://github.com/gotflo/fluxivance" target="_blank" rel="noreferrer">
              Voir le code
            </a>
          </nav>
        </div>
      </footer>

      <nav className="barre-onglets" aria-label="Navigation mobile">
        {MENU.map((item) => {
          const Icon = item.icon;
          return (
            <a key={item.verb} href={target(item)} aria-current={current(item.verb)}>
              <Icon aria-hidden size={20} strokeWidth={1.8} />
              <span>{item.short ?? item.label}</span>
            </a>
          );
        })}
      </nav>
    </div>
  );
}

function Attente() {
  return (
    <div className="page">
      <Skeleton height={320} />
    </div>
  );
}
