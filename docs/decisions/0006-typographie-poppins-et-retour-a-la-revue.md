# ADR 0006 : typographie Poppins et application stricte de la revue design

Décision du 7 décembre 2026. **Statut : appliquée, menu et mots revus par l'[ADR 0013](0013-un-site-pour-tout-le-monde.md), logo remplacé le 23 décembre ([charte](../BRAND_IDENTITY.md#logo)).** Aucun engagement, coût ni droit n'est modifié : seule l'interface change.

## Contexte

Le 6 décembre, une seconde passe graphique a pris des libertés avec la [revue design](../design/DESIGN_RESEARCH.md) :

- barre latérale ;
- cartes de sites ;
- point « en direct » qui pulse ;
- nouveau logo ;
- police d'affichage à empattements ;
- grain et dégradés.

À l'usage, le résultat paraissait artificiel. Deux choses ont donc été décidées : revenir à la revue et adopter Poppins comme caractère de la plateforme.

## Décision

1. **La revue redevient la référence**, sections 4 à 8 :
   - en-tête bleu nuit portant les quatre verbes (Observer, Comprendre, Anticiper, Vérifier) ;
   - battement de collecte sous l'en-tête ;
   - accueil en pistes ([ADR 0004](0004-interface-pli-cachete.md)) ;
   - angles nets ;
   - « À jour » neutre, sans vert ;
   - logo d'origine ;
   - aucune pulsation, aucun compteur animé, aucune transition décorative ;
   - chargement sans scintillement.
2. **Poppins remplace DM Sans** pour le texte et les titres : graisses 400, 500, 600 et 700, licence OFL 1.1, servie localement par Fontsource.
3. **Les mesures restent en chasse fixe.** Le jeu de Poppins livré par Fontsource n'a pas de chiffres tabulaires (vérifié le 7 décembre 2026 avec fontTools) :
   - aucune fonction OpenType ;
   - largeurs des chiffres de 350 à 647 unités.

   Les valeurs, empreintes et identifiants passent donc en Geist Mono Variable, variante prévue au § 5.5 de la revue. Les heures écrites dans le texte restent en Poppins.
4. **Ajouts conservés hors revue.** On doit voir que la plateforme repose sur des modèles et un agent, et qu'elle tourne seule. Sont donc conservés :
   - la page **Moteur**, accessible depuis l'en-tête, qui donne l'état lu dans `/api/v1/engine` ;
   - la **chaîne** des cinq étapes, statique ;
   - la relecture de l'état toutes les 30 secondes, avec une annonce discrète à l'arrivée d'un relevé ;
   - la palette `Ctrl+K`, qui ouvre aussi « Interroger ».

## Conséquences

- Les parcours Playwright vérifient désormais :
  - les quatre verbes de l'en-tête ;
  - les trois pistes dans l'ordre géographique, avec leur chiffre comparé à l'API ;
  - le chargement de Poppins ;
  - l'absence de cartes, de bandeau d'accroche et de bouton flottant.
- Les couleurs et les durées viennent de `apps/web/src/design/tokens.css`, aligné sur le § 5.8 de la revue.

[ADR 0004](0004-interface-pli-cachete.md), [Revue design](../design/DESIGN_RESEARCH.md), [Charte](../BRAND_IDENTITY.md)
