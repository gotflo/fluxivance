# Revue design : direction « Pli cacheté »

Revue du 6 décembre 2026, appliquée au site depuis le 7 décembre. Ce document garde les règles qui servent encore quand on touche à l'interface. Les écarts entre la revue et le site sont à la [section 12](#12-écarts-entre-la-revue-et-le-site).

1. [L'idée](#1-lidée)
2. [Ce que la veille a appris](#2-ce-que-la-veille-a-appris)
3. [Diagnostic du premier tableau de bord](#3-diagnostic-du-premier-tableau-de-bord)
4. [Principes](#4-principes)
5. [Couleurs, typographie et mouvement](#5-couleurs-typographie-et-mouvement)
6. [Navigation](#6-navigation)
7. [Écrans](#7-écrans)
8. [Composants](#8-composants)
9. [Règles des graphiques](#9-règles-des-graphiques)
10. [Mots](#10-mots)
11. [Accessibilité](#11-accessibilité)
12. [Écarts entre la revue et le site](#12-écarts-entre-la-revue-et-le-site)
13. [Sources](#13-sources)

## 1. L'idée

Depuis 1735, l'Académie des sciences reçoit des plis cachetés : des enveloppes scellées qui datent une idée avant qu'on puisse la vérifier. Fluxivance fait de même avec chaque prévision. Elle est scellée avant l'heure, puis ouverte devant le relevé publié.

Une ligne verticale structure donc tous les graphiques : le dernier relevé connu. À gauche, un trait d'encre, ce qui a été observé. À droite, une zone teintée et hachurée, ce qui est annoncé.

« Pli cacheté » est un nom de travail. À l'écran, on écrit « prévision enregistrée à l'avance » et « preuve ». Ni cire, ni enveloppe, ni blason.

## 2. Ce que la veille a appris

| Vu ailleurs | Retenu |
| --- | --- |
| Banque d'Angleterre, Metaculus, CDC : ils publient leurs hypothèses et leurs évaluations | La fiche de preuve est l'écran principal, pas une note de bas de page |
| Highcharts, CDC, FlightAware : le passé et l'estimé sont séparés et nommés | Une frontière visible entre l'observé et l'annoncé |
| Travaux de Kay et de Fernandes : une fréquence se comprend mieux qu'un pourcentage | « 8 relevés sur 10 », avec dix pastilles |
| GitHub Status, Grafana : « pas de donnée » a sa propre forme | Un trou est hachuré et nommé, jamais relié |
| Our World in Data, UKHSA : source visible, export, état dans l'adresse | Provenance et CSV sur chaque vue, adresse partageable |
| Datadog, GitLab : couleurs d'état et couleurs de série séparées | Deux familles de couleurs distinctes |

À ne pas faire : feux tricolores sur des hôpitaux, carte « le plus proche de chez vous », aiguille qui tremble pour montrer l'incertitude, mascotte rassurante.

## 3. Diagnostic du premier tableau de bord

- Barre latérale, trois cartes identiques, petite carte géographique : le gabarit d'administration habituel, sans personnalité.
- Trois cartes côte à côte avec une pastille verte se lisent comme un classement.
- La preuve, cœur du produit, était cachée dans un détail replié.
- L'heure du relevé et l'heure de la collecte se confondaient.
- Les chiffres bougeaient d'un relevé à l'autre, faute de chiffres à largeur fixe.
- Toutes les cinq minutes, l'écran se vidait pendant la relecture.

## 4. Principes

1. **La frontière d'abord.** Tout graphique dans le temps montre où s'arrête ce qu'on sait.
2. **Ce qui manque se voit.** Rien n'est lissé, ni relié. Zéro et absent sont deux choses.
3. **Une prévision est un document.** Elle s'ouvre sur sa preuve.
4. **Côte à côte, jamais classés.** Ordre d'ouest en est, aucun tri par valeur.
5. **Le mot et la forme avant la couleur.** Chaque état a un libellé et une icône.
6. **Un chiffre a une unité et une heure.**
7. **Calme.** Seuls l'arrivée d'un relevé et l'ouverture d'une prévision bougent.
8. **Le vide est un écran conçu**, pas un message d'erreur.

## 5. Couleurs, typographie et mouvement

Les valeurs exactes sont dans [`tokens.css`](../../apps/web/src/design/tokens.css).

### 5.1 Couleurs

Bleu nuit pour l'observé, turquoise pour l'annoncé, gris d'encre pour les repères. Dans les graphiques, le turquoise ne sert à rien d'autre. Dans la page, il marque aussi l'onglet actif et, en plus foncé, les liens. Les paires de texte et de fond ont été choisies pour atteindre le niveau AA dans les deux thèmes.

### 5.2 Hôpitaux

| Ordre | Hôpital | Forme | Clair | Sombre |
| --- | --- | --- | --- | --- |
| 1 | Jonquière | rond | `#2A5DB0` | `#86A9F2` |
| 2 | Chicoutimi | carré | `#9C5A12` | `#D9A05B` |
| 3 | La Baie | triangle | `#C0306A` | `#F27FAE` |

La couleur suit l'ordre géographique, jamais la valeur. Ces trois teintes restent distinctes pour les principales formes de daltonisme. Deux autres sont prêtes pour un territoire plus grand.

### 5.3 États

| État | Libellé | Forme |
| --- | --- | --- |
| À jour | « À jour », neutre | Point plein, sans vert |
| Ancien | « Chiffres anciens », avec l'âge | Bordure en tirets, ambre |
| En cours | « Enregistrée », puis « Chiffre réel attendu » | Zone hachurée turquoise |
| Comparée | « Comparée », avec l'écart | Tampon |
| Manquante | « Jamais publié » | Contour pointillé |
| Abstention | « Pas de prévision », avec le motif | Contour en tirets |
| Synthétique | « Exemple fictif », sur toute la page | Bandeau rayé |

### 5.4 Formes

Un bandeau bleu nuit porte le titre, une grande carte claire vient dessus avec l'essentiel. Boutons et sélecteurs en pilule. Une bordure de 1 px, une ombre légère en thème clair, aucune en thème sombre. Cibles tactiles de 44 px au moins.

### 5.5 Typographie

Poppins pour le texte et les chiffres, alignés à droite dans les tableaux. Geist Mono pour les empreintes et les identifiants ([ADR 0006](../decisions/0006-typographie-poppins-et-retour-a-la-revue.md)). Aucun texte sous 12 px.

### 5.6 Espacements

Une base de 4 px. Largeur du contenu limitée à 1360 px.

### 5.7 Mouvement

De 80 à 600 ms selon le geste. Une nouvelle valeur s'affiche d'un coup, sans compteur animé. Aucune pulsation, aucun défilement automatique. `prefers-reduced-motion` coupe tout.

### 5.8 Fichier de jetons

[`tokens.css`](../../apps/web/src/design/tokens.css) définit les teintes de base, puis des rôles (surface, texte, observé, annoncé, périmé). Les composants passent par les rôles, ce qui rend le thème sombre possible sans les réécrire. ECharts ne lit pas les variables CSS : ses couleurs sont recopiées dans [`chartTokens.ts`](../../apps/web/src/design/chartTokens.ts). Changer une teinte demande donc de modifier les deux fichiers.

## 6. Navigation

Quatre pages nommées par ce qu'on y trouve : Accueil, Habitudes, Fiabilité, Poser une question ([ADR 0016](../decisions/0016-un-site-plus-leger.md)). Sur ordinateur, dans l'en-tête. Sur téléphone, dans une barre d'onglets en bas. L'origine des chiffres, le fonctionnement technique et la page « À propos » sont en pied de page.

Tout l'état d'une vue (hôpital, mesure, horizon, période) est dans l'adresse : un lien rouvre la même vue. La mesure choisie suit d'une page à l'autre. Retour ramène à la même hauteur de lecture. Les anciennes adresses redirigent vers les nouvelles.

## 7. Écrans

| Écran | Ce qu'il doit montrer en premier |
| --- | --- |
| Accueil | Combien de personnes attendent, hôpital par hôpital, et si c'est plus que d'habitude |
| Hôpital | Les trois chiffres du moment, puis leur courbe et les prévisions côte à côte, puis quelques comparaisons |
| Fiabilité | De combien on se trompe, en une phrase, puis par hôpital |
| Preuve | Ce qui était prévu, ce qui est arrivé, l'écart. La vérification complète est repliée |
| Habitudes | L'heure la plus chargée de chaque hôpital, puis le calendrier |
| Question | Le champ de saisie, puis la réponse. Les chiffres lus sont repliés |
| Fonctionnement technique | Où en sont la collecte et les modèles |

## 8. Composants

| Composant | Rôle | Fichier |
| --- | --- | --- |
| Piste | Les chiffres d'un hôpital, son tracé et ses prévisions, sur une ligne | `routes/Territoire.tsx`, `components/MiniCourbe.tsx` |
| Courbe | L'évolution d'une mesure sur 24 heures, 7 ou 30 jours | `charts/trace.ts` |
| Chronologie de preuve | Les heures d'une prévision, dans l'ordre | `components/ChronologiePreuve.tsx` |
| Phrases | « Plus que d'habitude », écart moyen, verdict d'une prévision | `lib/clair.ts` |
| Sceau | Un dessin tiré de l'empreinte SHA-256 : deux empreintes différentes, deux dessins différents. Sans valeur cryptographique | `components/ui.tsx` |
| Battement | Les 96 passages de collecte des dernières 24 heures | `components/Battement.tsx` |
| Matrice de couverture | Les heures reçues, jour par jour | `lib/stats.ts` |
| Dix pastilles | L'intervalle en fréquence, avec la couverture mesurée | `components/ui.tsx` |
| Étiquette d'état | Un seul composant pour tous les états du 5.3 | `components/ui.tsx` |
| Bandeau synthétique | Impossible à masquer sur une démonstration | `components/ui.tsx` |

## 9. Règles des graphiques

1. La frontière du dernier relevé est obligatoire, avec son heure.
2. Publié en trait plein, prévu en losanges, intervalle en trait vertical.
3. Un horizon, une lame : pas de bande continue inventée entre 1, 3 et 6 heures.
4. Un trou commence après 90 minutes sans relevé. Il est hachuré.
5. L'axe des comptes part de zéro. L'occupation a un repère à 100 % et aucun plafond.
6. Les graduations suivent l'heure de l'Est, même pour un visiteur d'un autre fuseau.
7. Les hôpitaux partagent la même échelle.
8. Chaque graphique a un tableau équivalent et une description.
9. Aucune animation à l'ouverture d'une page.

## 10. Mots

| Pour dire | Écrire | Éviter |
| --- | --- | --- |
| Donnée publiée | « Chiffres de 13 h 52 » | « Temps réel », « Relevé » |
| Valeur absente | « n. d. », « Aucun chiffre publié » | « 0 » |
| Prévision | « Prévu vers 18 h 50 : 16, à 4 près » | « Prévision scellée », « L'IA prévoit » |
| Intervalle | « Entre 12 et 20, 8 fois sur 10 » | « q10 », « Fourchette garantie » |
| Écart | « La prévision était trop haute de 3 personnes » | « MAE », « Raté », « réussi » |
| Habitude | « Plus que d'habitude (entre 8 et 14) » | « P25 à P75 », « anormal » |
| Occupation élevée | « 112 % des civières occupées » | « Saturé », « débordé » |
| Comparaison | « Côte à côte » | « Meilleure urgence » |

Des faits datés, sans adjectif. Le vouvoiement. Formats du Québec : 14 h 05, 1 234, 98 %.

## 11. Accessibilité

- Contraste AA dans les deux thèmes, focus visible de 2 px.
- Aucune information portée par la couleur seule.
- Navigation complète au clavier, lien d'évitement, onglets aux flèches.
- Nouveaux relevés annoncés aux lecteurs d'écran sans couper la lecture.
- Zoom à 200 % sans perte, aucun défilement horizontal hors des tableaux.
- Heures dans des balises `time`, langue `fr-CA`.

Une partie de ces points est vérifiée par le [parcours navigateur](../../tests/browser/observatoire.py).

## 12. Écarts entre la revue et le site

| Prévu par la revue | Sur le site |
| --- | --- |
| DM Sans et DM Mono | Poppins et Geist Mono ([ADR 0006](../decisions/0006-typographie-poppins-et-retour-a-la-revue.md)) |
| Mode « rejeu » : revoir l'écran tel qu'il était à une date | Pas construit. Les prévisions passées se consultent par leur fiche |
| Bande « habituel à cette heure » sur les pistes | Une phrase à côté du chiffre, et les profils horaires sur la page Habitudes |
| La devise comme menu | Des noms de pages courants ([ADR 0013](../decisions/0013-un-site-pour-tout-le-monde.md)) |
| Interroger en panneau latéral | Une page « Poser une question », ouverte aussi depuis l'accueil |
| Une page à part pour les prévisions | Les prévisions sont sur la page de chaque hôpital ([ADR 0016](../decisions/0016-un-site-plus-leger.md)) |
| Rien sur les modèles | Une page « Fonctionnement technique », qui montre la collecte et les modèles |

## 13. Sources

Consultées le 6 décembre 2026.

- Prévision et incertitude : [Banque d'Angleterre](https://www.bankofengland.co.uk/quarterly-bulletin/1998/q1/the-inflation-report-projections-understanding-the-fan-chart), [Kay et coll.](https://vis.mit.edu/classes/6.859/readings/pdfs/Kay-WhenishIsMyBus.pdf), [Fernandes et coll.](https://idl.uw.edu/papers/uncertainty-bus), [CDC](https://www.cdc.gov/cove/data-visualization-types/forecast-chart.html), [Metaculus](https://metaculus.com/faq), [Highcharts](https://www.highcharts.com/blog/?p=31210)
- Données publiques : [Our World in Data](https://ourworldindata.org/redesigning-our-interactive-data-visualizations), [UKHSA](https://ukhsa-dashboard.data.gov.uk/), [Government Analysis Function](https://analysisfunction.civilservice.gov.uk/policy-store/data-visualisation-colours-in-charts), [Apple](https://developer.apple.com/videos/play/wwdc2022-110342)
- Produits et suivi : [Linear](https://linear.app/now/how-we-redesigned-the-linear-ui), [Vercel Geist](https://vercel.com/geist/colors), [Grafana](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/state-timeline/), [Datadog](https://docs.datadoghq.com/dashboards/guide/widget_colors), [GitLab](https://design.gitlab.com/data-visualization/color), [GitHub Status](https://www.githubstatus.com/)
- Technique : [accessibilité d'ECharts](https://echarts.apache.org/handbook/en/best-practices/aria/), [Fontsource](https://fontsource.org/fonts/geist-mono)
- Concept : [règlement des plis cachetés de l'Académie des sciences](https://www.academie-sciences.fr/pdf/archives/reglement_plis.pdf)
