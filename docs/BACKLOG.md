# Tickets de réalisation V6.0

État au 7 décembre 2026. **G1 est ouvert et incomplet** : 32 heures couvertes sur 168 par site au 7 décembre à 03 h 05 UTC, après une interruption du poste du 5 au 7 décembre. La collecte a repris le 7 décembre à 01 h 54 UTC. L’interface suit la revue « pli cacheté », avec Poppins pour le texte, et sa recette Playwright passe. Depuis le 7 décembre à 10 h 15 UTC, une collecte en ligne sur GitHub Actions s’ajoute au poste, après acceptation de l’ADR 0005 par le titulaire ; la base réelle est passée à la migration 0005 le même jour, registre de prévision vide. Le titulaire a choisi le serveur Oracle Cloud gratuit le 7 décembre (ADR 0003 et 0007) : le compte et la VM sont à créer par lui, le déploiement est préparé et sa plateforme démarre dans la CI sur x86 et ARM64. La recette T10 devra être mesurée sur le serveur cible. [Recette de l’observatoire](../reports/observatoire/recette.md) · [ADR 0001 périmètre](decisions/0001-developpement-pendant-g1.md) · [ADR 0002 corrections](decisions/0002-corrections-architecture.md) · [ADR 0003 hébergement](decisions/0003-hebergement-prototype.md) · [ADR 0004 interface](decisions/0004-interface-pli-cachete.md) · [ADR 0005 collecte en ligne](decisions/0005-collecte-en-ligne.md) · [ADR 0006 typographie](decisions/0006-typographie-poppins-et-retour-a-la-revue.md) · [ADR 0007 exploitation sans poste](decisions/0007-exploitation-sans-poste.md) · [Ordre des jalons](DEVELOPMENT_ROADMAP.md)

## Jalons

| Jalon | Contenu selon le guide V6.0 | État au 7 décembre 2026 |
| --- | --- | --- |
| G1 Données | Sept jours de couverture, journaux et interruptions examinés | Ouvert, incomplet. Nouvelle interruption le 7 décembre de 10 h 54 à 23 h 16 UTC ; la fenêtre de sept jours recommence quand la collecte est continue (ADR 0007) |
| G2 Socle | Trois sites et historique ; météo activée seulement après recette | Trois sites et historique local disponibles. Import historique et météo à qualifier |
| G3 Registre prospectif | Features au cutoff, baselines, `forecast` append-only, rapprochement | Code testé en base synthétique. Tables créées dans la base réelle le 7 décembre (migrations 0004 et 0005), vides et porte fermée. Ouverture après G1 |
| G4 MVP expérimental | Validation, preuve, exports, tests UTC, sauvegarde et reprise | Écrans et fiche de preuve livrés et recettés sur la démonstration synthétique. Première fiche réelle après les premières échéances |
| G5 Démonstration | Agent Qwen3-4B, LangGraph, SSE, sécurité ; bilan G3+30 si échu | Consultation déterministe en SSE disponible. Poids Qwen à télécharger sur autorisation |
| G6 Rapport neuronal | Chronos-2, TimesFM et ML contre les baselines ; champion ou repli | Comparatif rétrospectif du 12 décembre : poids réels sur GPU, mêmes origines que les baselines, champion simple choisi sur la validation ([rapport](../reports/backtest/retrospectif_20261212/README.md)). Volet ML classique et validation prospective à réaliser |
| G7 Livraison technique | LoRA ou TFT si éligibles, ablations, robustesse, déploiement | À réaliser |
| G3 + 30, 60 et 90 jours | Bilans prospectifs distincts par site, cible et horizon | Démarrent avec les premières émissions de G3 |

## Tickets

| Ticket | Étape et dépendances | Recette | Preuve ou livrable attendu | Statut |
| --- | --- | --- | --- | --- |
| F01 Configuration | S1, registre | T01, T03 | Sélection immuable dans chaque nouveau lot et ajout d’un quatrième site sur fixture | PASS sur le périmètre S1 |
| F02 Collecte hospitalière | S1, F01 et droits | T01, T02 | Journaux sur sept jours pour les trois permis et bilan des interruptions | En observation. 161 passages au 7 décembre, dont 59 échecs ou reprises réseau (`ConnectError`, 3 au 5 décembre) et aucun passage du 5 au 7 décembre. Collecte en ligne active depuis le 7 décembre à 10 h 15 UTC (ADR 0005) : premier passage HTTP 200, importé dans la base réelle sans doublon. Le planificateur de GitHub n’a lancé qu’un passage sur 52 créneaux le 7 décembre, et le poste a échoué de 10 h 54 à 23 h 12 UTC : déclenchement externe et contrôle G1 en ligne proposés (ADR 0007). Depuis le 11 décembre : collecteur sur la VM Oracle (poste en pause) et déclenchement externe des deux workflows en service |
| F03 Archive brute | S1, F02 | T02, T06, T12 | Gzip relus, empreintes, transaction et rejeu sans doublon métier | PASS sur le périmètre S1 |
| F04 Normalisation | S1–S2, F02–F03 | T02, T04 | Colonnes, contrôles de qualité et révisions, puis import historique | Flux courant testé, historique à réaliser |
| F05 État et fraîcheur | S2, F02–F04 | T01, T10 | Affichage d’un lot frais, périmé et indisponible | Battement de collecte (96 créneaux de 15 minutes), états « À jour » et « Périmé » au-delà de 120 minutes, trous hachurés. Contrôles de charge à répéter sur le serveur cible |
| F06 Historique et export | S2–S4, F04 | T03, T10 | Historique et CSV filtrés par installation, date et unité | Parcours Playwright du 7 décembre : 7 jours, occupation, tableau et CSV de 35 relevés sourcés. Pagination et révisions testées |
| F07 Calendrier | S2, F01 | T03 | Tests des fériés et des deux transitions horaires | Calendrier America/Toronto versionné, fériés et transitions testés |
| F08 Sources contextuelles | S1–S2, droits et géographie | T01, T05 | Qualification par variable, sept jours de suivi ou désactivation motivée | Audit fourni, connecteurs désactivés |
| F09 Features au cutoff | S3, F04, F07 et F08 si qualifiée | T03, T05 | Captures d’entrée et rejet d’une valeur future | Retards et moyennes hospitalières testés sur données synthétiques, contexte externe désactivé |
| F10 Baselines | S3, F09 | T03, T08 | Prévision future émise avec version et origine | Persistance et naïfs quotidien et hebdomadaire testés sur données synthétiques |
| F11 Registre immuable | S3, F10 | T06 | Émissions append-only et tests des privilèges | Migration 0004, concurrence et refus de modification testés en base synthétique |
| F12 Rapprochement | S3, F04, F11 | T03, T07 | États de rapprochement et révisions d’évaluation | Tolérance de dix minutes, délai de grâce et corrections tardives testés sur fixtures |
| F13 Scores | S3–S4, F12 | T08 | Scores sur fixtures et effectifs par site et horizon | MAE, RMSE, biais, effectifs et dénominateurs vérifiés sur fixtures |
| F14 Preuve par prévision | S4, F09–F13 | T07, T10 | Reconstruction d’une émission et de son évaluation | Fiche en sept sections avec sceau, chronologie et recalcul local, recettée sur la démonstration synthétique. Première fiche d’émission réelle en attente |
| F15 Abstention | S3–S4, F05, F09–F12 | T01, T07, T15 | Trace d’abstention et taux de couverture | Origine périmée, mesure absente et semaine incomplète testées sur fixtures |
| F16 ML et Deep Learning | S6, F09 à F13 | T09, T13 à T16 | Comparaison Chronos-2, TimesFM, ML et baselines sur les mêmes origines | Chronos-2 et TimesFM comparés aux baselines le 12 décembre sur 45 combinaisons (rétrospectif, disponibilité reconstruite). Modèle ML classique en attente |
| F17 Intervalles | S6, F13, F16 | T09, T16 | Calibration hors test et couverture des quantiles par horizon | Forme et ordre des quantiles testés sur sorties synthétiques, calibration en attente |
| F18 Ablations | S6–S7, F08, F16 | T09, T16 | Comparaisons appariées et résultats négatifs conservés | À réaliser |
| F19 Bilans prospectifs | G3 + 30/60/90 jours, F11–F13 | T07–T09 | Trois bilans datés avec effectifs, exclusions et couverture | En attente des émissions de G3 |
| F20 Agent local | S5, F05, F12–F14 | T10, T11, T17, T18 | Outils en lecture seule, SSE, preuves, refus et repli | Consultation sourcée et repli local disponibles, contrat Qwen testé avec un double. Recette G5 du modèle à réaliser |
| F21 Alerte expérimentale | S6–S7, F12, F13, F17 | T07–T09 | Score de Brier, faux positifs et décision d’activation | À réaliser |
| F22 Administration et audit | S1–S7, F02–F03 | T01, T06, T10 | Journaux et état des tâches, puis accès opérateur | Journaux et accès opérateur local disponibles, refus sans jeton testé |
| F23 Export et rejeu | S1–S4, F03, F09–F12 | T02, T06, T07 | Relecture du brut, puis reconstitution des entrées et sorties de prévision | Relecture hospitalière et export local vérifiés, reconstitution d’une prévision limitée aux fixtures |
| F24 Déploiement et sauvegarde | S1–S7, F03, F22–F23 | T10, T12, T15 | Migrations, restauration, chronométrage et guide de déploiement | Restauration vérifiée en local, paquet de migration testé, guide Oracle Cloud Always Free rédigé, serveur choisi par le titulaire. Docker absent du poste : la CI construit et démarre la plateforme sur x86 et ARM64 (`check_stack.sh` : API derrière le site, migration, redémarrage, sauvegarde relue, import de la branche et contrôle G1). Préparation de la VM, bascule, minuteries, charge et restauration sur la VM à valider |

Les sept jours de collecte, les bilans à 30/60/90 jours après les premières émissions prospectives et les contrôles de déploiement restent des décisions de recette distinctes. Deux archives sont en exploitation : l’archive locale du poste et la branche publique `archive`, réimportée dans la base locale. [Critères d’acceptation](ACCEPTANCE_CRITERIA.md) · [Protocole de validation](VALIDATION_PROTOCOL.md) · [Infrastructure et limites de la recette actuelle](../infra/README.md)
