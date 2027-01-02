# Suivi des exigences

État au 2 janvier 2027 des 24 exigences du [cahier des charges](CAHIER_DES_CHARGES.md#exigences-fonctionnelles). Les tests T01 à T18 y sont [décrits](CAHIER_DES_CHARGES.md#tests-et-critères-de-recette). L'avancement par jalon est dans les [jalons](DEVELOPMENT_ROADMAP.md).

**Fait** : la recette est passée et la preuve est citée. **En partie** : utilisable, avec un reste nommé. **En attente** : dépend d'une date.

| Exigence | Tests | État | Où on en est |
| --- | --- | --- | --- |
| F01 Territoire et sites | T01, T03 | Fait | Un quatrième hôpital s'ajoute par configuration, vérifié sur données synthétiques |
| F02 Collecte toutes les 15 minutes | T01, T02 | Fait | Sept jours sans passage manqué, trous du fournisseur expliqués ([ADR 0008](decisions/0008-ouverture-g1.md)) |
| F03 Archive brute | T02, T06, T12 | Fait | Fichiers relus, empreintes contrôlées, aucun doublon au rejeu |
| F04 Contrôle des champs | T02, T04 | Fait | Flux courant en service. Les archives historiques restent des fichiers, hors de la base ([ADR 0017](decisions/0017-archives-historiques-hors-de-la-base.md)) |
| F05 État et fraîcheur | T01, T10 | Fait | États « À jour » et « Chiffres anciens » après 120 minutes, trous hachurés, passages des dernières 24 heures |
| F06 Historique et export | T03, T10 | Fait | Filtres par hôpital, mesure et date, CSV avec provenance |
| F07 Calendrier | T03 | Fait | Fériés et changements d'heure testés |
| F08 Sources de contexte | T01, T05 | Fait | Météo qualifiée puis écartée, faute de gain ([ADR 0010](decisions/0010-meteo-et-alerte.md)) |
| F09 Entrées connues à l'heure de coupure | T03, T05 | Fait | Une valeur future est refusée par le code et par la base |
| F10 Modèles simples | T03, T08 | Fait | Trois modèles en service depuis le 20 décembre |
| F11 Registre immuable | T06 | Fait | Modification et suppression refusées, même en administrateur |
| F12 Rapprochement | T03, T07 | Fait | Dix minutes de tolérance, 24 heures de grâce, corrections tardives gardées |
| F13 Scores | T08 | Fait | Erreurs, biais, couverture et effectifs vérifiés sur des cas calculés à la main |
| F14 Fiche de preuve | T07, T10 | Fait | Fiches réelles vérifiées à l'écran le 23 décembre ([recette](../reports/observatoire/recette.md)) |
| F15 Abstention | T01, T07, T15 | Fait | Motif inscrit au registre et affiché |
| F16 Modèles d'apprentissage | T09, T13 à T16 | Fait | LightGBM, Chronos-2 et TimesFM comparés sur archives, LightGBM en ombre. Deux pistes essayées et non retenues : apprendre de toutes les urgences ([étude](../reports/backtest/toutes_urgences_20261223/README.md)), adapter Chronos-2 ([étude](../reports/backtest/adaptation_20261229/README.md)) |
| F17 Intervalles | T09, T16 | En partie | LightGBM et Chronos-2 calibrés, mais trop étroits sur le réel : 70 à 77 % pour 80 % visés. TimesFM non calibré |
| F18 Ablations | T09, T16 | Fait | Pour LightGBM, seul le calendrier compte nettement ([rapport](../reports/backtest/ablations_20261223/README.md)). Pour Chronos-2, l'adaptation retire 4,7 % d'erreur au test ([étude](../reports/backtest/adaptation_20261229/README.md)) |
| F19 Bilans à 30, 60 et 90 jours | T07 à T09 | En attente | Règle écrite d'avance ([ADR 0011](decisions/0011-regle-des-bilans.md)), outil prêt. Premier bilan le 20 janvier 2027 |
| F20 Assistant | T10, T11, T17, T18 | En partie | Refus et charge tenus. 90 % de réponses justes pour 95 % visés ([recette](../reports/agent/README.md)) |
| F21 Alerte de dépassement | T07 à T09 | Fait | Étudiée puis désactivée : elle n'annonce rien d'avance ([rapport](../reports/backtest/alerte_20261223/README.md)). À remesurer sur les prévisions réelles |
| F22 Administration | T01, T06, T10 | Fait | Journaux de collecte protégés par un jeton |
| F23 Export et rejeu | T02, T06, T07 | Fait | 7 128 prévisions et 11 808 évaluations refaites à l'identique depuis les fichiers bruts |
| F24 Déploiement et sauvegarde | T10, T12, T15 | Fait | Copie chaque nuit hors de la VM, reprise sur une VM neuve en 30 min 32 s |

## Ce qui n'est pas entièrement tenu

**T10, charge.** La cible est de 1 seconde pour 95 % des lectures avec 50 lecteurs simultanés. Mesuré sur la petite VM le 29 décembre, avec des listes allégées : 11 séries sur 12 la tiennent, entre 0,56 et 0,81 seconde, et une la dépasse à 1,26 seconde. Un lecteur seul attend moins de 0,25 seconde. Détail dans la [recette](../reports/observatoire/recette.md).

**T17, justesse de l'assistant.** 90 % au lieu de 95 %. Jalon accepté ainsi, objectif conservé ([ADR 0015](decisions/0015-acceptation-g4-g5-et-droits.md)). Le site en ligne n'a pas le modèle et s'abstient souvent.
