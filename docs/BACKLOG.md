# Tickets de réalisation V6.0

Le statut est arrêté au 3 décembre 2026. Les contrôles S1 sont documentés dans la revue. Les preuves des jalons ultérieurs sont les livrables attendus. [Revue S1](../reports/data_audit/revue_s1_20261203/revue.md) · [Exigences et scénarios de recette](CAHIER_DES_CHARGES.md) · [Ordre des jalons](DEVELOPMENT_ROADMAP.md)

| Ticket | Étape et dépendances | Recette | Preuve ou livrable attendu | Statut |
| --- | --- | --- | --- | --- |
| F01 Configuration | S1, registre | T01, T03 | Sélection immuable dans chaque nouveau lot et ajout d’un quatrième site sur fixture | PASS sur le périmètre S1 |
| F02 Collecte hospitalière | S1, F01 et droits | T01, T02 | Journaux sur sept jours pour les trois permis et bilan des interruptions | En observation |
| F03 Archive brute | S1, F02 | T02, T06, T12 | Gzip relus, empreintes, transaction et rejeu sans doublon métier | PASS sur le périmètre S1 |
| F04 Normalisation | S1–S2, F02–F03 | T02, T04 | Colonnes, contrôles de qualité et révisions, puis import historique | Flux courant testé, historique à réaliser |
| F05 État et fraîcheur | S2, F02–F04 | T01, T10 | Affichage d’un lot frais, périmé et indisponible | À réaliser |
| F06 Historique et export | S2–S4, F04 | T03, T10 | Historique et CSV filtrés par installation, date et unité | À réaliser |
| F07 Calendrier | S2, F01 | T03 | Tests des fériés et des deux transitions horaires | À réaliser |
| F08 Sources contextuelles | S1–S2, droits et géographie | T01, T05 | Qualification par variable, sept jours de suivi ou désactivation motivée | Audit fourni, connecteurs désactivés |
| F09 Features au cutoff | S3, F04, F07 et F08 si qualifiée | T03, T05 | Captures d’entrée et rejet d’une valeur future | À réaliser |
| F10 Baselines | S3, F09 | T03, T08 | Prévision future émise avec version et origine | À réaliser |
| F11 Registre immuable | S3, F10 | T06 | Émissions append-only et tests des privilèges | À réaliser |
| F12 Rapprochement | S3, F04, F11 | T03, T07 | États de rapprochement et révisions d’évaluation | À réaliser |
| F13 Scores | S3–S4, F12 | T08 | Scores sur fixtures et effectifs par site et horizon | À réaliser |
| F14 Preuve par prévision | S4, F09–F13 | T07, T10 | Reconstruction d’une émission et de son évaluation | À réaliser |
| F15 Abstention | S3–S4, F05, F09–F12 | T01, T07, T15 | Trace d’abstention et taux de couverture | À réaliser |
| F16 ML et Deep Learning | S6, F09–F13 | T09, T13–T16 | Comparaison Chronos-2, TimesFM, ML et baselines sur les mêmes origines | À réaliser |
| F17 Intervalles | S6, F13, F16 | T09, T16 | Calibration hors test et couverture des quantiles par horizon | À réaliser |
| F18 Ablations | S6–S7, F08, F16 | T09, T16 | Comparaisons appariées et résultats négatifs conservés | À réaliser |
| F19 Bilans prospectifs | G3 + 30/60/90 jours, F11–F13 | T07–T09 | Trois bilans datés avec effectifs, exclusions et couverture | En attente des émissions de G3 |
| F20 Agent local | S5, F05, F12–F14 | T10, T11, T17, T18 | Outils en lecture seule, SSE, preuves, refus et repli | À réaliser |
| F21 Alerte expérimentale | S6–S7, F12, F13, F17 | T07–T09 | Score de Brier, faux positifs et décision d’activation | À réaliser |
| F22 Administration et audit | S1–S7, F02–F03 | T01, T06, T10 | Journaux et état des tâches, puis accès opérateur | Journaux locaux disponibles |
| F23 Export et rejeu | S1–S4, F03, F09–F12 | T02, T06, T07 | Relecture du brut, puis reconstitution des entrées et sorties de prévision | Relecture hospitalière vérifiée |
| F24 Déploiement et sauvegarde | S1–S7, F03, F22–F23 | T10, T12, T15 | Migrations, restauration, chronométrage et guide de déploiement | Restauration locale vérifiée, recette finale à réaliser |
