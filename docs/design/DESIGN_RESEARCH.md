# Fluxivance : revue de design et direction visuelle « Pli cacheté »

> Document de recherche et de conception, 6 décembre 2026. Portée : `apps/web` (React 19, TypeScript, Vite, ECharts 6, lucide-react, DM Sans Variable).
> Statut : **proposition à arbitrer**. Aucun fichier de code n'a été modifié.
>
> **Convention importante.** Dans les maquettes, tous les nombres sont des gabarits (`##`, `##,#`, `‹valeur›`). Aucun résultat, aucune performance et aucune donnée réelle n'y figure. Les heures (« 13 h 52 ») servent seulement d'exemple de format. Les empreintes affichées (`9f2c…e41a`) sont des exemples de format.

---

## 0. Résumé

- **État actuel.** L'interface est propre et plutôt accessible. Les contrastes mesurés passent le niveau AA, et l'on trouve un lien d'évitement, un tableau alternatif et `prefers-reduced-motion`. Mais elle reprend le gabarit « admin dashboard » : barre latérale bleu nuit, trois cartes identiques, graphique multi-courbes et mini-carte décorative. Elle ne montre ni l'anticipation ni la preuve. Les trois cartes côte à côte, avec leur pastille verte « À jour », invitent à lire un palmarès.
- **Direction proposée : « Pli cacheté ».** Depuis 1735, l'Académie des sciences reçoit des *plis cachetés*, des enveloppes scellées qui datent une idée avant qu'on puisse la vérifier. Fluxivance procède de même avec chaque prévision : elle est **scellée avant l'heure**, puis **décachetée** devant le relevé publié. Le langage visuel combine deux registres :
  - un **instrument** : le tracé continu de l'observé, trous compris ;
  - un **registre** : la prévision scellée, son empreinte et son ouverture.
- **Une ligne structure tout : le pli.** Le pli est l'instant du dernier relevé connu. À gauche, l'encre : l'observé, en trait plein. À droite, la zone scellée : l'anticipé, sur fond teinté, avec hachures et pointillés. À l'échéance, l'observé vient se poser dans l'intervalle scellé, ou à côté.
- **Les 4 verbes deviennent la navigation** : *Observer · Comprendre · Anticiper · Vérifier*, dans une barre supérieure qui remplace la barre latérale, et dans une barre d'onglets en bas sur mobile. L'assistant devient un panneau transversal, « Interroger ».
- **Composants signature.**
  - Pistes du territoire
  - Éventail scellé et décachetage
  - Fiche de preuve avec sceau d'empreinte
  - Battement de collecte
  - Jauge à débordement
  - Plus : matrice de couverture, règle de temps (rejeu), bandeau synthétique, dix pastilles.
- **Vérification technique.** La DM Sans Variable installée par Fontsource **n'a pas de chiffres tabulaires** : ses tables OpenType ne contiennent pas de fonction `tnum`. `font-variant-numeric: tabular-nums` est donc sans effet aujourd'hui. Il faut ajouter **DM Mono** pour les chiffres, les heures et les empreintes.

---

## 1. Méthode, périmètre et limites

**Lu dans le dépôt :**
- `CONTRIBUTING.md` et `docs/CAHIER_DES_CHARGES.md` (sections 3, 7, 8, 12 et 13, identité) ;
- `docs/BRAND_IDENTITY.md`, l'ADR 0001 et `docs/BACKLOG.md` ;
- le code de `apps/web/src` : `App.tsx`, `Overview.tsx`, `HistoryPanel.tsx`, `Chart.tsx`, `Sections.tsx`, `data.ts`, `useResource.ts`, `style.css` ;
- les registres `services/forecasting/ledger.py` et `services/validation/ledger.py`.

Les registres donnent les statuts réels :
- prévision : `experimental` ou `abstained` ;
- évaluation : `pending`, `verified`, `missing`, `invalid` ou `conflict`.

**Mesures exécutées localement.** Les scripts de mesure sont ponctuels et ne sont pas versionnés.
- **Contrastes WCAG 2.x** : formule de luminance relative.
- **Daltonisme** : simulation Machado 2009 (protanopie, deutéranopie, tritanopie, sévérité 1), puis distance ΔE (CIE76) entre couleurs de séries.
- **Polices** : lecture des tables `GSUB` et `fvar` des fichiers woff2 de `@fontsource-variable/dm-sans`. Constat :
  - fonctions présentes : `calt, ccmp, dnom, frac, liga, locl, numr` ;
  - **pas de `tnum`** ;
  - axes : `opsz` 9–40 et `wght` 100–1000 dans le fichier `opsz`, `wght` seul dans le fichier importé aujourd'hui.
- **Icônes** : présence vérifiée dans `lucide-react` 1.87 (installé) de `Stamp`, `Fingerprint`, `LockKeyhole`, `LockOpen`, `CircleSlash`, `FlaskConical`, `Hourglass`, `CalendarClock`, `ClockAlert`, `CircleDashed`, `BadgeCheck`, `Ban`, `TriangleAlert`, `Scale`, `Sigma`, `FileJson`, `Printer` et `SunMoon`.

**Veille web**, menée le 6 décembre 2026. Ses limites, en toute transparence :
- **Dribbble, Behance, Mobbin, Land-book, Refero.** Les visuels sont en grande partie derrière une connexion, ou la page renvoie HTTP 403 sans compte. Je ne cite que le texte accessible et je ne décris aucune image non consultée.
- **fivethirtyeight.com** redirige désormais vers abcnews.com. Les choix de 538 sont documentés ici par des sources secondaires.
- **Columbia, FlowingData, Flightradar24, Metaculus (track record).** Lecture directe refusée (403). L'information provient des extraits de recherche, signalés comme tels.
- **Interface non lancée.** Aucune capture de l'interface en fonctionnement n'a été faite. Le diagnostic s'appuie sur le code et sur la description fournie.

---

## 2. Veille et benchmark

### 2.1 Prévoir avec incertitude

| Référence | Ce qui est intéressant | Pattern précis emprunté | Usage dans Fluxivance |
|---|---|---|---|
| **FiveThirtyEight 2020**, via le blogue d'A. Gelman (Columbia) et la note de conception 538 | « Ball swarm » de 100 issues simulées ; **cadrage fréquentiel** salué. Critique : la mascotte rassurante ne compense pas un graphique d'apparence trop sûre. | Exprimer l'incertitude en fréquences (« 8 sur 10 »), pas en vocabulaire. Pas de mascotte. | Composant **Dix pastilles** (§ 8.10). Ton éditorial sans personnage. |
| **Banque d'Angleterre, fan chart** (depuis 1996) | Bandes de probabilité destinées à éviter une « précision fallacieuse ». Hypothèses publiées. Revue a posteriori de la calibration (Quarterly Bulletin 2005). | Éventail, **hypothèses publiées à côté**, audit de calibration. | Éventail scellé, section « Entrées » de la preuve, écran Validation. |
| **NYT Upshot, « needle »** | Aiguille animée d'un *jitter* entre les 25e et 75e centiles. Jugée anxiogène, coupée en 2017, rendue optionnelle en 2018 avec l'avertissement que la masquer ne supprime pas l'incertitude. | **Anti-pattern** : ne jamais figurer l'incertitude par un mouvement aléatoire. L'incertitude reste statique, lisible et étiquetée. | Règles de mouvement (§ 5.7). |
| **Kay et al. 2016 ; Fernandes et al. 2018** (quantile dotplots) | Les dotplots de quantiles (environ 50 issues) et les CDF donnent de meilleures décisions que le texte seul (environ 97 % de l'optimum). | Encodage discret par fréquences, **toujours doublé d'un graphique**. | Dix pastilles, infobulles d'intervalle. |
| **CDC FluSight / forecasttools / COVE** | Quantiles multiples (23 niveaux). Bandes 50 % et 95 % imbriquées. Évaluation WIS publiée chaque saison. COVE nomme les étapes de la chronologie : *Estimate, Partial data, Forecast*. | **Nommer les étapes temporelles dans la légende.** Publier un rapport d'évaluation récurrent. | Légende « Observé · Scellé · Décacheté ». Bilans 30, 60 et 90 jours. |
| **Highcharts** (guide des graphiques de prévision) | Passé en trait plein, futur en pointillé. Ligne « heure actuelle ». Bandes qui s'élargissent avec l'horizon. Méthode en sous-titre. | Ligne du pli **avec libellé**. Méthode en légende. | Grammaire de graphique (§ 9). |
| **Windy** (prévisibilité) et **meteoblue** (méta-modèle) | Windy : prévisibilité par jour en pastilles vertes, orange ou rouges. meteoblue : une ligne par modèle, une « meilleure estimation » en noir, des moyennes d'ensemble en tirets. | Indicateur compact par horizon, **mais en forme et en texte**, pas en couleur seule. Comparer plusieurs modèles sur un même tracé. | Statut par horizon. Superposition modèle et baseline en Validation. |
| **Metaculus** et **Polymarket** | Historique d'une prédiction communautaire. Une question affiche ses **critères et sa source de résolution**. | Écrire la **règle de rapprochement** à côté de chaque prévision. | Section « Règle de rapprochement » de la fiche de preuve (tolérance ≤ 10 min, grâce de 24 h). |
| **Observable Plot, `difference`** | Remplissage entre deux séries, de couleur différente selon le signe. | Montrer l'écart observé − prédit comme une surface signée, en Validation uniquement. | Vue « écarts » (option). |
| **Flightradar24 / FlightAware** | Position *estimée* hors couverture : traînée distincte chez FR24 ; icône creuse, anneau et mot « ESTIMATED » chez FlightAware. Remplacée par la donnée réelle dès qu'elle arrive. | **Estimé = creux, mot et halo d'incertitude**, remplacé à l'arrivée du réel. | Éventail scellé, puis décachetage. |

### 2.2 Données publiques et santé

| Référence | Ce qui est intéressant | Pattern précis emprunté | Usage |
|---|---|---|---|
| **Our World in Data, Grapher** (refonte) | Onglets Graphique, Carte et Tableau avec contrôles propres à chaque vue. Source visible par défaut et surcouche « En savoir plus ». Export SVG, PNG ou CSV. Liens partagés qui **conservent la configuration**. Option « aligner les échelles ». | Onglets de vue, source en pied de chaque graphique, export, état complet dans l'URL, bascule entre échelle commune et échelle propre. | Fiche établissement, Pistes, Validation. |
| **UKHSA data dashboard** | Carte = titre, « Up to [date] », chiffre, puis phrase de variation neutre (« augmentation de N (x %) par rapport aux 7 jours précédents »). Texte alternatif qui renvoie au tableau. Notes de délai de déclaration. Déclaration d'accessibilité publiée. | **Phrase de variation neutre et datée** sous chaque chiffre. Mention de validité. Notes de révision. | Piste : « +## en 3 h (10 h 52 puis 13 h 52) ». |
| **Government Analysis Function** (Royaume-Uni) | Guides de tableaux de bord et de couleurs ; accessibilité dès la conception. | Liste de contrôle. | § 11. |
| **Apple Santé** (app Signes vitaux, WWDC22 « Design an effective chart ») | Comparer une mesure à sa **plage habituelle**. Seule l'information essentielle mérite un graphique. | Bande grise « habituel à cette heure » (P25–P75 historique, même heure et même type de jour) comme **repère, pas comme jugement**. | Pistes et fiches (activée seulement si l'archive suffit). |
| **CDC COVE** (graphique de prévision) | Stades temporels, bornes d'IC dans le tableau d'appoint, texte d'aide obligatoire. | Le tableau alternatif contient q10, q50 et q90 **et** le statut. | Tableaux de toutes les vues. |

### 2.3 Observabilité et produits

| Référence | Ce qui est intéressant | Pattern précis emprunté | Usage |
|---|---|---|---|
| **Linear** (refonte de l'interface) | Thèmes générés en LCH à partir de trois variables (base, accent, contraste). Accent utilisé avec parcimonie. Alignements « ressentis plus que vus ». Inter Display pour les titres. | **Accent rare et réservé à un sens** ; contraste réglable ; deux polices au plus. | Le turquoise est réservé à l'anticipation. |
| **Vercel Geist** (couleurs) | Échelles 100 à 1000 où chaque palier a un rôle : 100–300 fonds, 400–600 bordures, 700–800 fonds contrastés, 900–1000 texte. | Échelle primitive à rôles fixés. | Primitives `encre-*` et `fjord-*` (§ 5.1). |
| **Vercel Observability** | Vue d'ensemble agrégée, puis tableaux de détail par métrique. Captures partageables. | Du résumé vers la mesure, sans changer de grammaire. | Territoire, puis établissement, puis preuve. |
| **Grafana** (*state timeline*, gestion des nuls) | États colorés dans le temps, valeurs identiques fusionnées. L'option « connecter les nuls » est signalée comme trompeuse. | Chronologie d'états, **jamais de trou connecté**. | Battement, Administration. |
| **Datadog** (couleurs de widgets) | Palette **sémantique** distincte de la palette catégorielle ; palette classique accessible. | Séparer les couleurs de sens (états) des couleurs de catégorie (sites). | Tokens d'état et tokens de site distincts. |
| **GitLab** (couleurs de visualisation) | Chaque palier de la palette dataviz vérifié à 3:1 contre la surface. | Vérifier chaque couleur de série contre chaque fond. | Tableaux de contraste (§ 5). |
| **Stripe Dashboard** | Comparaison à une période choisie par l'utilisateur ; agrégation adaptée à la plage. | « vs » toujours explicite et choisi. | Validation : modèle vs baseline, période. |
| **GitHub Status / incident.io** | Barres sur 90 jours. Infobulle « No data exists for this day » distincte de « No downtime recorded ». Incidents horodatés en UTC. | **Pas de donnée ≠ tout va bien.** | Battement, Sources. |

### 2.4 Plateformes d'inspiration

| Plateforme | Constat | Retenu |
|---|---|---|
| **Awwwards – Setform Surf** | Prévision de houle en **heat map de chronologie dépliable** (houle, marée, vent). Données Open-Meteo. | Matrice temps compacte, dépliable par ligne : **Matrice de couverture**. |
| **Awwwards – catégorie Data visualization** | Liste de sites (dont *Shelter Dog Wait Times*, *Setform Surf Forecasts*). Seuls les titres sont lisibles automatiquement. | Rien de plus sans examen visuel. |
| **recent.design** (ancien Godly) | Tendances visibles par les titres : jeu d'icônes en *tampon*, micro-interactions, typographie animée. | Le **tampon** comme objet graphique : « Décachetée », « Vérifiée ». |
| **Mobbin** | Écrans de tableaux de bord de Vercel, incident.io, Plane, Braintrust, GitHub ; catégorie « Log Dashboard ». Accès limité sans compte. | À approfondir avec un compte. |
| **Dribbble** | Collections de dashboards (dont une « Forecast overview »). Images non consultables sans compte. | Aucun pattern retenu sans examen. |
| **Refero, Land-book, Behance** | Non lisibles (403 ou contenu vide), ou aucun projet pertinent trouvé. | À compléter à la main. |

### 2.5 Anti-patterns relevés (à proscrire)

1. **Unités colorées selon un « niveau de pression »**, en feu tricolore. C'est fréquent dans les gabarits de dashboards santé, par exemple dans la revue AdminLTE. Cela produit un jugement implicite et un palmarès.
2. **Carte des hôpitaux** avec géolocalisation ou « le plus proche ». C'est un conseil de destination.
3. **Jitter ou pulsation** pour figurer l'incertitude, comme l'aiguille du NYT.
4. **Trous reliés** (option Grafana « connect nulls ») : une continuité inventée.
5. **Mascotte rassurante** ou texte de mise en garde qui contredit un graphique trop affirmatif (538).

### 2.6 Ce que la veille enseigne

1. Les produits de prévision crédibles **publient leur règle du jeu** : hypothèses (Banque d'Angleterre), critères de résolution (Metaculus, Polymarket), évaluation (CDC). Chez Fluxivance, la fiche de preuve est cette règle du jeu ; elle doit être l'écran-phare.
2. **Le passage du passé au futur doit être une frontière visible et nommée** (Highcharts, COVE, FlightAware).
3. **L'incertitude se lit mieux en fréquences** qu'en pourcentages abstraits (Kay, Hullman).
4. **« Pas de donnée » doit avoir une forme à part** (GitHub Status, Grafana).
5. **Les couleurs de sens et de catégorie doivent être séparées** (Datadog, Linear).
6. **Les petites séries alignées** (*small multiples*) comparent sans classer, mieux que des courbes superposées ou des cartes identiques (OWID, UKHSA).
7. **Le statique l'emporte sur l'animé** quand il s'agit d'inspirer confiance (NYT).

---

## 3. Diagnostic du design actuel

### 3.1 Problèmes concrets

| # | Problème | Constat dans le code | Effet | Gravité |
|---|---|---|---|---|
| D1 | **Gabarit générique** | Barre latérale `224px` bleu nuit, `.panel` blanc, rayon `9px`, cartes `site-card`. | Aucune personnalité. On croirait un modèle d'administration. La marque n'existe que par le logo. | Élevée |
| D2 | **Lecture « palmarès »** | Trois `SiteCard` identiques et côte à côte, avec les trois mêmes chiffres. Icône d'hôpital colorée par site. | Invite à chercher « la moins chargée ». Contredit le principe « ne pas reproduire un palmarès ». | **Critique** |
| D3 | **Vert = bien** | `Fresh` « À jour » : point `#198665` vert, pastille `#def2e9`. `status-pill` vert. | Couleur de valeur (« go ») accolée à un hôpital, à côté d'un chiffre d'attente. | Élevée |
| D4 | **Carte décorative et risquée** | `SiteMap` : trois points sur une grille. | Peu d'information. Patron classique du « trouver l'urgence la plus proche ». | Élevée |
| D5 | **Preuve invisible** | Prévisions et Validation se limitent à une boîte `Gate` (« En attente de la recette G1 ») et un lien de retour. Empreinte et révision cachées dans un `<details>` de la fiche. | Le cœur du produit (cahier § 8) n'a aucune place visuelle. Impasse narrative. | **Critique** |
| D6 | **Fraîcheur dispersée et ambiguë** | Quatre signaux : « Collecte opérationnelle », « À jour » par carte, « Dernière collecte », « Relevé le plus récent » en bas. Vocabulaire mêlé (collecte, relevé, mise à jour). | L'heure du **relevé MSSS** et celle du **passage du collecteur** se confondent. L'âge (« il y a 23 min ») est absent des cartes. | Élevée |
| D7 | **Hiérarchie inversée** | Fil d'Ariane + étiquette + H1 de 33 à 54 px + description + pastille + intertitre avant le premier chiffre. La date du jour affichée dans la barre n'est pas celle des données. | Les chiffres, l'objet du produit, arrivent en 5e position. Redondance triple de la section active. | Moyenne |
| D8 | **Rafraîchissement destructif** | `useResource` renvoie `{data: null, loading: true}` à chaque changement de clé. Les clés contiennent `end`, renouvelé toutes les 5 min. | Toutes les 5 min, cartes et graphique **disparaissent** au profit de « Lecture des relevés… ». Perte du contexte, du focus et du défilement ; annonces répétées aux lecteurs d'écran. | Élevée |
| D9 | **Graphique sans grammaire temporelle** | `Chart.tsx` : pas de ligne « maintenant », pas de repère à 100 % pour l'occupation, rupture insérée à plus d'une heure sans zone visible, légende détachée sous le graphique, `#007e76` (sarcelle) pour un site. | Trous peu lisibles. Dépassement de 100 % sans référence. La couleur de site concurrence le futur turquoise « prédit ». | Élevée |
| D10 | **Chiffres non tabulaires** | DM Sans sans `tnum` (vérifié). `letter-spacing: -1.4px` sur les valeurs. | Chiffres qui « dansent » d'un relevé à l'autre ; colonnes mal alignées dans les tableaux. | Moyenne |
| D11 | **Typographie trop serrée ou trop petite** | H1 `letter-spacing: -0.055em`. Étiquettes 10–11 px en majuscules (`.nav-label`, `dt`). | Lisibilité réduite, en particulier sur mobile. | Moyenne |
| D12 | **Tokens incomplets** | 6 variables CSS. Nombreuses couleurs codées en dur (`#536a75`, `#d7e1e4`, `#c4dad1`…). Fond `#f4f7f8` au lieu de `#F5F7FA`. Pas de mode sombre ni de tokens d'état. | Incohérences, thème impossible, ECharts déconnecté du CSS. | Moyenne |
| D13 | **Mobile = tiroir** | Barre latérale en tiroir derrière un hamburger : 8 destinations cachées. Empilement des 3 cartes, du graphique puis de la carte. | Navigation invisible, défilement long, aucun repère de fraîcheur en tête. | Moyenne |
| D14 | **Assistant brut** | Formulaire `textarea`. `tool_calls` affichés en JSON dans un `<pre>`. Preuves sous forme d'identifiants `code`. Pas de SSE affiché. | Les citations ne sont pas reliées aux phrases, et le refus médical n'a pas de forme conçue. | Moyenne |
| D15 | **Sources réduites à une table** | Trois colonnes : source, qualification, collecte. | Pas de licence, de preuve de droits, de cycle `documented puis qualified` ni de date. | Faible |

### 3.2 Ce qu'il faut conserver

- Le lien d'évitement, les contours de focus visibles, `inert` sur l'espace de travail quand le menu est ouvert, et le piège de focus du tiroir.
- Le tableau des relevés comme alternative au graphique, les `aria-label` et `AriaComponent`.
- `chartPoints` et `latestRevisions` : rupture explicite (null jamais exporté) et dernière révision par horodatage.
- Le formatage `Intl` en fr-CA avec fuseau explicite, l'export CSV par site et le sélecteur de territoire.
- Le bloc `@media (prefers-reduced-motion: reduce)`.
- Les contrastes actuels, tous conformes au niveau AA. Mesures : `#5b6e78` sur blanc 5,32:1 ; `#a1b8c2` sur bleu nuit 7,01:1 ; séries 4,5 à 5,1:1.

---

## 4. Direction « Pli cacheté »

### 4.1 Concept

> **Tout ce qui est anticipé est scellé avant l'heure, puis décacheté devant l'observation.**

Depuis 1735, l'Académie des sciences reçoit des *plis cachetés* : un chercheur y dépose une idée datée et scellée, ouverte plus tard pour établir l'antériorité. Fluxivance applique ce principe à chaque prévision. La métaphore sert le **système visuel**. Ce n'est ni un nom de produit ni une marque, et elle n'implique aucune affiliation : pas de cire rouge, pas de blason. Le mot « pli » a aussi deux sens utiles :

- **le pli du temps** : la frontière verticale entre ce qui est connu (le dernier relevé) et ce qui est scellé ;
- **le pli comme document** : la fiche de preuve, qui se lit comme un acte daté.

**Dans l'interface**, on emploie des mots immédiatement compris : « prévision **scellée** », « prévision **décachetée** », « **fiche de preuve** », « **registre** ». « Pli cacheté » reste le nom de code de la direction.

| Verbe | Métaphore | Forme graphique | Composants | Couleur et motif |
|---|---|---|---|---|
| **Observer** | L'encre du tracé | Trait plein continu, interrompu net par les trous ; valeurs en chiffres mono | Pistes, Battement, Jauge | **Encre** `#102C3C` (clair) / **Craie** `#E9F1F3` (sombre) |
| **Comprendre** | Les repères en marge | Annotations, bande « habituel à cette heure », calendrier, profils | Repères, Matrice de couverture | Gris d'encre, bande neutre |
| **Anticiper** | Le pli scellé | Zone teintée au-delà du pli ; médiane en tirets ; intervalle hachuré ; lames par horizon | Éventail scellé, Dix pastilles | **Fjord** (turquoise) `#53DAC0` et `#0B7F6D` |
| **Vérifier** | Le décachetage | Point observé posé dans ou hors de l'intervalle ; agrafe d'écart ; sceau d'empreinte ; tampon | Fiche de preuve, Sceau, Registre | Encre et fjord, tampon ; cuivre uniquement pour « hors intervalle » |

### 4.2 Principes

1. **Le pli d'abord.** Chaque vue temporelle montre où s'arrête la connaissance (« Dernier relevé · 13 h 52 ») et ce qui est scellé au-delà. Aucune courbe sans cette frontière.
2. **Ce qui manque se voit.** Un trou est hachuré et nommé. Null ≠ 0. « Périmé » est daté (« depuis 2 h 10 »). Rien n'est lissé, interpolé ni relié.
3. **Une prévision est un document, pas un pixel.** Chaque valeur prédite s'ouvre sur sa fiche de preuve : instants, entrées, empreinte, calcul de l'erreur reproductible.
4. **Côte à côte, jamais classés.** Ordre géographique fixe (d'ouest en est), petites séries alignées, pas de vert ni de rouge, pas de « meilleur », pas de tri par valeur.
5. **Motif et mot d'abord, couleur ensuite.** Chaque état a une forme, un libellé et une icône. La couleur ne fait que renforcer.
6. **Les chiffres sont des mesures.** Chiffres mono tabulaires, unité et heure à côté de chaque valeur, fuseau explicite (HNE ou HAE), UTC disponible au survol.
7. **Calme par défaut ; le mouvement sert à dire le temps.** Seules l'arrivée d'un relevé et le décachetage s'animent. Rien ne pulse en boucle. `prefers-reduced-motion` coupe tout.
8. **Honnête quand c'est vide.** Avant G1, l'abstention et le mode synthétique sont des **écrans conçus**, pas des messages d'erreur.

### 4.3 Ce que la direction n'est pas

- Pas de skeuomorphisme : ni papier texturé, ni cire, ni enveloppe illustrée. Le sceau est **géométrique** et généré à partir de l'empreinte.
- Pas de carte de destination, de score global, de « niveau d'alerte » ni de mascotte.
- Pas de nouveau logo : on garde la marque existante (`assets/fluxivance-mark.svg`). Sa flèche turquoise *est* déjà l'anticipé.

### 4.4 Signature visuelle en une phrase

> *Un trait d'encre qui s'arrête net à un pli vertical, et au-delà, des lames turquoise hachurées qui attendent leur vérification.*

---

## 5. Design tokens

### 5.1 Primitives

| Nom | Hex | Rôle principal | Contraste mesuré |
|---|---|---|---|
| `encre-0` | `#FFFFFF` | Surface (clair) | |
| `encre-50` (papier) | `#F5F7FA` | Fond de marque (clair) | |
| `encre-100` | `#EDF1F5` | Surface en creux, pistes | |
| `encre-150` | `#E3E9EE` | Lignes de grille, bande « habituel » | décoratif |
| `encre-200` | `#D5DEE5` | Bordure décorative | 1,27 sur papier (décoratif) |
| `encre-300` | `#B9C7D0` | Désactivé | |
| `encre-400` | `#8FA2AE` | Baseline (barres) | |
| `encre-500` | `#7E909C` | Bordure forte, hachures de trou | **3,08** sur papier (≥ 3:1 non textuel) |
| `encre-600` | `#5E7381` | Texte discret, axes | **4,61** sur papier |
| `encre-700` | `#4A6170` | Texte secondaire | **6,05** sur papier |
| `encre-800` | `#22404F` | Bordure (sombre) | |
| `encre-900` (bleu nuit) | `#102C3C` | **Marque**, texte, observé, en-tête | **13,52** sur papier |
| `encre-925` | `#0F2230` | Surface (sombre) | |
| `encre-950` | `#0B1A23` | Fond (sombre) | |
| `craie-100` | `#E9F1F3` | Texte et observé (sombre) | **15,46** sur `#0B1A23` |
| `craie-300` | `#A7BAC3` | Texte secondaire (sombre) | **8,81** |
| `craie-500` | `#8BA0AB` | Texte discret (sombre) | **6,50** |
| `fjord-50` | `#EEF8F6` | Zone scellée (clair) | |
| `fjord-100` | `#CFF5ED` | Fond de l'intervalle (clair) | |
| `fjord-300` | `#8FE8D6` | Lien (sombre) | |
| `fjord-400` (turquoise) | `#53DAC0` | **Marque**. Remplissages sur bleu nuit ; prédit (sombre) | 1,61 sur papier (**jamais pour du texte en clair**) ; **8,40** sur bleu nuit |
| `fjord-450` | `#3FB8A1` | Hachures (sombre) | 6,64 sur `#0F2230` |
| `fjord-500` | `#2E9E89` | Hachures de l'intervalle (clair) | **3,07** sur papier |
| `fjord-600` | `#0B7F6D` | **Médiane prédite** (clair) | **4,58** sur papier, **4,20** sur `fjord-100` |
| `fjord-700` | `#0A6B5C` | Texte d'accent, liens, focus, « Vérifiée » | **5,98** sur papier |
| `ambre-50/400/700` | `#FFF3DC` / `#E0A64B` / `#8A5300` | Périmé (fond / trait / encre) | encre **5,76** sur fond |
| `ambre-300` | `#F2B356` | Périmé (sombre) | 9,57 |
| `lavande-50/700` | `#EEEFF8` / `#545A84` | Abstention | **5,78** |
| `lavande-200` | `#AEB2E3` | Abstention (sombre) | 8,66 |
| `cuivre-50/700` | `#FBECE5` / `#A3401C` | Hors intervalle, conflit | **5,51** |
| `cuivre-300` | `#F28C64` | Hors intervalle (sombre) | 7,34 |
| `ardoise-50/700` | `#EDF1F4` / `#556672` | En attente | **5,24** |
| `ardoise-300` | `#9DB0BA` | En attente (sombre) | 7,88 |

### 5.2 Couleurs de sites

Les couleurs sont attribuées **par ordre géographique configuré**, jamais par valeur. Chaque site a aussi une **forme** obligatoire.

| Ordre (O à E) | Site | Forme | Clair | Contraste sur papier | Sombre | Contraste sur `#0B1A23` |
|---|---|---|---|---|---|---|
| 1 | Jonquière | ● cercle (`circle`) | Cobalt `#2A5DB0` | 5,95 | `#86A9F2` | 7,56 |
| 2 | Chicoutimi | ■ carré (`rect`) | Bronze `#9C5A12` | 5,04 | `#D9A05B` | 7,70 |
| 3 | La Baie | ▲ triangle (`triangle`) | Framboise `#C0306A` | 5,05 | `#F27FAE` | 7,10 |
| 4 | *(autre territoire)* | ◆ losange (`diamond`) | Terre `#6B4E2E` | 7,10 | `#C9AE8F` | 8,37 |
| 5 | *(autre territoire)* | ⬟ épingle (`pin`) | Lavande `#6A5A8E` | 5,65 | `#B7A6E8` | 8,12 |

**Séparation daltonienne** (ΔE minimal entre deux couleurs, vision normale / protanopie / deutéranopie / tritanopie) :

| Palette | Normal | Protan | Deutan | Tritan |
|---|---|---|---|---|
| Actuelle (`#007e76`, `#bb5b36`, `#4e6dad`) | 51,5 | 32,8 | 32,8 | **11,1** |
| Proposée, 3 sites, clair | 60,7 | 35,6 | 41,1 | **29,1** |
| Proposée, 3 sites, sombre | 55,3 | 26,7 | 42,6 | 20,6 |

La palette actuelle est faible en tritanopie (sarcelle contre bleu). Elle emploie aussi une sarcelle qui entrerait en conflit avec le turquoise « prédit ». Avec 4 ou 5 sites, la séparation mesurée baisse : à partir du 4e site, **forme et étiquette directe sont obligatoires**. La lavande du 5e site est proche de l'abstention ; c'est acceptable, car les états portent toujours une icône et un libellé.

> Les couleurs de site ne servent **que** dans les superpositions (vue « Comparer »). Les Pistes de l'accueil sont des petites séries d'un seul site, en encre et en fjord : pas de couleur de site, donc rien à classer.

### 5.3 Tokens sémantiques (clair et sombre)

| Token | Rôle | Clair | Sombre |
|---|---|---|---|
| `--bg` | Fond de page | `#F5F7FA` | `#0B1A23` |
| `--surface` | Panneaux | `#FFFFFF` | `#0F2230` |
| `--surface-sunken` | Pistes, champs | `#EDF1F5` | `#08141B` |
| `--surface-raised` | Tiroirs, fiche de preuve | `#FFFFFF` + ombre | `#102C3C` |
| `--surface-sealed` | Zone scellée (au-delà du pli) | `#EEF8F6` | `#0E2A2F` |
| `--surface-header` | En-tête | `#102C3C` | `#0B1A23` + bordure |
| `--text` | Texte principal | `#102C3C` (13,5:1) | `#E9F1F3` (15,5:1) |
| `--text-muted` | Secondaire | `#4A6170` (6,05:1) | `#A7BAC3` (8,8:1) |
| `--text-subtle` | Discret (≥ 12 px) | `#5E7381` (4,61:1) | `#8BA0AB` (6,5:1) |
| `--border` | Décorative | `#D5DEE5` | `#22404F` |
| `--border-strong` | Champs, contrôles (≥ 3:1) | `#7E909C` (3,08:1) | `#5E7A88` (3,89:1) |
| `--accent` | Remplissage de marque | `#53DAC0` (sur bleu nuit) | `#53DAC0` |
| `--accent-ink` / `--link` | Texte d'accent | `#0A6B5C` (5,98:1) | `#8FE8D6` |
| `--focus` | Anneau de focus | `#0A6B5C` | `#53DAC0` |
| `--obs` | **Observé** | `#102C3C` | `#E9F1F3` |
| `--fc` | **Médiane prédite** | `#0B7F6D` | `#53DAC0` (10,3:1) |
| `--fc-band` | Fond de l'intervalle | `#CFF5ED` | `#1E4A50` |
| `--fc-hatch` | Hachures de l'intervalle | `#2E9E89` | `#3FB8A1` |
| `--now` | Ligne du pli | `#102C3C` | `#E9F1F3` |
| `--gap-hatch` | Trous | `#7E909C` | `#5E7A88` |
| `--gridline` | Grille | `#E3E9EE` | `#1B3442` |
| `--typical` | Plage habituelle | `#E3E9EE` | `#16303D` |
| `--stale-*` | Périmé : encre / fond / trait | `#8A5300` / `#FFF3DC` / `#E0A64B` | `#F2B356` / `#2A2414` / `#B9822F` |
| `--abstain-*` | Abstention | `#545A84` / `#EEEFF8` | `#AEB2E3` / `#1E2238` |
| `--verified-*` | Vérifiée | `#0A6B5C` / `#E3F4EF` | `#53DAC0` / `#0F2E2A` |
| `--pending-*` | En attente | `#556672` / `#EDF1F4` | `#9DB0BA` / `#14252F` |
| `--outside-*` | Hors intervalle, conflit | `#A3401C` / `#FBECE5` | `#F28C64` / `#2E1C16` |
| `--missing-ink` | Manquante | `#5E7381` | `#8BA0AB` |

Tous les couples texte/fond ci-dessus ont été mesurés à **4,5:1 ou plus**. Les éléments non textuels (traits, hachures, bordures de contrôle) ont été mesurés à **3:1 ou plus**.

### 5.4 États : libellé, icône, motif, couleur

Ces états sont rendus par un composant unique, `<StatusTag kind="…">`. L'icône et le libellé sont toujours présents ; la couleur vient en renfort.

| Famille | État | Libellé fr-CA | Icône lucide | Motif ou forme | Couleurs |
|---|---|---|---|---|---|
| Fraîcheur | À jour | « À jour · il y a ## min » | `Radio` | point plein **neutre** (encre) | encre sur `surface-sunken` (**plus de vert**) |
| | Périmé | « Périmé · aucun relevé depuis 2 h 10 » | `ClockAlert` | bordure en tirets, hachures ambre sur la piste | ambre |
| | Sans relevé | « Aucun relevé publié » | `CircleDashed` | contour pointillé | ardoise |
| | Source indisponible | « Lecture impossible · réessai à 14 h 30 » | `Unplug` | contour plein | ardoise |
| Prévision | Scellée | « Scellée · échéance 16 h 52 » | `LockKeyhole` | lame hachurée turquoise | fjord |
| | Expérimental | « Expérimental, non qualifié » | `FlaskConical` | étiquette **en contour** | encre-700 sur transparent |
| | Qualifié | « Qualifié · site, cible, horizon » | `BadgeCheck` | étiquette **pleine** | craie sur encre-900 |
| | Abstention | « Abstention · ‹motif› » | `CircleSlash` | lame vide en tirets, barrée | lavande |
| | Synthétique | « Synthétique, démonstration logicielle » | `FlaskConical` + bandeau rayé | rayures à −45° | encre inversée |
| Évaluation | En attente | « En attente du relevé (grâce jusqu'à ‹date›) » | `Hourglass` | point creux | ardoise |
| | Vérifiée | « Vérifiée · relevé de 17 h 04 (écart 4 min) » | `Stamp` | tampon | fjord-700 |
| | Manquante | « Manquante · aucun relevé dans la tolérance » | `CircleDashed` | contour pointillé | encre-600 |
| | Invalide | « Invalide · valeur publiée inexploitable » | `Ban` | contour | ambre |
| | Conflit | « Conflit · relevé déjà rapproché » | `TriangleAlert` | contour | cuivre |
| Issue | Dans l'intervalle | « Dans l'intervalle 80 % » | | **● disque plein** | encre |
| | Hors intervalle | « Hors intervalle (au-dessus / au-dessous) » | | **○ anneau** + flèche vers le haut ou le bas | cuivre |
| Source | Cycle | documentée, téléchargée, analysée, droits vérifiés, puis **qualifiée** ; *écartée*, *en attente*, *bloquée* | `ListChecks` | étapes numérotées | encre / fjord-700 pour l'étape franchie |

### 5.5 Typographie

**Familles** (toutes sous licence OFL 1.1, auto-hébergées par Fontsource) :

| Usage | Famille | Paquet | Notes |
|---|---|---|---|
| Texte et titres | **DM Sans Variable** | `@fontsource-variable/dm-sans` (déjà installé) | Importer **`opsz.css`** au lieu de `index.css` : axes `opsz` 9–40 et `wght` 100–1000, vérifiés dans les fichiers. `font-optical-sizing: auto` affine les grands titres. |
| Chiffres, heures, empreintes, identifiants | **DM Mono** (400, 500) | `@fontsource/dm-mono` | Même fonderie (Colophon) que DM Sans. Chasse fixe, donc chiffres tabulaires d'office. Statique (Fontsource : 300, 400, 500 et italiques). |
| *Variante* si une graisse variable est souhaitée | JetBrains Mono Variable | `@fontsource-variable/jetbrains-mono` | `wght` 100–800. |
| *Variante* | Geist Mono Variable | `@fontsource-variable/geist-mono` | `wght` 100–900. |

> **Constat vérifié.** `dm-sans-latin-*-normal.woff2` ne déclare pas `tnum` : `font-variant-numeric: tabular-nums` est **sans effet** sur DM Sans. Toutes les valeurs mesurées passent donc en `--font-mono`.

**Échelle** (base de 16 px, rem). **Aucun texte sous 12 px.**

| Token | Taille / interligne | Famille / graisse | Usage |
|---|---|---|---|
| `--t-eyebrow` | 12 / 16, `letter-spacing: .08em`, majuscules | Sans 600 | Verbe de section (« OBSERVER »), étiquettes de groupe |
| `--t-xs` | 12 / 16 | Sans 500 | Axes, légendes, mentions |
| `--t-sm` | 13 / 20 | Sans 400 | Métadonnées, infobulles |
| `--t-md` | 15 / 24 | Sans 400 | Corps de texte |
| `--t-lg` | 17 / 24 | Sans 600 | Titre de bloc (h3) |
| `--t-xl` | 22 / 28 | Sans 600, `-0.01em` | Titre de section (h2) |
| `--t-2xl` | `clamp(28px, 1.2rem + 1.6vw, 36px)` / 1.15 | Sans 600, `-0.02em` | Titre de page (h1) |
| `--n-xl` | `clamp(36px, 1.6rem + 2vw, 48px)` / 1 | **Mono 500**, `-0.02em` | Valeur principale (piste, fiche) |
| `--n-lg` | 28 / 32 | Mono 500 | Valeurs secondaires, issues de la preuve |
| `--n-md` | 18 / 24 | Mono 400 | Tableaux de preuve, q10/q50/q90 |
| `--n-sm` | 13 / 20 | Mono 400 | Heures, empreintes, identifiants, axes temporels |

**Règles :**
- Le H1 passe de `-0.055em` à `-0.02em`.
- Marque textuelle « Fluxivance » : DM Sans 600, `opsz` 40, `-0.02em`.
- Les unités se composent en Sans, en taille réduite, avec une espace insécable : `##` + ` ` + « patients ». En fr-CA : `##,# %` (espace insécable avant %), `14 h 05`, `1 234`.

### 5.6 Espacements, grille, rayons, bordures, ombres

| Famille | Tokens |
|---|---|
| Espacements (base 4) | `--sp-1: 4px` · `--sp-2: 8px` · `--sp-3: 12px` · `--sp-4: 16px` · `--sp-5: 20px` · `--sp-6: 24px` · `--sp-8: 32px` · `--sp-10: 40px` · `--sp-12: 48px` · `--sp-16: 64px` |
| Grille | Bureau : 12 colonnes, `--content-max: 1360px`, `--gutter: clamp(16px, 2vw, 32px)`. Tablette : 8 colonnes. Mobile : 4 colonnes, marges de 16 px. |
| Hauteurs | `--header-h: 56px` · `--battement-h: 32px` · `--bottombar-h: 64px` (+ `env(safe-area-inset-bottom)`) · cible tactile minimale 44 × 44 px |
| Rayons (« instrument » : angles nets) | `--r-xs: 2px` (jauges, repères) · `--r-sm: 4px` (étiquettes, champs, boutons) · `--r-md: 6px` (panneaux) · `--r-lg: 10px` (tiroirs, fiche de preuve) · `--r-pill: 999px` (bascules segmentées uniquement) |
| Bordures | `--bw: 1px` · `--bw-strong: 2px` (ligne du pli, focus, onglet actif) |
| Ombres (clair) | `--sh-1: 0 1px 0 rgb(16 44 60 / .06)` · `--sh-2: 0 1px 2px rgb(16 44 60 / .08), 0 6px 16px -8px rgb(16 44 60 / .18)` · `--sh-overlay: 0 16px 40px -12px rgb(8 22 30 / .35)` |
| Ombres (sombre) | Pas d'ombre. Élévation = `--surface-raised` + `--border`. |
| Plans (z) | `--z-header: 20` · `--z-drawer: 40` · `--z-toast: 50` · `--z-skip: 60` |

### 5.7 Mouvement

| Token | Valeur | Usage |
|---|---|---|
| `--dur-1` | 80 ms | Survol, pression |
| `--dur-2` | 140 ms | Apparition d'étiquette, tampon |
| `--dur-3` | 220 ms | Tiroirs, onglets, nouveau battement |
| `--dur-4` | 360 ms | Agrafe d'écart, estompage des hachures |
| `--dur-5` | 600 ms | **Glissement du pli** à l'arrivée d'un relevé |
| `--ease-standard` | `cubic-bezier(.2, 0, 0, 1)` | Par défaut |
| `--ease-out` | `cubic-bezier(0, 0, .2, 1)` | Entrées |
| `--ease-in` | `cubic-bezier(.4, 0, 1, 1)` | Sorties |

**Mouvements nommés :**
- **Glissement du pli** : la ligne du pli et la zone scellée avancent de 600 ms vers le nouveau relevé.
- **Décachetage** : les hachures passent de 100 à 35 % d'opacité (360 ms). L'agrafe se dessine du q50 vers l'observé (360 ms). Le tampon « Vérifiée » apparaît (opacité 0 puis 1, échelle .96 puis 1, 140 ms).
- **Battement** : un nouveau trait s'ajoute (fondu en 220 ms). **Aucune pulsation en boucle**, pas même un point « en direct ».
- **Nouvelle valeur** : le chiffre change **instantanément**, sans compteur animé. Un soulignement de 2 px marque la valeur pendant 1,2 s, et `aria-live="polite"` annonce « Nouveau relevé : ‹site›, ‹heure› ».

**Interdits :** jitter, pulsation infinie, défilement automatique, compteurs animés.

**`prefers-reduced-motion: reduce`** : toutes les durées à 0 ms, `animation: false` dans ECharts, aucune transformation ; les changements d'état restent annoncés.

### 5.8 Fichier de tokens CSS (prêt à coder)

```css
/* src/design/tokens.css, direction « Pli cacheté »
   Polices à importer dans main.tsx :
   import "@fontsource-variable/dm-sans/opsz.css";
   import "@fontsource/dm-mono/400.css";
   import "@fontsource/dm-mono/500.css";                                   */
:root {
  color-scheme: light;
  /* Primitives */
  --encre-0:#FFFFFF; --encre-50:#F5F7FA; --encre-100:#EDF1F5; --encre-150:#E3E9EE;
  --encre-200:#D5DEE5; --encre-300:#B9C7D0; --encre-400:#8FA2AE; --encre-500:#7E909C;
  --encre-600:#5E7381; --encre-700:#4A6170; --encre-800:#22404F; --encre-900:#102C3C;
  --encre-925:#0F2230; --encre-950:#0B1A23;
  --craie-100:#E9F1F3; --craie-300:#A7BAC3; --craie-500:#8BA0AB;
  --fjord-50:#EEF8F6; --fjord-100:#CFF5ED; --fjord-300:#8FE8D6; --fjord-400:#53DAC0;
  --fjord-450:#3FB8A1; --fjord-500:#2E9E89; --fjord-600:#0B7F6D; --fjord-700:#0A6B5C;

  /* Surfaces et texte */
  --bg:var(--encre-50); --surface:var(--encre-0); --surface-sunken:var(--encre-100);
  --surface-raised:var(--encre-0); --surface-sealed:var(--fjord-50);
  --surface-header:var(--encre-900);
  --text:var(--encre-900); --text-muted:var(--encre-700); --text-subtle:var(--encre-600);
  --text-on-header:var(--craie-100); --text-on-header-muted:var(--craie-300);
  --border:var(--encre-200); --border-strong:var(--encre-500);
  --accent:var(--fjord-400); --accent-ink:var(--fjord-700); --link:var(--fjord-700);
  --focus:var(--fjord-700); --focus-on-header:var(--fjord-400);

  /* Données */
  --obs:var(--encre-900); --fc:var(--fjord-600); --fc-band:var(--fjord-100);
  --fc-hatch:var(--fjord-500); --now:var(--encre-900); --gap-hatch:var(--encre-500);
  --gridline:var(--encre-150); --axis:var(--encre-600); --typical:var(--encre-150);

  /* États */
  --stale-ink:#8A5300; --stale-bg:#FFF3DC; --stale-line:#E0A64B;
  --abstain-ink:#545A84; --abstain-bg:#EEEFF8;
  --verified-ink:var(--fjord-700); --verified-bg:#E3F4EF;
  --pending-ink:#556672; --pending-bg:#EDF1F4;
  --outside-ink:#A3401C; --outside-bg:#FBECE5;
  --missing-ink:var(--encre-600);

  /* Sites : ordre géographique, jamais par valeur */
  --site-1:#2A5DB0; --site-2:#9C5A12; --site-3:#C0306A; --site-4:#6B4E2E; --site-5:#6A5A8E;

  /* Typographie */
  --font-sans:"DM Sans Variable","Segoe UI",system-ui,sans-serif;
  --font-mono:"DM Mono","Cascadia Mono",ui-monospace,Consolas,monospace;
  --t-xs:.75rem; --t-sm:.8125rem; --t-md:.9375rem; --t-lg:1.0625rem; --t-xl:1.375rem;
  --t-2xl:clamp(1.75rem, 1.2rem + 1.6vw, 2.25rem);
  --n-xl:clamp(2.25rem, 1.6rem + 2vw, 3rem); --n-lg:1.75rem; --n-md:1.125rem; --n-sm:.8125rem;

  /* Espace, forme, profondeur */
  --sp-1:4px; --sp-2:8px; --sp-3:12px; --sp-4:16px; --sp-5:20px; --sp-6:24px;
  --sp-8:32px; --sp-10:40px; --sp-12:48px; --sp-16:64px;
  --r-xs:2px; --r-sm:4px; --r-md:6px; --r-lg:10px; --r-pill:999px;
  --bw:1px; --bw-strong:2px;
  --sh-1:0 1px 0 rgb(16 44 60 / .06);
  --sh-2:0 1px 2px rgb(16 44 60 / .08), 0 6px 16px -8px rgb(16 44 60 / .18);
  --sh-overlay:0 16px 40px -12px rgb(8 22 30 / .35);
  --header-h:56px; --battement-h:32px; --bottombar-h:64px;
  --content-max:1360px; --gutter:clamp(16px, 2vw, 32px);

  /* Mouvement */
  --dur-1:80ms; --dur-2:140ms; --dur-3:220ms; --dur-4:360ms; --dur-5:600ms;
  --ease-standard:cubic-bezier(.2,0,0,1); --ease-out:cubic-bezier(0,0,.2,1); --ease-in:cubic-bezier(.4,0,1,1);
}

/* Sombre : data-theme est posé sur <html> avant le rendu (voir la note ci-dessous) */
:root[data-theme="dark"] {
  color-scheme: dark;
  --bg:var(--encre-950); --surface:var(--encre-925); --surface-sunken:#08141B;
  --surface-raised:var(--encre-900); --surface-sealed:#0E2A2F; --surface-header:var(--encre-950);
  --text:var(--craie-100); --text-muted:var(--craie-300); --text-subtle:var(--craie-500);
  --border:var(--encre-800); --border-strong:#5E7A88;
  --accent-ink:var(--fjord-400); --link:var(--fjord-300); --focus:var(--fjord-400);
  --obs:var(--craie-100); --fc:var(--fjord-400); --fc-band:#1E4A50; --fc-hatch:var(--fjord-450);
  --now:var(--craie-100); --gap-hatch:#5E7A88; --gridline:#1B3442; --axis:var(--craie-500); --typical:#16303D;
  --stale-ink:#F2B356; --stale-bg:#2A2414; --stale-line:#B9822F;
  --abstain-ink:#AEB2E3; --abstain-bg:#1E2238;
  --verified-ink:var(--fjord-400); --verified-bg:#0F2E2A;
  --pending-ink:#9DB0BA; --pending-bg:#14252F;
  --outside-ink:#F28C64; --outside-bg:#2E1C16; --missing-ink:var(--craie-500);
  --site-1:#86A9F2; --site-2:#D9A05B; --site-3:#F27FAE; --site-4:#C9AE8F; --site-5:#B7A6E8;
  --sh-1:none; --sh-2:none; --sh-overlay:0 0 0 1px var(--border);
}

@media (prefers-reduced-motion: reduce) {
  :root { --dur-1:0ms; --dur-2:0ms; --dur-3:0ms; --dur-4:0ms; --dur-5:0ms; }
  *, *::before, *::after { animation: none !important; transition: none !important; scroll-behavior: auto !important; }
}

/* Usages de base */
body { background:var(--bg); color:var(--text); font:400 var(--t-md)/1.6 var(--font-sans); font-optical-sizing:auto; }
.num, time, code, .hash { font-family:var(--font-mono); font-variant-numeric:tabular-nums slashed-zero; }
:focus-visible { outline:var(--bw-strong) solid var(--focus); outline-offset:2px; }
.header :focus-visible { outline-color:var(--focus-on-header); }
```

> **Note sur le thème sombre.** Pour éviter de dupliquer le bloc, un petit script exécuté avant le rendu (dans `index.html`) pose `data-theme` sur `<html>`. Il lit d'abord le choix enregistré dans `localStorage`, puis `matchMedia('(prefers-color-scheme: dark)')`, et suit ensuite les changements de préférence système tant que l'utilisateur n'a rien choisi. Le CSS ne dépend alors que de `[data-theme="dark"]`, et `useTheme()` appelle `chart.setTheme("fluxivance-dark" | "fluxivance-light")` sur chaque instance ECharts.
>
> ```html
> <script>(function(){var s=localStorage.getItem("fx-theme");var d=s?s==="dark":matchMedia("(prefers-color-scheme: dark)").matches;document.documentElement.dataset.theme=d?"dark":"light";})();</script>
> ```

### 5.9 Tokens côté ECharts (`src/design/chartTokens.ts`)

Le canevas d'ECharts ne lit pas les variables CSS. On exporte donc des valeurs identiques, et l'on change de thème avec `chart.setTheme()`, la bascule dynamique d'ECharts 6.

```ts
// src/design/chartTokens.ts
export type Mode = "light" | "dark";
export const chartTokens = {
  light: {
    text: "#102C3C", muted: "#4A6170", subtle: "#5E7381", grid: "#E3E9EE", axis: "#5E7381",
    surface: "#FFFFFF", sealed: "#EEF8F6", obs: "#102C3C", fc: "#0B7F6D", fcBand: "#CFF5ED",
    fcHatch: "#2E9E89", gapHatch: "#7E909C", typical: "#E3E9EE", staleLine: "#E0A64B",
    outside: "#A3401C", abstain: "#545A84",
    sites: ["#2A5DB0", "#9C5A12", "#C0306A", "#6B4E2E", "#6A5A8E"],
  },
  dark: {
    text: "#E9F1F3", muted: "#A7BAC3", subtle: "#8BA0AB", grid: "#1B3442", axis: "#8BA0AB",
    surface: "#0F2230", sealed: "#0E2A2F", obs: "#E9F1F3", fc: "#53DAC0", fcBand: "#1E4A50",
    fcHatch: "#3FB8A1", gapHatch: "#5E7A88", typical: "#16303D", staleLine: "#B9822F",
    outside: "#F28C64", abstain: "#AEB2E3",
    sites: ["#86A9F2", "#D9A05B", "#F27FAE", "#C9AE8F", "#B7A6E8"],
  },
} as const;
export const siteSymbols = ["circle", "rect", "triangle", "diamond", "pin"] as const;
export type ChartTokens = (typeof chartTokens)[Mode];

// Enregistrement unique des thèmes (src/design/echartsTheme.ts)
import * as echarts from "echarts/core";
for (const mode of ["light", "dark"] as const) {
  const t = chartTokens[mode];
  echarts.registerTheme("fluxivance-" + mode, {
    color: t.sites,
    backgroundColor: "transparent",
    textStyle: { fontFamily: "DM Sans Variable, sans-serif", color: t.muted },
    categoryAxis: { axisLine: { lineStyle: { color: t.grid } }, axisLabel: { color: t.axis } },
    valueAxis: { splitLine: { lineStyle: { color: t.grid } }, axisLabel: { color: t.axis, fontFamily: "DM Mono" } },
    timeAxis: { axisLine: { lineStyle: { color: t.grid } }, axisLabel: { color: t.axis, fontFamily: "DM Mono" } },
  });
}
```

---

## 6. Navigation et mise en page

### 6.1 Pourquoi retirer la barre latérale

- Avec quatre verbes, la navigation principale tient sur une ligne. La barre latérale, signe distinctif des gabarits d'administration, ne s'impose plus.
- Les séries temporelles gagnent environ 224 px de largeur, soit à peu près 20 % de plus.
- La devise devient la navigation : la marque *est* l'architecture.
- Sur mobile, une barre d'onglets en bas rend visibles les 4 destinations. Le tiroir et son hamburger les cachaient.

### 6.2 Architecture de l'information

```text
Observer
  ├─ Territoire (accueil) ............................ #/                      (#/sites redirige ici)
  └─ Établissement ................................... #/observer/:site        (onglets : Relevés · Profils · Prévisions · Preuves · Provenance)
Comprendre
  ├─ Profils horaires (3 sites) ...................... #/comprendre/profils
  └─ Contexte (calendrier, fériés, météo qualifiée) .. #/comprendre/contexte   (#/contexte redirige ici)
Anticiper
  └─ Prévisions ...................................... #/anticiper?site=&metric=&h=      (#/previsions redirige ici)
Vérifier
  ├─ Validation ...................................... #/verifier?site=&metric=&h=&periode=&version=   (#/validation redirige ici)
  ├─ Registre des preuves ............................ #/verifier/preuves
  ├─ Fiche de preuve ................................. #/verifier/preuves/:forecastId
  └─ Sources de données .............................. #/verifier/sources     (#/sources redirige ici)
Transversal
  ├─ Interroger (assistant) .......................... panneau (Ctrl+K ou « / ») et #/interroger plein écran
  └─ Administration .................................. #/administration      (lien de pied de page)
```

Tout l'état de vue (site, indicateur, horizon, période, échelle, vue tableau, instant de rejeu) vit dans l'URL, comme le partage de configuration d'OWID. Un lien rouvre donc exactement la même vue.

### 6.3 Bureau (≥ 1024 px)

```text
┌──────────────────────────────────────────────────────────────────────────────────────────────────┐
│ ◧ Fluxivance │ Observer   Comprendre   Anticiper   Vérifier │ Saguenay ▾ │ ◷ Maintenant ▾ │ ⌕ Interroger │ ◐ │ <- en-tête 56 px, bleu nuit
│              │ ▔▔▔▔▔▔▔▔ (soulignement turquoise 2 px)     │            │                │  Ctrl+K      │   │
├──────────────────────────────────────────────────────────────────────────────────────────────────┤
│ ▮▮▮▮▮▮▮▮▮▮▮▮▯▯░░▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮  Relevé MSSS 13 h 52 · il y a ## min   Collecte 14 h 15 · prochaine 14 h 30 │ <- Battement 32 px
├──────────────────────────────────────────────────────────────────────────────────────────────────┤
│  OBSERVER                                                                                         │
│  Territoire de Saguenay                                     [onglets locaux éventuels]           │
│  ...contenu (max 1360 px, 12 colonnes)...                                                        │
├──────────────────────────────────────────────────────────────────────────────────────────────────┤
│ Données : MSSS via patient.quebec · CC BY 4.0  · Observatoire indépendant, sans affiliation.     │
│ Ne sert pas à choisir un lieu de soins. Urgence : 911 · Info-Santé : 811.   Sources · Administration · Thème │
└──────────────────────────────────────────────────────────────────────────────────────────────────┘
```

- **En-tête** : fond `--surface-header` (bleu nuit, la racine de marque), texte craie, verbe actif souligné en turquoise. Le sélecteur de territoire et la **règle de temps** (§ 8.9) sont toujours visibles.
- **Battement** (§ 8.5) : la seule source de vérité globale pour la fraîcheur. Il remplace la pastille « Collecte opérationnelle », la date du jour et la note « Relevé le plus récent ».
- **Pas de fil d'Ariane** sur les pages de premier niveau. Il n'apparaît qu'en profondeur (Vérifier › Registre des preuves › Preuve 7f3a…).
- **Pied de page permanent** : attribution, indépendance, avertissement non médical. Les numéros 911 et 811 sont à valider par l'équipe (§ 14).

### 6.4 Mobile (< 760 px)

```text
┌────────────────────────────────┐
│ ◧ Fluxivance    Saguenay ▾  ◐  │ <- 48 px
│ ▮▮▮▮▮▯░▮▮▮  MSSS 13 h 52       │ <- Battement compact (12 derniers créneaux)
│ il y a ## min                  │
├────────────────────────────────┤
│  OBSERVER                      │
│  ...contenu à 1 colonne...     │
│                                │
├────────────────────────────────┤
│ ◉ Observer ◌ Comprendre ◌ Anticiper ◌ Vérifier  ⌕ │ <- barre d'onglets 64 px + zone sûre
└────────────────────────────────┘
```

- La barre d'onglets compte 5 entrées au plus. « ⌕ » ouvre « Interroger » en feuille plein écran.
- La règle de temps passe dans un menu « ⋯ » de l'en-tête.
- Les sous-sections (par exemple Vérifier : Validation · Preuves · Sources) deviennent des onglets défilants en haut de page.

### 6.5 Raccourcis clavier

Ils sont optionnels, désactivables et inactifs quand le focus est dans un champ.

- `Ctrl+K` ou `/` : Interroger.
- `g` puis `o`, `c`, `a` ou `v` : aller à un verbe.
- `t` : basculer graphique/tableau.
- `[` et `]` : relevé précédent ou suivant dans un graphique focalisé.
- `Échap` : fermer un panneau.

Une aide s'affiche avec `?`.

---

## 7. Écrans

Chaque écran a quatre états conçus :
- **chargement** : gabarit statique au format final, sans effet de scintillement ;
- **vide** : explication et prochaine étape ;
- **erreur** : ce qui a échoué et quand une nouvelle tentative aura lieu ;
- **périmé** : âge exact et seuil.

Le rafraîchissement suit le principe *stale-while-revalidate* : les données précédentes restent affichées pendant le rechargement (voir D8 et § 12).

### 7.1 Observer › Territoire (accueil) : « Pistes du territoire »

**Objectif.** Voir en un coup d'œil, pour chaque site, le dernier relevé, sa fraîcheur, la forme des 24 dernières heures et ce qui est scellé. Le tout côte à côte, dans l'ordre géographique, sans classement.

```text
OBSERVER
Territoire de Saguenay
Trois urgences suivies, présentées dans l'ordre géographique (d'ouest en est). Relevés publics agrégés, sans classement.

Indicateur  (●) En attente d'un médecin  ( ) Patients présents  ( ) Occupation des civières
Fenêtre     [ 24 h | 7 j ]          Échelle  [ commune | propre ]          [ Graphique | Tableau ]

            observé · 24 dernières heures                                      ┆ pli ┆ anticipé
┌──────────────────────┬───────────────────────────────────────────────────────┬──────────────────┬─────────────────┐
│ ● JONQUIÈRE          │ ##┤                                                   ┆ ┌┐    ┌┐   ┌┐   │ EN ATTENTE      │
│ Hôpital de Jonquière │   │        ╱‾╲          ░░░░          ╱‾‾╲__╱‾●       ┆ │▨│   │▨│  │▨│   │ ## patients     │
│ ◉ À jour · 13 h 52   │   │ ___╱‾‾╲╱   ╲___╱‾╲_░░░░___╱‾╲___╱                ┆ └┘   │▨│  │▨│   │ +## en 3 h      │
│   il y a ## min      │  0┼────────────┬──────────────┬─────────────┬────────┆ +1 h └┘ +3 h └┘+6 h│ Présents ##     │
│                      │   18 h         00 h           06 h          12 h     ┆ Scellée 14 h 03  │ Occup. ##,# %   │
│                      │              ^ « Aucun relevé 02 h–05 h »             ┆                  │ ▬▬▬▬▬▬▬▬▮▨▨     │
│                      │                                                       ┆                  │ Ouvrir la fiche ›│
├──────────────────────┼───────────────────────────────────────────────────────┼──────────────────┼─────────────────┤
│ ■ CHICOUTIMI         │  …même gabarit…                                       ┆ ◌ Abstention     │ …               │
│ ◉ À jour · 13 h 52   │                                                       ┆ historique       │                 │
│                      │                                                       ┆ insuffisant      │                 │
├──────────────────────┼───────────────────────────────────────────────────────┼──────────────────┼─────────────────┤
│ ▲ LA BAIE            │ …tracé…  ╱‾●░░░░░░░░░░░░░░░░░░░░░░░░ (hachures ambre jusqu'au pli) ┆                  │ ## patients     │
│ ◔ Périmé · 2 h 10    │                     « Sans nouveau relevé depuis 11 h 42 »     ┆                  │ relevé 11 h 42  │
└──────────────────────┴───────────────────────────────────────────────────────┴──────────────────┴─────────────────┘
── Observé (relevés MSSS)   ┅ Médiane prédite   ▨ Intervalle 80 % (q10–q90)   ░ Aucun relevé   ┆ Dernier relevé

REPÈRES DU JOUR  Samedi 6 décembre 2026 · Hiver · aucun jour férié · Heure normale de l'Est (UTC−5) · prochain férié : 25 déc.

REGISTRE EN BREF  Aucune prévision réelle émise. Archive en cours depuis le 3 déc. 2026 : ## jours.
                  Revue G1 : journaux, lacunes, couverture par site. [Voir l'avancement ›]  [Démonstration synthétique ›]
```

**Composants.** Piste (§ 8.1), StatusTag de fraîcheur, Jauge à débordement (§ 8.6), Repères (calendrier), carte « Registre en bref ».

**Micro-interactions :**
- **Survol ou focus d'une piste** : curseur vertical partagé par **toutes les pistes** à la même heure, pour comparer des formes à un instant donné sans classer. Infobulle par piste : « Jonquière · 09 h 52 HNE (14 h 52 UTC) · ## patients en attente · révision 1 ».
- **Changer d'indicateur** : bascule synchronisée de toutes les pistes. Les jauges ne s'affichent que pour l'occupation.
- **Échelle commune par défaut**, pour l'honnêteté visuelle (« aligner les échelles » d'OWID). Le maximum est écrit sur chaque piste.
- **Nouveau relevé** : glissement du pli de 600 ms, nouveau trait dans le Battement, soulignement de la valeur et annonce `aria-live`.
- **Clic sur la zone scellée** : ouvre Anticiper sur ce site. **Clic sur une lame** : ouvre la fiche de preuve.

**Mobile.** Une carte par site, en pile, dans le même ordre :

```text
● Jonquière                       ◉ À jour
## en attente      +## en 3 h     13 h 52
╱‾╲__╱‾●┆ ▨ ▨ ▨                   (piste 64 px)
Présents ##  ·  Occupation ##,# %  ▬▬▬▮▨
```

**Conformité au cahier.** Le contenu exigé est intégralement présent : présents, attente, occupation, heure du relevé, état de la source. Seule la forme change (des rangées plutôt que des « cartes »). Si l'équipe considère le mot « cartes » du cahier comme contraignant, consigner ce choix dans un ADR.

**Supprimé.** La mini-carte des sites. Elle est déplacée sans valeurs vers Sources › Périmètre, uniquement pour documenter la configuration du territoire.

### 7.2 Observer › Établissement

```text
OBSERVER › Jonquière
● Hôpital et centre de réadaptation de Jonquière                         ◉ À jour · relevé 13 h 52 · il y a ## min
Permis 51224541 · Service d'urgence · Saguenay                            [Ouvrir la provenance du relevé ›]

┌ EN ATTENTE D'UN MÉDECIN ─┬ PATIENTS PRÉSENTS ───┬ OCCUPATION DES CIVIÈRES ────────────────────┬ SÉJOURS ──────────────┐
│ ##                       │ ##                   │ ##,# %                                      │ > 24 h  ##            │
│ patients                 │ patients             │ ▬▬▬▬▬▬▬▬▬▬▬▬▬▬┃▨▨▨▨                           │ > 48 h  ##            │
│ +## en 3 h (10 h 52 ->)   │ −## en 3 h           │ 0      50     100 %  capacité fonctionnelle │ Durée moy. ## h ## *  │
└──────────────────────────┴──────────────────────┴─────────────────────────────────────────────┴───────────────────────┘
 * Affiché seulement si l'API expose l'indicateur ; sinon « Non publié par la source ».

[ Relevés ] [ Profils ] [ Prévisions ] [ Preuves ] [ Provenance ]
──────────
Indicateur ▾   Période [ 24 h | 7 j | 30 j ]   (30 j désactivé : « ## jours d'archive disponibles »)   [Graphique|Tableau]  [Exporter ▾]
┌──────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ ## ┤                                         Férié ┆                                          ┆ pli     │
│    │      ╱‾╲          ░░░░░          ╱‾‾╲         ┆      ╱‾╲    r                             ┆ 13 h 52 │
│ ## ┤ ___╱   ╲__╱‾╲____░░░░░____╱‾‾╲╱    ╲___╱‾‾╲__┆_____╱   ╲___●────────────────────────────┆         │
│    │ ┄┄┄┄┄┄┄┄┄ habituel à cette heure (P25–P75, ## jours) ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄  │
│  0 ┼───────┬───────┬───────┬───────┬───────┬───────┬───────┬───────                                  │
│      lun.   mar.    mer.    jeu.    ven.    sam.    dim.                                            │
└──────────────────────────────────────────────────────────────────────────────────────────────────────┘
Observations du 29 nov. 13 h 52 au 6 déc. 13 h 52 (HNE). ## relevés, ## heures sans relevé, ## révisions (r).
Source : MSSS via patient.quebec, CC BY 4.0 · Révision la plus récente affichée.
```

**Onglets :**
- **Relevés** : historique, trous hachurés, annotations (fériés, changement d'heure, révisions `r`), bande « habituel » (affichée seulement si l'archive le permet ; sinon « Plage habituelle disponible après ## semaines d'archive »), tableau et export.
- **Profils** : profil horaire (médiane et P25–P75 par heure locale), jours ouvrables et week-ends séparés, effectif *n* écrit sous chaque heure ; **Matrice de couverture** heure × jour (§ 8.7).
- **Prévisions** : l'écran Anticiper filtré sur le site.
- **Preuves** : le registre des preuves filtré sur le site.
- **Provenance** : `observed_at`, `known_at`, ingestion, révision, `raw_sha256` (avec sceau), drapeaux de qualité traduits, licence, lien vers la source.

**Export.** Le menu « Exporter » propose :
- CSV de la période ;
- manifeste : colonnes, fuseau, période, licence, empreinte du fichier ;
- PNG ou SVG du graphique (via `getDataURL` d'ECharts) ;
- lien de la vue.

### 7.3 Anticiper › Prévisions

```text
ANTICIPER
Prévisions scellées
Site [● Jonquière | ■ Chicoutimi | ▲ La Baie]   Indicateur ▾   Horizons [+1 h ok][+3 h ok][+6 h ok]
Statut du modèle : Expérimental, non qualifié pour ce site et cette cible.  Pourquoi ? ›

┌────────────────────────────────────────────────────────────────────────────┬───────────────────────────────┐
│ ## ┤                                               ┆ Dernier relevé 13 h 52   │ PRÉVISION EN COURS            │
│    │                                               ┆                ┌┐        │ (sceau)  Preuve 7f3a…e41a     │
│ ## ┤                                    ╱‾╲        ┆         ┌┐     │▨│       │ (verrou) Scellée à 14 h 03 HNE      │
│    │       ╱‾‾╲___╱‾╲___   ░░░   ╱‾‾╲╱   ╲__●──────┆  ┌┐   │▨│  ┅┅┤▨├┅      │ Cutoff : relevé de 13 h 52    │
│ ## ┤ ___╱‾‾╲          ‾╲___░░░__╱                  ┆ ┅┤▨├┅┅┅┤▨├┅┅┅│▨│       │ ─────────────────────────────  │
│    │                                               ┆  └┘   │▨│    └┘        │ Horizon  q10   q50   q90  Base │
│  0 ┼──────┬──────┬──────┬──────┬──────┬──────┬─────┆──┬─────└┘──────┬──     │ +1 h     ##    ##    ##   ##   │
│     00 h   04 h   08 h   12 h                      ┆ 15 h   17 h    20 h     │ +3 h     ##    ##    ##   ##   │
│                                                    ┆ +1 h   +3 h    +6 h     │ +6 h     ##    ##    ##   ##   │
│ ── Observé  ┅ Médiane prédite (q50)  ▨ Intervalle 80 % (q10–q90)  ░ Aucun relevé  ┆ Pli │ Base = baseline naïve       │
│ [ ] Afficher les prévisions décachetées des 48 dernières heures    [Tableau] [Exporter] │ Modèle ‹nom› ‹version›       │
└────────────────────────────────────────────────────────────────────────────┘ [Ouvrir la fiche de preuve ›]    │
                                                                              └───────────────────────────────┘
EN FRÉQUENCES (+3 h)   ○ ● ● ● ● ● ● ● ● ○   « Si l'intervalle est bien calibré, 8 relevés sur 10 tombent entre ## et ##. »
                       Couverture mesurée à ce jour : ## % (n = ##) -> Validation
```

**Règle d'honnêteté.** Les horizons sont discrets (+1, +3 et +6 h), donc l'éventail est dessiné en **lames séparées**, une par échéance. **Aucune surface ne relie les horizons**, car il n'existe pas de prévision à +2, +4 ou +5 h. Les tirets entre les médianes sont optionnels et désactivés par défaut. Si le modèle émet un jour des horizons horaires continus, la bande continue devient légitime.

**États de la zone scellée :**

| Situation | Rendu |
|---|---|
| **Avant G1** (situation actuelle) | Zone scellée vide, fond `--surface-sealed`, texte « Registre ouvert. Aucune prévision réelle n'a encore été émise. Les émissions commencent après la revue G1. » Avancement réel par site : jours d'archive, heures couvertes, lacunes, avec un lien vers la recette. Bouton « Voir la démonstration synthétique ». |
| **Abstention** | Lames remplacées par un cadre en tirets barré `CircleSlash` : « Abstention : historique continu insuffisant (## h disponibles, ## h requises) ». |
| **Synthétique** | Bandeau rayé non masquable (§ 8.11), filigrane « DONNÉES SYNTHÉTIQUES » dans le graphique, infobulles préfixées « Synthétique ». |
| **Périmé** | Si le dernier relevé a plus de 120 min, « Aucune nouvelle émission : la source est périmée depuis ## min » ; les lames déjà scellées restent visibles. |

**Micro-interactions :**
- Le survol d'une lame affiche q10, q50 et q90, la baseline, l'échéance et la mention « Scellée depuis ## min ».
- Le clic sur une lame ouvre la fiche de preuve.
- À l'échéance, le **décachetage** (§ 8.2) se joue : l'observé se pose et l'agrafe se dessine.

### 7.4 Vérifier › Validation

```text
VÉRIFIER
Validation prospective
Période [30 j ▾]  Site [● ■ ▲]  Indicateur ▾  Horizon [+1 | +3 | +6]  Saison ▾  Version ▾       [Rapport PDF] [CSV]

┌ RAPPROCHEMENT ─────────┐┌ ERREUR ABSOLUE MOYENNE ───────────┐┌ INTERVALLE 80 % ─────────────────┐┌ À PUBLIER AUSSI ─┐
│ ## % vérifiées         ││ Modèle    ##,#  [IC ##,#–##,#]    ││ Couverture ## % (n = ##)          ││ Abstentions ##   │
│ ## / ## éligibles      ││ Baseline  ##,#  (naïve saisonnière)││ ▕──[▒▒▒▒▒▒▒▒]──●──▏ cible 70–90 % ││ Manquantes  ##   │
│ ## en attente          ││ Écart     ##,#  -> gain NON démontré││ Sous q10 ## % · au-dessus q90 ## %││ Périmées    ##   │
│ ## manquantes · ## conflits│ (IC qui chevauche 0)            ││ (nominal 10 / 80 / 10)            ││ Conflits    ##   │
└────────────────────────┘└───────────────────────────────────┘└──────────────────────────────────┘└──────────────────┘

PRÉDIT VS OBSERVÉ : Jonquière · en attente · +3 h
┌─────────────────────────────────────────────────────────────────────────────────────────────────────┐
│  ▨▨▨▨▨▨▨▨▨▨▨▨▨▨▨▨▨▨▨▨▨▨▨▨▨   ▨▨▨▨▨▨▨▨▨▨▨▨▨▨▨  (bande continue : une prévision +3 h par heure cible)   │
│  ┅┅┅●┅┅┅┅●┅┅┅┅┅○^┅┅┅┅●┅┅┅┅┅┅●       ┅┅┅●┅┅┅┅┅●                                                 │
│  ── observé  ┅ q50  ▨ q10–q90  ● dans l'intervalle  ○ hors intervalle  │ agrafe = écart   ░ abstention│
└─────────────────────────────────────────────────────────────────────────────────────────────────────┘
ERREUR PAR HORIZON (modèle ■ vs baseline ▨)        │ COUVERTURE GLISSANTE (7 j), zone 70–90 % en fond
 +1 h  ■■■■■■ ##,#   ▨▨▨▨▨▨▨ ##,#                  │  ─────╲___╱‾‾‾‾╲____  (n écrit sous l'axe)
 +3 h  …                                            │
 +6 h  …                                            │
MATRICE HEURE × JOUR : couverture de l'intervalle (cases : ● dans, ○ hors, ░ non évaluable, · à venir)

REGISTRE DES ÉVALUATIONS  [filtre statut ▾]                                                               triable
│ Échéance        │ Site │ Horizon │ q10  q50  q90 │ Observé │ Écart │ Dans ? │ Statut      │              │
│ 6 déc. 16 h 52  │ ●    │ +3 h    │ ##   ##   ##  │ ##      │ +##   │ ●      │ ok Vérifiée  │ Preuve ›     │
│ 6 déc. 15 h 52  │ ●    │ +3 h    │ ##   ##   ##  │ —       │ —     │ —      │ (sablier) En attente│ Preuve ›     │
Les résultats défavorables sont publiés au même titre que les autres. Les calculs portent sur les mêmes cibles pour le modèle et la baseline.
```

**Règles :**
- *n* est toujours affiché. Un gain dont l'intervalle de confiance chevauche 0 est écrit « gain non démontré ».
- La couverture est comparée à la tolérance fixée à l'avance (70–90 %, à verrouiller avant le test).
- Le jeu de test verrouillé, une fois défini, est signalé par l'étiquette « Test verrouillé · ne sert ni à l'entraînement ni à la calibration ».

### 7.5 Vérifier › Fiche de preuve

C'est l'écran-phare. Il répond mot pour mot au critère de finalité du cahier : *ouvrir une prévision, vérifier qu'elle a été produite avant l'événement, comprendre ses entrées, voir la valeur publiée ensuite et reproduire le calcul de son erreur.*

```text
VÉRIFIER › Registre des preuves › Preuve 7f3a…e41a
┌────────────────────────────────────────────────────────────────────────┐┊┌──────────────────────────────┐
│ FICHE DE PREUVE                                                        │┊│        ┌──────────┐          │
│ Jonquière · Patients en attente d'un médecin · horizon +3 h            │┊│        │ (sceau)  │          │
│ Expérimental, non qualifié                                          │┊│        └──────────┘          │
│                                                                        │┊│ ╔══════════════════╗         │
│ 1  CHRONOLOGIE                                     ok ordre respecté    │┊│ ║  DÉCACHETÉE      ║ (tampon)│
│  ──●──────────●─────●───────────────────────┆──────────●──────●──     │┊│ ║  Vérifiée        ║         │
│   connu       cutoff émise                  échéance   publiée évaluée │┊│ ╚══════════════════╝         │
│   13 h 52     13 h 52 14 h 03               16 h 52    17 h 04 17 h 15 │┊│ Prédit   q50 ##              │
│  ok Émise 2 h 49 avant l'échéance (generated_at < target_at)            │┊│          [## – ##] 80 %      │
│  ok Toutes les entrées étaient connues au cutoff (known_at ≤ cutoff_at)  │┊│ Observé  ##                  │
│                                                                        │┊│ Écart    +## (obs − q50)     │
│ 2  CE QUI A ÉTÉ SCELLÉ                                                 │┊│ ● Dans l'intervalle          │
│  q10 ##   q50 ##   q90 ##   · baseline naïve ##                        │┊│ Baseline : écart +##         │
│  Modèle ‹nom› ‹version› · exécution ‹run_id› · instantané ‹sha court›  │┊│ ──────────────────────────── │
│                                                                        │┊│ [ Recalculer ici ]           │
│ 3  ENTRÉES CONNUES AU CUTOFF                                           │┊│ [ Télécharger la preuve JSON]│
│  │ Variable            │ Valeur │ Connue à  │ Source · révision │      │┊│ [ Imprimer / PDF ]           │
│  │ attente (t)         │ ##     │ 13 h 52   │ MSSS · r1        │      │┊│ [ Copier le lien ]           │
│  │ attente (t−1 h)     │ ##     │ 12 h 52   │ MSSS · r1        │      │┊└──────────────────────────────┘
│  │ jour férié          │ non    │ calendrier│ CNESST · v‹x›    │      │┊   ^ talon (sticky), séparé
│                                                                        │┊     par un pointillé
│ 4  CE QUI A ÉTÉ OBSERVÉ                                                │
│  ## patients · relevé MSSS observé 16 h 56 · connu 17 h 04 · révision 1 │
│  Écart à l'échéance : 4 min (tolérance ≤ 10 min) · brut sha256 9f2c…    │
│                                                                        │
│ 5  CALCUL DE L'ERREUR (reproductible)                                  │
│  erreur signée     = observé − q50 = ## − ## = +##                      │
│  erreur absolue    = |+##| = ##                                        │
│  dans l'intervalle : ## ≤ ## ≤ ##  -> oui                                │
│  baseline          : ## − ## = +##  -> |écart| ##                        │
│                                                                        │
│ 6  INTÉGRITÉ                                                           │
│  prévision  sha256 ‹64 car.› [copier]   instantané sha256 ‹…›           │
│  relevé brut sha256 ‹…›                 commit ‹…› · dépendances ‹…›    │
│  ▸ Comment vérifier une empreinte ? (sha256sum / Get-FileHash)          │
│                                                                        │
│ 7  RÈGLE DE RAPPROCHEMENT ET RÉVISIONS                                 │
│  en attente -> vérifiée ; manquante, invalide ou conflit après 24 h de grâce. │
│  Révisions d'évaluation (append-only) : r1 17 h 15 vérifiée · …          │
└────────────────────────────────────────────────────────────────────────┘
```

**Composants.** Chronologie de preuve (§ 8.3), Sceau d'empreinte (§ 8.4), Tampon, Dix pastilles (version « issue » : un repère indique où l'observation est tombée), tableau des entrées, bloc de calcul.

**Micro-interactions :**
- **« Recalculer ici »** : refait en JavaScript, à partir des valeurs affichées, l'erreur signée, l'erreur absolue, l'appartenance à l'intervalle et l'écart de la baseline. Résultat : « Identique au registre », ou un écart signalé en cuivre.
- **Copier une empreinte** : retour discret « Copiée ».
- **Survol d'un instant de la chronologie** : valeur UTC exacte, en ISO 8601.
- **Prévision non échue** : tampon « SCELLÉE », compte à rebours statique (« échéance dans 2 h 49 », mis à jour à la minute, sans animation), sections 4 et 5 grisées avec « Disponible après publication du relevé de 16 h 52 ».
- **Impression** : feuille A4 propre (`@media print`), talon en tête, empreintes complètes.

**Mobile.** Le talon passe en haut (sceau, tampon, trois chiffres), puis les sections se déplient en accordéon. La chronologie devient verticale.

### 7.6 Vérifier › Registre des preuves

C'est la liste filtrable de toutes les prévisions : échéance, site, indicateur, horizon, statut de prévision, statut d'évaluation, écart, dans l'intervalle, version. La ligne entière ouvre la fiche. Par défaut, le tri se fait **par échéance décroissante**, jamais par erreur. Un filtre rapide propose « Échues non vérifiées » et « Hors intervalle », car publier les échecs fait partie de la preuve.

### 7.7 Comprendre › Contexte et profils

```text
COMPRENDRE
Contexte du territoire
Semaine du 1er au 7 déc. 2026                                                     ◀ semaine ▶   [date ▾]
┌ lun. 1 ┬ mar. 2 ┬ mer. 3 ┬ jeu. 4 ┬ ven. 5 ┬ sam. 6 ┬ dim. 7 ┐
│        │        │ Début  │        │        │ Week-end│ Week-end│
│        │        │archive │        │        │        │        │
└────────┴────────┴────────┴────────┴────────┴────────┴────────┘
Repères : Hiver (déc.–fév.) · HNE (UTC−5) · prochain changement d'heure : ‹date› · fériés CNESST ›

VARIABLES DE CONTEXTE
│ Variable             │ État             │ Utilisée par les modèles │ Source / licence          │ Dernière lecture │
│ Calendrier, fériés   │ ok Qualifiée      │ Oui                      │ CNESST · règles locales   │ —                │
│ Météo (ECCC)         │ ◌ Non qualifiée  │ Non                      │ ECCC · à vérifier         │ —                │
│ Entraves routières   │ ◌ Écartée        │ Non · motif ›            │ Ville de Saguenay         │ —                │
« Une variable non qualifiée n'est ni affichée comme donnée ni utilisée par un modèle. »

PROFILS HORAIRES (petites séries alignées, une par site, même échelle)
 ● Jonquière   ▁▂▃▅▆▇▇▆▅▄▃▂  médiane et P25–P75 par heure locale · n = ## jours
 ■ Chicoutimi  …
 ▲ La Baie     …
 [Jours ouvrables | Week-ends]   « Profil descriptif de l'archive, ce n'est pas une prévision. »
```

Une variable désactivée n'a jamais de mini-graphique, seulement son état et son motif. Cela évite de faire croire qu'une donnée est exploitée.

### 7.8 Interroger : l'assistant comme « greffier »

```text
┌──────────────────────────────────────────────────────────────┬──────────────────────────────┐
│ INTERROGER LE REGISTRE                       [Plein écran] x │ PIÈCES (3)                    │
│ Questions types :                                            │ [1] Relevé · Jonquière        │
│ [Derniers relevés des trois sites] [Évolution sur 24 h]      │     13 h 52 · MSSS · r1       │
│ [Dernière prévision échue de Jonquière] [Couverture 30 j]    │     sha 9f2c… · Ouvrir ›      │
│                                                              │ [2] Historique · 08 h 52–13 h 52 │
│ Vous · Comment a évolué l'attente à Jonquière depuis ce matin ?│    ## relevés · 2 manquants  │
│                                                              │ [3] Preuve 7f3a…e41a          │
│ ◷ Lecture de l'historique (Jonquière, 6 h) ......... ok 0,4 s │                               │
│ ◷ Calcul de la variation ........................... ok       │                               │
│                                                              │                               │
│ Registre · Entre 08 h 52 et 13 h 52, le nombre de patients   │                               │
│ en attente est passé de ## à ## [1][2]. Les relevés de 10 h  │                               │
│ et 11 h manquent ; aucune valeur n'est estimée [2].          │                               │
│ Limites : relevés publics agrégés, pas une mesure au chevet. │                               │
│ 14 h 21 · Qwen3-4B · 2 appels d'outils sur 6 · Voir les actes ▸ │                            │
│ ┌──────────────────────────────────────────────────────┐ Entrée   │                               │
│ │ Posez une question sur les relevés, prévisions…      │     │                               │
│ └──────────────────────────────────────────────────────┘     │                               │
│ Aucun avis médical ni conseil de lieu de soins.              │                               │
└──────────────────────────────────────────────────────────────┴──────────────────────────────┘
```

**Flux SSE.**
- Les événements `progress` deviennent des lignes d'**actes**, en langage clair, avec durée et statut.
- Les événements `evidence` ajoutent des **pièces** dans la colonne de droite.
- Les `token` composent la réponse.
- `done` affiche l'horodatage et le décompte des appels.

Chaque nombre de la réponse porte une référence `[n]` vers une pièce. Un nombre sans pièce est interdit par la spécification ; si cela arrive, il est barré et signalé « Non sourcé ». Le JSON brut reste disponible dans « Voir les actes ».

**Refus.** Une carte dédiée, sur fond `--surface-sunken`, avec l'icône `ShieldCheck` :

> « Je ne peux pas évaluer un état de santé ni indiquer où se faire soigner. Fluxivance décrit des relevés publics agrégés. En cas d'urgence : 911. Pour un avis santé : Info-Santé 811. »

**Repli déterministe.** L'étiquette « Réponse gabarit · modèle indisponible » porte les mêmes pièces.

**Mobile.** Feuille plein écran ; les pièces s'affichent dans un tiroir « Pièces (3) ».

### 7.9 Vérifier › Sources de données

```text
VÉRIFIER › Sources
┌ Temps aux Urgences (patient.quebec) ─────────────────────────────────────────────────────────────┐
│ Licence CC BY 4.0  · Données MSSS · Activée                       Dernier succès 14 h 15 · OK   │
│ ①documentée ─ ②téléchargée ─ ③analysée ─ ④droits vérifiés ─ ⑤QUALIFIÉE (décision du ‹date›)     │
│ Couverture : 3 sites · cibles : attente, présents, occupation · depuis le 3 déc. 2026            │
│ Preuves : rapport d'audit ›  qualification.md ›  schéma ›                                        │
└──────────────────────────────────────────────────────────────────────────────────────────────────┘
┌ ECCC · Climat horaire ───────────────────────────────────────────────────────────────────────────┐
│ ①─②─③ ─ ④ en attente ─ ⑤   « Non utilisée tant que les droits ne sont pas vérifiés. »           │
└──────────────────────────────────────────────────────────────────────────────────────────────────┘
Périmètre (sans valeurs) : position relative des 3 sites configurés. [mini-plan statique]
```

Un filtre sépare « Utilisées par le produit » de « Candidates » et « Écartées ». Le motif d'écart est toujours écrit.

### 7.10 Administration

```text
ADMINISTRATION  (accès restreint)
Jeton d'administration [••••••••••] [Consulter]   Le jeton n'est ni enregistré ni affiché.
── après accès ───────────────────────────────────────────────────────── [Verrouiller]
CHRONOLOGIE DES TÂCHES (24 h)   ▮ succès  ▯ sans nouveauté  ▭ échec  ░ non exécutée
 patient_quebec  ▮▮▯▮▮▮▯▮▮▮▮░░▮▮▮▮▮▮▭▮▮▮▮▮▮▮▮…
 contexte        ▮…
MODÈLE EN SERVICE ‹nom› ‹version› · promu le ‹date› · retour arrière possible
ERREURS RÉCENTES (sans secret)  │ 13 h 30 │ patient_quebec │ HTTP ### │ réessai 13 h 45 │
JOURNAL DES EXÉCUTIONS (tableau triable, export)
```

La chronologie reprend le *state timeline* de Grafana. Les états y sont des formes : plein, demi, contour, hachure.

---

## 8. Composants signature

### 8.1 Piste (petite série observée et zone scellée)

**Anatomie** : identité du site (forme, nom, fraîcheur), tracé de 24 h ou 7 j, ligne du pli, zone scellée (lames), bloc de valeurs (mono), jauge (occupation).

**Réalisation.** Une instance ECharts par piste, d'environ 96 px de haut. Les quatre fonctions d'aide ci-dessous sont partagées avec tous les graphiques temporels.

```ts
// src/charts/time.ts
export const STALE_MIN = 120;      // seuil proposé par le cahier
export const GAP_MS = 90 * 60_000; // un trou commence après 90 min sans relevé (cadence ~horaire)

/** Zones sans relevé, à dessiner en hachures. Les valeurs null publiées restent distinctes. */
export function gapAreas(points: [number, number | null][], maxStep = GAP_MS) {
  const areas: [{ xAxis: number }, { xAxis: number }][] = [];
  let prev: number | undefined;
  for (const [t, v] of points) {
    if (v === null) continue;
    if (prev !== undefined && t - prev > maxStep) areas.push([{ xAxis: prev }, { xAxis: t }]);
    prev = t;
  }
  return areas;
}

/** Motif de hachures pour ECharts (remplissage de type pattern : { image, repeat }). */
export function hatch(color: string, gap = 6, width = 1, bg?: string) {
  const c = document.createElement("canvas");
  c.width = c.height = gap;
  const g = c.getContext("2d")!;
  if (bg) { g.fillStyle = bg; g.fillRect(0, 0, gap, gap); }
  g.strokeStyle = color; g.lineWidth = width; g.beginPath();
  g.moveTo(0, gap); g.lineTo(gap, 0);               // diagonale principale
  g.moveTo(-1, 1); g.lineTo(1, -1);                 // raccords de tuile
  g.moveTo(gap - 1, gap + 1); g.lineTo(gap + 1, gap - 1);
  g.stroke();
  return { image: c, repeat: "repeat" as const };
}
```

```ts
// Extrait d'option pour une piste (ECharts 6)
const obs = chartPoints(history.points);                  // fonction existante (data.ts)
const lastT = lastObservedAt;                             // instant du dernier relevé
const stale = ageMin > STALE_MIN;
option = {
  animation: !reducedMotion, animationDurationUpdate: 600, animationEasingUpdate: "cubicOut",
  grid: { left: 0, right: 0, top: 8, bottom: 18 },
  xAxis: { type: "time", min: windowStart, max: lastT + 7 * 3600_000, axisLabel: { formatter: localHourLabel } },
  yAxis: { type: "value", min: 0, max: sharedMax, splitNumber: 1, axisLabel: { show: false }, splitLine: { show: false } },
  series: [{
    id: "observe", name: "Observé", type: "line", data: obs, connectNulls: false, showSymbol: false,
    lineStyle: { color: t.obs, width: 2 },
    endLabel: { show: true, formatter: "{@[1]}", fontFamily: "DM Mono", color: t.obs },  // valeur au bout du trait
    markArea: { silent: true, data: [
      ...gapAreas(obs).map(([a, b]) => [{ ...a, itemStyle: { color: hatch(t.gapHatch) } }, b]),
      ...(stale ? [[{ xAxis: lastT, itemStyle: { color: hatch(t.staleLine) },
                      label: { show: true, formatter: "Sans nouveau relevé" } }, { xAxis: nowMs }]] : []),
      [{ xAxis: lastT, itemStyle: { color: t.sealed } }, { xAxis: lastT + 7 * 3600_000 }],   // zone scellée
    ]},
    markLine: { silent: true, symbol: "none", lineStyle: { color: t.obs, width: 1, type: "solid" },
      label: { formatter: "Dernier relevé", position: "insideEndTop", color: t.muted },
      data: [{ xAxis: lastT }, ...(metric === "occupancy_pct" ? [{ yAxis: 100, label: { formatter: "100 %" },
        lineStyle: { type: [2, 3], color: t.muted } }] : [])] },
  }, lamesSeries /* § 8.2 */],
};
```

**Accessibilité.** Chaque piste est un `<figure>` avec un `<figcaption>` généré de façon déterministe, par exemple : « Jonquière, patients en attente, 24 dernières heures : minimum ##, maximum ##, dernier relevé ## à 13 h 52 ; 1 période sans relevé de 02 h à 05 h ; 3 prévisions scellées. » Le canevas porte `aria-hidden`. Le tableau équivalent s'obtient avec la touche `t`.

### 8.2 Éventail scellé et décachetage

**Lames** : série `custom`, une lame par horizon (rectangle q10–q90 hachuré, trait q50 en tirets, étiquette « +3 h »).

```ts
const lames = {
  id: "lames", name: "Prévision scellée", type: "custom", z: 3,
  data: forecasts.map((f) => [Date.parse(f.target_at), f.q10, f.q50, f.q90, f.horizon_h, f.id]),
  encode: { x: 0, y: [1, 2, 3], tooltip: [1, 2, 3] },
  renderItem: (_p: unknown, api: any) => {
    const [x, lo, mid, hi, h] = [0, 1, 2, 3, 4].map((i) => api.value(i));
    if (![lo, mid, hi].every(Number.isFinite)) return null;          // abstention : rendue par une autre série
    const [cx, yLo] = api.coord([x, lo]), yHi = api.coord([x, hi])[1], yMid = api.coord([x, mid])[1];
    const w = Math.max(10, Math.min(26, api.size([3_600_000, 0])[0] * 0.55));
    return { type: "group", children: [
      { type: "rect", shape: { x: cx - w / 2, y: yHi, width: w, height: Math.max(2, yLo - yHi) },
        style: { fill: hatch(t.fcHatch, 6, 1, t.fcBand), stroke: t.fc, lineWidth: 1 } },
      { type: "line", shape: { x1: cx - w / 2 - 3, y1: yMid, x2: cx + w / 2 + 3, y2: yMid },
        style: { stroke: t.fc, lineWidth: 2, lineDash: [4, 3] } },
      { type: "text", style: { text: `+${h} h`, x: cx, y: yLo + 14, align: "center",
        fill: t.muted, font: "500 12px 'DM Mono'" } },
    ]};
  },
};
```

**Décachetage.** Une fois l'observé rapproché, on ajoute deux séries :

- **Issue** : `scatter`. Disque plein (encre) si l'observé est dans l'intervalle. Sinon `symbol: "emptyCircle"`, bordure cuivre, avec un `markPoint` « au-dessus » ou « au-dessous ».
- **Agrafe** : `custom` + `line`, du q50 vers l'observé, terminée par deux petits traits horizontaux. Elle s'anime en 360 ms grâce à `enterFrom: { style: { opacity: 0 } }`, puis le trait se dessine. Sous `reducedMotion`, l'animation est coupée.
- La lame passe à `opacity: .35` : la prévision reste lisible mais cède la place à l'observé.

Ainsi, l'observé « remplit » la prévision une fois échue, sans jamais la modifier : la lame reste dessinée à l'identique, en append-only visuel.

**Bande continue (Validation seulement).** Pour un horizon fixe, il existe une prévision par heure cible ; la bande continue est donc légitime :
- série `line` sur q10, transparente, `stack: "bande"` ;
- série `line` sur l'écart q90 − q10, `stack: "bande"`, `areaStyle.color: hatch(t.fcHatch, 6, 1, t.fcBand)`, `lineStyle.opacity: 0` ;
- série q50 en `lineStyle.type: [6, 4]`.

Les deux tableaux d'abscisses doivent être identiques ; un `null` (abstention) coupe la bande. L'infobulle lit les vraies valeurs q10, q50 et q90 dans un tableau séparé et n'affiche jamais l'écart empilé. **Option à évaluer** : la série officielle `lineRange` (`@echarts-x/custom-line-range`, compatible ECharts 6 seulement). Son API n'a pas pu être lue (npm 403).

### 8.3 Chronologie de preuve

Un axe horizontal, ou vertical sur mobile, porte les instants `known_at ≤ cutoff_at ≤ generated_at < target_at`, puis la publication de l'observation et l'évaluation.

- Rendu en **SVG React**, sans ECharts : les points, les libellés mono et l'échéance marquée comme un pli vertical.
- **Contrôles calculés côté client et affichés** : « ordre respecté » et « émise ## min avant l'échéance ».
- Si une contrainte est violée, ce qui ne devrait jamais arriver, une bannière cuivre « Incohérence d'horodatage : à signaler » apparaît. Elle n'est jamais masquée.
- L'échelle n'est pas linéaire au-delà de 24 h : les longues attentes sont compressées par un symbole de coupure.

### 8.4 Sceau d'empreinte (SHA-256 visualisé)

Le sceau est un glyphe déterministe, sans valeur cryptographique. Deux sceaux identiques correspondent à deux empreintes identiques, et la différence entre deux plis se voit d'un coup d'œil. Ce n'est **pas** un logo.

```tsx
// src/components/Sceau.tsx
export function Sceau({ sha256, size = 72 }: { sha256: string; size?: number }) {
  const bytes = (sha256.match(/../g) ?? []).slice(0, 32).map((h) => parseInt(h, 16));
  const c = size / 2, r0 = size * 0.28, r1 = size * 0.46;
  return (
    <svg viewBox={`0 0 ${size} ${size}`} width={size} height={size} role="img"
         aria-label={`Sceau de l’empreinte ${sha256.slice(0, 8)}…${sha256.slice(-4)}`}>
      <circle cx={c} cy={c} r={r1 + 3} fill="none" stroke="currentColor" strokeWidth={1} />
      {bytes.map((b, i) => {
        const a = (i / 32) * 2 * Math.PI - Math.PI / 2, len = r0 + (r1 - r0) * (0.2 + 0.8 * (b / 255));
        return <line key={i} x1={c + r0 * Math.cos(a)} y1={c + r0 * Math.sin(a)}
                     x2={c + len * Math.cos(a)} y2={c + len * Math.sin(a)}
                     stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" />;
      })}
      <text x={c} y={c + size * 0.06} textAnchor="middle" fontFamily="DM Mono" fontSize={size * 0.17}
            fill="currentColor">{sha256.slice(0, 4)}</text>
    </svg>
  );
}
```

**Couleurs** : `currentColor`, donc l'encre. Le sceau passe au fjord une fois la prévision vérifiée.

**Tampon.** Une `<span class="tampon">` dans un cadre double de 2 px, en majuscules `--t-eyebrow`, avec une rotation de −4°, supprimée sous `reduced-motion` pour un rendu plus sobre. Les états du tampon : « SCELLÉE », « DÉCACHETÉE · VÉRIFIÉE », « MANQUANTE ».

### 8.5 Battement de collecte

C'est la bande globale sous l'en-tête : **96 créneaux de 15 min, soit 24 h**. Chaque créneau est une forme :

| Créneau | Forme | Sens |
|---|---|---|
| Nouveau relevé MSSS reçu | barre pleine, hauteur 100 %, `--fc` | le passage a apporté une nouvelle donnée |
| Passage réussi, aucune nouveauté | barre à 50 %, `--text-muted` | normal entre deux relevés horaires |
| Échec | contour, `--stale-line` | erreur réseau ou HTTP |
| Aucun passage | hachures, `--gap-hatch` | poste éteint, veille (l'ADR 0001 prévoit ces trous) |

```css
.battement { display:grid; grid-template-columns:repeat(96, 1fr); gap:1px; height:14px; align-items:end; }
.battement > i { display:block; height:50%; background:var(--text-muted); border-radius:1px; }
.battement > i[data-s="nouveau"] { height:100%; background:var(--fc); }
.battement > i[data-s="echec"]   { height:100%; background:none; box-shadow:inset 0 0 0 1px var(--stale-line); }
.battement > i[data-s="absent"]  { height:100%; background:repeating-linear-gradient(135deg, var(--gap-hatch) 0 1px, transparent 1px 4px); }
@media (max-width:760px) { .battement { grid-template-columns:repeat(12, 1fr); } } /* 3 dernières heures */
```

**À droite**, en texte : « Relevé MSSS 13 h 52 · il y a ## min » (l'âge le plus important), puis « Collecte 14 h 15 · prochaine 14 h 30 ».

**Interaction.** Le survol ou le focus (flèches gauche et droite) d'un créneau affiche son heure, son état et le nombre de lignes.

**Accessibilité.** `role="img"` et `aria-label` résumant : « 24 h de collecte : ## passages, ## nouveaux relevés, ## échecs, ## créneaux sans passage. »

**Dépendance.** Les relevés MSSS se déduisent de l'historique public existant. Les passages du collecteur exigent un résumé **public et agrégé**, sans secret (par exemple `GET /api/v1/health/collections?hours=24`). En attendant, la bande n'affiche que les relevés.

### 8.6 Jauge à débordement (occupation > 100 %)

C'est une jauge **linéaire**, pas circulaire : un cadran circulaire suggère un maximum. La graduation de 100 % est une marque nette, libellée « capacité fonctionnelle ». Au-delà, le segment déborde **hors du cadre** en hachures, et l'échelle s'étend à `max(150, ⌈valeur/10⌉·10 + 10)`.

```html
<div class="jauge" style="--v:##; --max:150" role="img"
     aria-label="Occupation des civières : ##,# % des civières fonctionnelles, soit ## points au-delà de 100 %">
  <div class="jauge-piste">
    <span class="jauge-dans"></span><span class="jauge-au-dela"></span><i class="jauge-100"></i>
  </div>
  <div class="jauge-graduations"><span>0</span><span>100 %</span></div>
</div>
```

```css
.jauge-piste { position:relative; height:10px; background:var(--surface-sunken); border-radius:var(--r-xs); }
.jauge-dans  { position:absolute; inset:0 auto 0 0; width:calc(min(var(--v), 100) / var(--max) * 100%); background:var(--obs); }
.jauge-au-dela { position:absolute; top:0; bottom:0; left:calc(100 / var(--max) * 100%);
  width:calc(max(var(--v) - 100, 0) / var(--max) * 100%);
  background:repeating-linear-gradient(135deg, var(--obs) 0 2px, transparent 2px 5px); box-shadow:inset 0 0 0 1px var(--obs); }
.jauge-100 { position:absolute; left:calc(100 / var(--max) * 100%); top:-4px; bottom:-4px; width:2px; background:var(--obs); }
```

La couleur ne change pas au-delà de 100 % : pas de rouge. Le **motif** et le **texte** (« ## points au-delà de 100 % ») portent l'information. Un relevé null donne une piste vide en hachures et le texte « Aucune valeur publiée ».

### 8.7 Matrice de couverture heure × jour

Elle reprend la heat map dépliable de Setform Surf :
- **lignes** : jours (7 ou 30) ;
- **colonnes** : heures locales 00 à 23 ;
- **cases** : formes.

| Usage | Codage |
|---|---|
| Couverture des relevés | ■ plein = relevé · ◩ coin = révisé · ░ hachures = aucun relevé · · point = à venir |
| Couverture de l'intervalle (Validation) | ● = dans l'intervalle · ○ = hors intervalle · ░ = non évaluable · · = non échu |

**Réalisation.** Série `custom` sur deux axes `category`. On utilise `renderItem` plutôt qu'une `heatmap` pour pouvoir dessiner des formes et des hachures. `api.size([1, 1])` donne la taille de case.

**Changement d'heure.** Les clés sont en UTC ; les libellés sont locaux. Le jour du retour à l'heure normale, la colonne « 01 h » porte deux demi-cases étiquetées « 01 h (×2) ». Le jour du passage à l'heure avancée, la case « 02 h » est barrée : « n'existe pas ».

**Accessibilité.** Tableau équivalent (jours × heures) avec des symboles textuels, et résumé : « ## heures couvertes sur ## (## %) ».

### 8.8 Dix pastilles (cadrage fréquentiel)

Une rangée de dix disques de 10 px : un hachuré, huit pleins (fjord), un hachuré. Texte : « Si l'intervalle est bien calibré, 8 relevés sur 10 tombent entre ## et ## ». Le texte renvoie **toujours** à la couverture mesurée, avec *n*.

Dans la fiche de preuve, un repère ▼ montre où l'observation est tombée : sous q10, dans l'intervalle ou au-dessus de q90. Le composant est en HTML/CSS pur, avec `role="img"` et un texte complet.

### 8.9 Règle de temps et mode rejeu (« tel que connu le… »)

Un sélecteur dans l'en-tête propose « ◷ Maintenant » ou « ◷ Rejeu : 4 déc. 08 h 00 ».

En mode rejeu, l'interface n'affiche que ce qui était connu à cet instant (`known_at ≤ as_of`) :
- les relevés publiés ensuite sont masqués ;
- les prévisions apparaissent scellées si elles l'étaient alors ;
- une **bannière en encre inversée**, non masquable, indique : « Rejeu : état connu le 4 déc. 2026 à 08 h 00 (HNE). Les relevés publiés ensuite sont masqués. [Revenir à maintenant] ».

C'est le parcours de démonstration du cahier (« rejouer un épisode historique réellement archivé ») rendu tangible, **sans jamais produire de fausse prévision prospective**. Seules les prévisions réellement émises à l'époque apparaissent.

**Dépendance.** L'API doit accepter un paramètre `as_of` côté lecture.

### 8.10 Bandeau synthétique

Toute vue alimentée par des fixtures du schéma `fluxivance_synthetic` porte :
- un bandeau rayé à −45° (`repeating-linear-gradient(-45deg, var(--surface-header) 0 12px, #1A3747 12px 24px)`), texte craie : « DONNÉES SYNTHÉTIQUES, démonstration du logiciel. Aucun résultat réel. » ;
- un filigrane ECharts : `graphic: [{ type: "text", rotation: -0.35, style: { text: "SYNTHÉTIQUE", fill: t.text, opacity: 0.07, font: "600 48px 'DM Sans Variable'" } }]` ;
- le préfixe « Synthétique · » dans chaque infobulle et chaque export.

Une vue synthétique ne peut **jamais** apparaître dans Validation, l'écran qui présente la performance réelle.

### 8.11 Étiquette d'état (`StatusTag`)

C'est un composant unique pour tous les états du § 5.4 :

```tsx
<StatusTag kind="stale" detail="2 h 10" />
// rendu : <span class="tag tag--stale"><ClockAlert aria-hidden/> Périmé · <time>2 h 10</time></span>
```

```css
.tag { display:inline-flex; align-items:center; gap:6px; min-height:24px; padding:2px 8px;
       border-radius:var(--r-sm); font:500 var(--t-xs)/1 var(--font-sans); }
.tag--stale   { color:var(--stale-ink);   background:var(--stale-bg);   border:1px dashed var(--stale-line); }
.tag--abstain { color:var(--abstain-ink); background:var(--abstain-bg); border:1px dashed currentColor; }
.tag--verified{ color:var(--verified-ink);background:var(--verified-bg);border:1px solid currentColor; }
.tag--experimental { color:var(--text-muted); background:none; border:1px solid var(--border-strong); }
.tag--qualified    { color:var(--text-on-header); background:var(--surface-header); }
```

---

## 9. Règles de visualisation

**Structure :**
1. **Ligne du pli obligatoire** sur tout graphique temporel : trait vertical de 1 px, couleur `--now`, libellé « Dernier relevé · 13 h 52 ». Au-delà : fond `--surface-sealed`.
2. **Observé** : trait plein de 2 px en `--obs`. Pas de marqueur sauf au survol, ou si la série compte 24 points ou moins. **Dernier point** : disque de 6 px et valeur écrite au bout (`endLabel`).
3. **Médiane prédite** : tirets `[6, 4]` de 2 px en `--fc`, marqueur losange creux. **Intervalle** : fond `--fc-band` + hachures à 45° en `--fc-hatch` + contour fin. Le libellé est toujours « Intervalle 80 % (q10–q90) », jamais « fourchette ».
4. **Horizons discrets = lames discrètes.** Une bande continue n'est dessinée que lorsqu'il existe une prévision pour chaque instant de l'axe.
5. **Trous** : `connectNulls: false` + zone hachurée `--gap-hatch` libellée « Aucun relevé » si elle fait 40 px ou plus. Infobulle : « Aucune valeur publiée entre 02 h et 05 h ». **Seuil de trou : 90 min** au lieu de 60 min aujourd'hui, pour tolérer la gigue de publication. Paramètre configurable.
6. **Null ≠ 0.** 0 est un point dessiné sur la ligne de base. Une valeur nulle publiée laisse un trou, avec une coche « ∅ » sur l'axe et l'infobulle « Relevé publié sans valeur ». L'absence de relevé laisse un trou hachuré.
7. **Périmé** : du dernier relevé jusqu'à maintenant, hachures ambre « Sans nouveau relevé depuis ## min ». Jamais de prolongement plat de la dernière valeur.

**Axes :**

8. **L'axe des comptes commence à 0** (ce sont des stocks).
9. **Occupation** : ligne de référence « 100 % » en pointillé. `yAxis.max = Math.max(110, Math.ceil(dataMax / 10) * 10)`. Jamais de plafond à 100.
10. **Temps** : libellés au format local fr-CA (« 14 h », « lun. 1 déc. »). L'infobulle affiche l'heure locale **et** l'UTC. Le fuseau est nommé (HNE ou HAE) sous l'axe.
11. **Fuseau des graduations.** L'axe `time` d'ECharts place ses graduations dans le fuseau **du navigateur**. Pour un visiteur hors America/Toronto, il faut calculer les graduations soi-même : minuit local en Toronto, via `Intl` et `axisLabel.customValues`, ou des `markLine` pour les jours. Sinon, minuit tombe au mauvais endroit.
12. **Changement d'heure** : `markLine` pointillée « Changement d'heure » le jour concerné.

**Comparaison et annotations :**

13. **Comparaison entre sites** : petites séries alignées par défaut, échelle commune, ordre géographique. La superposition est réservée à la vue « Comparer », avec couleur, forme et étiquette directe en bout de ligne. **Aucune légende séparée** quand l'étiquette directe suffit.
14. **Interdits** : tri par valeur, couleurs de valeur (vert, orange, rouge), comparaison mise en scène (« plus bas que »), cartes géographiques avec valeurs.
15. **Annotations** : fériés (`markLine` verticale + nom), révisions (petit « r » au-dessus du point), changement de version du modèle (Validation), début de l'archive. Neutres, `--text-muted`, 12 px.
16. **Plage habituelle** : bande `--typical` (P25–P75, même heure locale et même type de jour). Elle n'apparaît qu'avec un effectif suffisant ; son seuil sera documenté. Sa légende précise : « habituel », ce n'est pas une norme.

**Accessibilité des graphiques :**

17. Tout graphique a un **tableau équivalent** contenant q10, q50, q90, statut et révision, et une **description générée** (`aria.description`, ou un `figcaption` réutilisé).
18. **Décors (*decal*)** : `aria: { enabled: true, decal: { show: true } }` pour les barres (modèle vs baseline, répartition 10/80/10). La baseline est toujours hachurée, le modèle plein. Pour les surfaces et les lames, on utilise le motif `hatch()`, car le *decal* ne couvre pas tous les types de séries.
19. **Infobulles** : `confine: true`, `renderMode: "html"` pour profiter des polices et de la mise en forme. Elles sont accessibles au clavier par flèches gauche et droite (`dispatchAction({ type: "showTip" })`).
20. **Mouvement** : `animation: false` si `prefers-reduced-motion`. Sinon, seules les mises à jour s'animent (`animationDurationUpdate: 600`). Jamais d'animation à l'entrée de la page.

**Infrastructure :**

21. **Une instance par graphique**, mise à jour par `setOption` (`notMerge: false`) plutôt que `dispose` puis `init` à chaque donnée (c'est le cas aujourd'hui dans `Chart.tsx`). Le changement de thème passe par `setTheme`.
22. **Exports** : PNG ou SVG via `getDataURL`, avec titre, source, licence, fuseau et « synthétique » le cas échéant **intégrés dans l'image**.

---

## 10. Ton éditorial et micro-textes

### 10.1 Principes

- **Constater, ne pas juger.** On écrit des faits datés, sans adjectif de valeur.
- **Une phrase = une mesure, son unité, son heure.** « ## patients en attente · relevé de 13 h 52 (il y a ## min). »
- **Des verbes pour les actions** : « Ouvrir la fiche de preuve », « Exporter le CSV », « Recalculer », « Revenir à maintenant ».
- **Le vouvoiement**, aucun point d'exclamation, aucun emoji.
- **Les formats fr-CA** : `14 h 05`, `6 déc. 2026`, `1 234`, `##,# %` avec espace insécable, HNE ou HAE.
- **Nommer la limite** plutôt que la cacher : « Relevés publics agrégés, pas une mesure au chevet. »

### 10.2 Lexique

| Concept | Écrire | Éviter |
|---|---|---|
| Donnée publiée | « Relevé MSSS de 13 h 52 » | « Données en direct », « temps réel » |
| Passage du collecteur | « Collecte de 14 h 15 » | « Synchro », « mise à jour » sans précision |
| Âge | « il y a 23 min » | « récent » |
| Périmé | « Périmé : aucun relevé depuis 2 h 10 (seuil : 120 min) » | « Erreur », « KO », « hors ligne » |
| Valeur absente | « Aucune valeur publiée » | « 0 », « N/D », « N/A » |
| Prévision | « Prévision scellée à 14 h 03 pour 16 h 52 » | « L'IA prévoit », « prédiction intelligente » |
| Intervalle | « Intervalle 80 % : ## à ## » · « 8 relevés sur 10, si l'intervalle est bien calibré » | « Fourchette garantie », « certainement » |
| Abstention | « Abstention : historique continu insuffisant (## h sur ## h) » | « Erreur du modèle », « indisponible » |
| Statut | « Expérimental, non qualifié » · « Qualifié pour ce site, cette cible et cet horizon » | « Bêta », « fiable » |
| Évaluation | « Vérifiée : relevé de 16 h 56 rapproché (écart 4 min) » | « Correcte », « juste », « réussie » |
| Écart | « Écart : +3 patients (observé − médiane) » | « Raté », « mauvaise prévision » |
| Performance | « Gain non démontré (IC chevauchant 0, n = ##) » | « Meilleur que », « précis à ## % » |
| Comparaison | « Côte à côte, ordre géographique » | « Classement », « meilleure urgence », « moins d'attente à… » |
| Hausse | « +## en 3 h » | « Explosion », « flambée », « crise » |
| Occupation > 100 % | « ##,# % des civières fonctionnelles · ## points au-delà de 100 % » | « Saturé », « débordé », « critique » |
| Synthétique | « Données synthétiques : démonstration du logiciel » | « Exemple », « démo » sans précision |

### 10.3 Micro-textes par état

| Lieu | Texte |
|---|---|
| Chargement | « Lecture des relevés… » (les données précédentes restent affichées) |
| Erreur de l'API | « Lecture impossible à 14 h 21. Nouvelle tentative à 14 h 26. Les dernières valeurs lues restent affichées et datées. » |
| Avant G1 (Anticiper) | « Registre ouvert. Aucune prévision réelle n'a encore été émise. Les émissions commencent après la revue G1 : journaux, lacunes et couverture par site. » |
| Période indisponible | « 30 jours : ## jours d'archive disponibles. » |
| Plage habituelle absente | « Plage habituelle disponible après ## semaines d'archive. » |
| Refus de l'assistant | « Je ne peux pas évaluer un état de santé ni indiquer où se faire soigner. Fluxivance décrit des relevés publics agrégés. En cas d'urgence : 911. Pour un avis santé : Info-Santé 811. » |
| Assistant sans preuve | « Le registre ne contient pas de pièce permettant de répondre. Je m'abstiens. » |
| Pied de page | « Données : MSSS via patient.quebec, CC BY 4.0. Observatoire indépendant, sans affiliation. Ne sert pas à choisir un lieu de soins. » |

---

## 11. Accessibilité (NF04) : liste de contrôle

- [ ] Contrastes : texte ≥ 4,5:1, grands textes et éléments non textuels ≥ 3:1, dans **les deux thèmes** (valeurs mesurées au § 5).
- [ ] Aucun texte sous 12 px. Interligne ≥ 1,5 pour le corps. Zoom à 200 % sans perte, défilement horizontal seulement pour les tableaux.
- [ ] Chaque état porte une icône **et** un libellé. Chaque série porte une **forme** et une étiquette directe. Aucune information par la couleur seule (WCAG 1.4.1).
- [ ] Clavier : navigation principale (`<nav>` avec `aria-current="page"`), onglets (`role="tablist"`, flèches), pistes et graphiques focalisables (flèches pour parcourir les relevés), tiroir « Interroger » avec piège de focus et `Échap`, lien d'évitement conservé.
- [ ] Focus visible de 2 px en `--focus`, décalage de 2 px. Sur fond bleu nuit : turquoise (8,40:1).
- [ ] `aria-live="polite"` pour les nouveaux relevés et le décachetage. `role="alert"` réservé aux erreurs bloquantes.
- [ ] Les graphiques ont un tableau équivalent et une description générée. Le canevas est `aria-hidden` quand un `figcaption` décrit le même contenu.
- [ ] `prefers-reduced-motion` respecté (CSS + ECharts). Aucune pulsation ni aucun défilement automatique.
- [ ] Mobile : cibles de 44 px ou plus, barre d'onglets avec libellés (pas d'icônes seules), zones sûres iOS.
- [ ] Langue `lang="fr-CA"`, heures dans `<time datetime="…Z">`, abréviations expliquées (`<abbr title="Heure normale de l'Est">HNE</abbr>`).
- [ ] Tests Playwright : parcours clavier complet, émulation `reducedMotion: "reduce"` et `colorScheme: "dark"`, présence des libellés d'état, absence de tri par valeur dans le DOM des pistes.

---

## 12. Priorisation impact / effort

Les efforts sont indicatifs : S ≤ 1 jour, M 2 à 4 jours, L 5 jours ou plus, pour un développeur front.

| Rang | Changement | Impact | Effort | Dépend de |
|---|---|---|---|---|
| **1** | **Tokens CSS et TS, DM Mono, `StatusTag`** : retrait des couleurs codées en dur, « À jour » neutre au lieu de vert, `opsz`, chiffres tabulaires | Élevé (identité, cohérence, mode sombre possible) | **S** | |
| **2** | **Rafraîchissement non destructif** : `useResource` conserve `data` pendant le rechargement (D8) et `Chart` ne recrée plus l'instance | Élevé (stabilité, lecteurs d'écran) | **S** | |
| **3** | **Grammaire de graphique commune** : pli, trous hachurés, seuil de 90 min, ligne de 100 %, étiquettes directes, infobulle locale et UTC, descriptions générées, `hatch()` | Très élevé (confiance, preuve) | **M** | 1 |
| **4** | **Accueil « Pistes du territoire » + Battement** (remplace les cartes et la mini-carte) | **Très élevé** (personnalité, fin de l'effet palmarès) | **M** | 1, 3 ; résumé public des passages (option) |
| **5** | **États honnêtes d'Anticiper et Vérifier avant G1, bandeau synthétique** | Élevé (narration de la preuve dès maintenant) | **S** | 1 ; avancement de l'archive par l'API |
| 6 | Navigation par verbes, barre d'onglets mobile, panneau « Interroger » | Élevé | M | 1 |
| 7 | **Fiche de preuve** (chronologie, sceau, calcul reproductible, impression), d'abord sur fixtures marquées synthétiques | **Très élevé** (cœur du produit) | M–L | API de preuve ; 1, 10 |
| 8 | Éventail scellé (lames) et décachetage | Élevé | M | 3, 7 |
| 9 | Jauge à débordement | Moyen | S | 1 |
| 10 | Mode sombre (bascule et préférence système) | Moyen | S | 1 |
| 11 | Validation (indicateurs, prédit vs observé, couverture, registre) | Élevé | L | évaluations réelles |
| 12 | Assistant « greffier » (SSE, pièces, refus, repli) | Moyen–élevé | M–L | flux SSE de l'API |
| 13 | Matrice de couverture heure × jour | Moyen | M | 3 |
| 14 | Règle de temps et rejeu `as_of` | Élevé (démonstration) | L | paramètre `as_of` de l'API |
| 15 | Sources (cycle de qualification, preuves) et Administration (chronologie d'états) | Moyen | M | |

**Séquence recommandée :**
1. **Sprint A** (environ 1 semaine) : rangs 1 à 5.
2. **Sprint B** : rangs 6 à 10.
3. **Ensuite**, au rythme des jalons G4 à G6 : rangs 11 à 15.

---

## 13. Plan de mise en œuvre (fichiers proposés)

```text
apps/web/src/
  design/
    tokens.css            # § 5.8 (importé par main.tsx avant style.css)
    chartTokens.ts        # § 5.9
    echartsTheme.ts       # registerTheme light/dark
    useTheme.ts           # data-theme, préférence système, localStorage
    useReducedMotion.ts   # matchMedia('(prefers-reduced-motion: reduce)')
  charts/
    time.ts               # gapAreas, STALE_MIN, GAP_MS, graduations locales (Toronto)
    patterns.ts           # hatch()
    trace.ts              # option de base : observé, pli, trous, 100 %
    lames.ts              # éventail scellé, issue, agrafe
    bande.ts              # bande continue (Validation)
    matrice.ts            # matrice heure × jour
  components/
    Piste.tsx  Battement.tsx  Jauge.tsx  Sceau.tsx  Tampon.tsx  StatusTag.tsx
    DixPastilles.tsx  ChronologiePreuve.tsx  RegleTemps.tsx  BandeauSynthetique.tsx
  routes/
    Territoire.tsx  Etablissement.tsx  Contexte.tsx  Profils.tsx  Previsions.tsx
    Validation.tsx  RegistrePreuves.tsx  FichePreuve.tsx  Sources.tsx  Interroger.tsx  Administration.tsx
```

**Tests :**
- **Unitaires** (`tsx --test`, comme `test/data.test.ts`) : `gapAreas`, seuil de péremption, `max` de la jauge, déterminisme du sceau, formatage fr-CA des heures et de l'UTC, graduations locales, recalcul de l'erreur de la fiche de preuve.
- **Navigateur** (Playwright, `tests/browser`) : scénarios clavier, `reducedMotion`, `colorScheme`, bandeau synthétique présent sur toute vue de fixtures, absence de couleur verte « valeur » sur les pistes.

---

## 14. Risques et questions ouvertes

1. **DM Mono est statique** (300, 400, 500). Si l'on veut une graisse variable pour les grands chiffres, tester JetBrains Mono Variable ou Geist Mono Variable. Vérifier visuellement le « 1 » et le « 0 » (`slashed-zero` dépend de la police).
2. **Motifs ECharts.** Le remplissage par motif (`{ image, repeat }`) est documenté pour `areaStyle`, `itemStyle` et `markArea`. Son usage dans `style.fill` d'une série `custom`, sa netteté sur écran HiDPI (tester `scaleX` et `scaleY` à `1/devicePixelRatio`) et son rendu SVG sont **à valider sur prototype**. Repli : fond à 22 % et contour en tirets ; le libellé reste porteur du sens.
3. **`@echarts-x/custom-line-range`** : API non lue (npm 403), à évaluer avant adoption.
4. **Graduations de l'axe `time`** dans le fuseau du navigateur (§ 9, règle 11) : à corriger pour les visiteurs hors de l'Est.
5. **Dépendances d'API** : résumé public des passages du collecteur (Battement), paramètre `as_of` (rejeu), avancement de l'archive par site (états avant G1), indicateurs « séjours > 24 h et > 48 h » et « durées moyennes » s'ils ne sont pas encore exposés.
6. **Numéros 911 et Info-Santé 811** dans le refus et le pied de page : formulation à valider par l'équipe. Elle n'est pas définie par le cahier.
7. **« Trois cartes »** dans le cahier, alors que l'accueil proposé est en rangées : contenu identique, forme différente. Consigner un ADR si l'équipe juge la forme contractuelle.
8. **Ordre géographique** : ajouter un champ de configuration (`display_order`) par territoire, pour que l'ordre ne dépende jamais des données.
9. **Plage habituelle** : définir l'effectif minimal (semaines d'archive) avant de l'afficher, pour ne pas publier une bande instable.
10. **Plateformes fermées** : compléter la veille visuelle (Dribbble, Mobbin, Refero, Land-book) avec un compte. Ce rapport ne décrit aucune image non consultée.

---

## 15. Sources consultées (6 décembre 2026)

**Prévision et incertitude**
- FiveThirtyEight, note de conception 2020 : https://fivethirtyeight.com/features/how-we-designed-the-look-of-our-2020-forecast (redirige désormais vers abcnews.com ; contenu connu par sources secondaires)
- A. Gelman, *Forecast displays that emphasize uncertainty* : https://statmodeling.stat.columbia.edu/2021/08/11/forecast-displays-that-emphasize-uncertainty/ (lecture directe refusée ; extraits de recherche)
- Banque d'Angleterre, *Understanding the fan chart* (1998) : https://www.bankofengland.co.uk/quarterly-bulletin/1998/q1/the-inflation-report-projections-understanding-the-fan-chart ; *Assessing the MPC's fan charts* (2005) : https://www.bankofengland.co.uk/-/media/boe/files/quarterly-bulletin/2005/assessing-the-mpcs-fan-charts.pdf
- NYT needle : FlowingData : https://flowingdata.com/2016/11/15/showing-uncertainty-during-the-live-election-forecast/ ; Nieman Lab : https://www.niemanlab.org/2018/09/theyll-do-it-live-the-new-york-times-is-going-beyond-poll-results-and-showing-how-the-numerical-sausage-gets-made/ ; vis4 : https://www.vis4.net/blog/jittery-gauges-election-forecast
- Kay et al., *When(ish) is my bus?* : https://vis.mit.edu/classes/6.859/readings/pdfs/Kay-WhenishIsMyBus.pdf ; Fernandes et al. 2018 : https://idl.uw.edu/papers/uncertainty-bus ; Vega, quantile dot plot : https://vega.github.io/vega/examples/quantile-dot-plot
- CDC COVE, *Forecast chart* : https://www.cdc.gov/cove/data-visualization-types/forecast-chart.html ; FluSight hub : https://github.com/cdcepi/FluSight-forecast-hub ; forecasttools : https://cdcgov.github.io/forecasttools/articles/plot-hub-submission.html ; évaluation 2025-2026 : https://www.cdc.gov/flu-forecasting/evaluation/2025-2026-report.html ; RespiLens : https://github.com/emprzy/RespiLens
- Highcharts, visualiser des prévisions : https://www.highcharts.com/blog/?p=31210
- Windy, prévisibilité multimodèle : https://www.windy.com/-multimodel-approach-to-weather-forecasting-predictability-and-probability/articles/43904 ; forum *Compare forecast* : https://community.windy.com/topic/26304/understanding-the-compare-forecast-feature-in-windy-com ; meteoblue multimodèle : https://www.meteoblue.com/en/weather/forecast/multimodelensemble/windy_new-zealand_2179022
- Metaculus FAQ : https://metaculus.com/faq ; Polymarket, calcul des prix : https://docs.polymarket.com/polymarket-learn/trading/how-are-prices-calculated ; critères et source de résolution (aide KuCoin) : https://www.kucoin.com/support/48142946142412
- Observable Plot, marque `difference` : https://observablehq.com/plot/marks/difference
- Flightradar24, couverture estimée : https://www.flightradar24.com/blog/inside-flightradar24/exploring-estimated-coverage-in-flightradar24/ (extraits) ; FlightAware : https://flightaware.com/news/article/Improvements-to-FlightAware-Maps--Understanding-Map-Behavior/196

**Données publiques et santé**
- Our World in Data, refonte du Grapher : https://ourworldindata.org/redesigning-our-interactive-data-visualizations
- UKHSA data dashboard : https://ukhsa-dashboard.data.gov.uk/ ; déclaration d'accessibilité : https://ukhsa-dashboard.data.gov.uk/accessibility-statement
- Government Analysis Function, couleurs : https://analysisfunction.civilservice.gov.uk/policy-store/data-visualisation-colours-in-charts
- Apple, WWDC22 *Design an effective chart* : https://developer.apple.com/videos/play/wwdc2022-110342 ; Apple Newsroom 2023 : https://www.apple.com/newsroom/2023/06/apple-provides-powerful-insights-into-new-areas-of-health/
- AdminLTE, exemples de dashboards santé (anti-pattern) : https://adminlte.io/blog/healthcare-dashboard-design-examples/

**Observabilité et produits**
- Linear, refonte de l'interface : https://linear.app/now/how-we-redesigned-the-linear-ui
- Vercel Geist, couleurs : https://vercel.com/geist/colors ; Observability, vue d'ensemble : https://vercel.com/changelog/overview-page-in-observability
- Grafana, *state timeline* : https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/state-timeline/ ; nuls et trous (AWS Managed Grafana) : https://docs.aws.amazon.com/grafana/latest/userguide/v10-dash-troubleshoot.html
- Datadog, couleurs de widgets : https://docs.datadoghq.com/dashboards/guide/widget_colors ; GitLab, couleurs de visualisation : https://design.gitlab.com/data-visualization/color
- Stripe, graphiques de l'accueil : https://support.stripe.com/questions/dashboard-home-page-charts-for-business-insights
- GitHub Status : https://www.githubstatus.com/ ; incident.io Status Pages : https://incident.io/status-pages

**Plateformes d'inspiration**
- Awwwards, data visualization : https://www.awwwards.com/websites/data-visualization/ ; Setform Surf : https://www.awwwards.com/sites/setform-surf et https://www.awwwards.com/inspiration/forecast-timeline-heat-map-with-expandable-swell-and-tide-breakdown-setform-surf
- recent.design (ancien Godly) : http://recent.design/?ref=godly
- Mobbin, dashboards (accès limité) : https://mobbin.com/explore/web/screens/dashboard
- Dribbble, collection Dashboards : https://dribbble.com/chynnasevilleno/collections/7105421-Dashboards (recherche seulement)
- Refero : https://refero.design/ (contenu non lisible) ; Land-book : https://land-book.com/ (403)

**Technique**
- ECharts 6, nouveautés : https://echarts.apache.org/handbook/en/basics/release-note/v6-feature ; accessibilité et *decal* : https://echarts.apache.org/handbook/en/best-practices/aria/ ; séries personnalisées : https://github.com/apache/echarts-custom-series
- Fontsource : DM Mono : https://fontsource.org/fonts/dm-mono ; JetBrains Mono : https://fontsource.org/fonts/jetbrains-mono ; Geist Mono : https://fontsource.org/fonts/geist-mono

**Concept**
- Académie des sciences, règlement des plis cachetés : https://www.academie-sciences.fr/pdf/archives/reglement_plis.pdf ; Université Paris Cité, « Sous le sceau du secret » : https://u-paris.fr/sous-le-sceau-du-secret-les-plis-cachetes-de-lacademie-des-sciences/ ; Improbable Research : https://improbable.com/2017/01/24/science-in-sealed-envelopes-for-priority-or-posteritys-sake-in-france/
