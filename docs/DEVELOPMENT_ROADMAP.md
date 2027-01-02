# Jalons

Où en est le projet au 2 janvier 2027 et ce qui vient ensuite. Le contenu exigé pour chaque jalon est dans le [cahier des charges](CAHIER_DES_CHARGES.md#contrôle-des-jalons-et-livraison), le détail par exigence dans le [suivi](BACKLOG.md).

## Vue d'ensemble

| Jalon | Contenu | État |
| --- | --- | --- |
| G1 | Sept jours de collecte continue | Accepté le 20 décembre |
| G2 | Trois hôpitaux, historique, contexte | Fait. Archives gardées hors de la base |
| G3 | Registre des prévisions | En service depuis le 20 décembre |
| G4 | Produit utilisable : écrans, preuves, sauvegarde | Accepté le 31 décembre, avec une réserve sur la charge |
| G5 | Assistant | Accepté le 31 décembre, objectif de justesse manqué |
| G6 | Comparatif des modèles | Fait sur archives, à confirmer sur le réel |
| G7 | Livraison technique | En cours |
| Bilans | 30, 60 et 90 jours de prévisions réelles | 20 janvier, 19 février et 21 mars 2027 |

## Détail

**G1, données.** Aucun passage manqué en sept jours, un lot pour 165 heures sur 168, les nombres de patients pour 122. Les trous viennent du fournisseur et ne sont jamais comblés ([ADR 0008](decisions/0008-ouverture-g1.md)).

**G2, socle.** Les trois hôpitaux et leurs relevés sont en base depuis le 3 décembre. La météo a été étudiée puis écartée, faute de gain ([ADR 0010](decisions/0010-meteo-et-alerte.md)). Les archives d'août à décembre servent à l'apprentissage mais n'entrent pas dans la base ([ADR 0017](decisions/0017-archives-historiques-hors-de-la-base.md)).

**G3, registre.** Prévisions à 1, 3 et 6 heures pour les trois hôpitaux depuis le 20 décembre à 10 h 33 UTC, scellées avant l'échéance puis vérifiées. Les 7 128 premières ont été refaites à l'identique depuis les fichiers bruts.

**G4, produit utilisable.** Fiches de preuve réelles vérifiées à l'écran le 23 décembre. Reprise complète sur une VM neuve en 30 min 32 s ([recette](../reports/observatoire/recette.md)). Accepté avec une réserve sur la charge ([ADR 0015](decisions/0015-acceptation-g4-g5-et-droits.md)).

**G5, assistant.** Aucune donnée livrée aux 228 questions à refuser, dix questions servies à la fois, 90 % de réponses justes sur des questions neuves pour un objectif de 95 % ([recette](../reports/agent/README.md)). En ligne, il répond par règles, sans le modèle.

**G6, modèles.** Sur archives, LightGBM fait mieux que le meilleur modèle simple dans 37 cas sur 45, TimesFM 2.5 dans 33, Chronos-2 dans 31. Rejoué sur la semaine du 13 au 20 décembre, LightGBM ne gagne qu'à 6 heures. Les premiers jours réels sont meilleurs, mais trop courts pour conclure : il reste en ombre ([ADR 0009](decisions/0009-modeles-en-ombre.md)).

**G7, livraison.** Ablations, pannes provoquées et guide d'exploitation faits. Chronos-2 adapté aux urgences du Québec se trompe moins qu'avant (4,7 % au test), sans dépasser assez LightGBM pour le rejoindre en ombre ([étude](../reports/backtest/adaptation_20261229/README.md)). Reste à confirmer le suivi des modèles sans MLflow ([ADR 0014](decisions/0014-suivi-des-modeles-sans-mlflow.md)).

## Ce qui reste, dans l'ordre

1. Confirmer ou refuser l'[ADR 0014](decisions/0014-suivi-des-modeles-sans-mlflow.md) (modèles suivis sans MLflow).
2. Réapprendre LightGBM chaque semaine : une seule commande, `scripts/reapprendre.ps1`.
3. En février, mesurer « d'habitude » sur 60 jours de nos propres relevés.
4. Surveiller la charge : la cible d'une seconde pour 50 lecteurs est tenue dans 11 séries sur 12 depuis le 29 décembre.
5. Publier les trois bilans à leurs dates.
6. Améliorer l'assistant à partir de vraies questions.
7. Refaire l'étude de la météo après l'hiver.

## Dates à ne pas manquer

| Date | Quoi |
| --- | --- |
| 20 janvier 2027 | Bilan à 30 jours |
| 19 février 2027 | Bilan à 60 jours |
| 21 mars 2027 | Bilan à 90 jours |
