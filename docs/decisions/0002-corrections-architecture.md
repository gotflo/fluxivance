# ADR 0002 : Corrections d'architecture après la revue du 6 décembre 2026

Décision du 6 décembre 2026, après une revue complète de l'architecture. Aucun engagement du cahier V6 n'est modifié ; la base réelle reste sur `0003_contrat_requis` (ADR 0001).

## Constats

| # | Constat | Conséquence |
| --- | --- | --- |
| 1 | Le registre prospectif (migration 0004, émission, rapprochement) n'avait **aucune lecture HTTP** : ni liste de prévisions, ni preuve, ni métriques de validation, ni export. | Les écrans Anticiper/Vérifier ne pouvaient montrer que des maquettes. |
| 2 | Aucun **worker prospectif** : les fonctions d'émission existaient sans planification, sans idempotence et sans porte G1 exécutable. | Risque d'émission réelle avant G1, ou d'absence d'émission après. |
| 3 | L'agent n'était pas un graphe : pas de LangGraph, pas de SSE, outils non typés, aucune vérification que les chiffres de la réponse proviennent des outils. | Exigences T11/T17 non couvertes. |
| 4 | Aucun **backtest** rolling-origin : pas de découpage temporel purgé, pas d'appariement des origines, pas d'intervalle calibré. | Comparaisons DL/ML/baselines impossibles à G6. |
| 5 | **Comparaison d'instants dans le fuseau de session** : à la bascule d'heure (3 nov.), Python compare naïvement deux instants du même fuseau en ignorant `fold`, ce qui inversait les contrôles de preuve. | Preuve fausse une heure par an. |
| 6 | Rang conforme calculé en flottant (`1 - 0,8` ne donne pas exactement `0,2`) : bornes asymétriques. | Intervalles biaisés. |
| 7 | L'image Docker de l'API n'embarquait ni `ml/` ni `packages/`, pourtant importés. | Conteneur en échec au démarrage. |
| 8 | Aucune CI ; `npm test` reposait sur l'expansion de jokers par le shell (échec sous Windows). | Régressions non détectées. |
| 9 | Tâche planifiée liée au `pwsh.exe` d'un outil tiers ; `setup` utilisait une API .NET 5+ absente de Windows PowerShell 5.1. | Arrêt silencieux de la collecte du 5 au 7 décembre. |
| 10 | L'observatoire local exigeait Node 20.19 ou plus à l'exécution (Vite preview). | Node n'est qu'un outil de construction. |
| 11 | Routes mélangées (assistant et administration dans le module de contexte), pas de limite de débit, journaux non structurés. | Surface d'exposition et maintenance. |

## Décisions

1. **Lecture du registre en lecture seule** (`apps/api/ledger.py`) : `/sites/{id}/forecasts`, `/forecasts/{id}/proof` (contrôles recalculés : chronologie, entrées connues au cutoff, empreinte des features, publication de l'observation après l'émission, erreur et couverture), `/validation/metrics` (MAE, biais, couverture, compétence vs persistance, éligibles/en attente) et exports CSV `forecasts`/`evaluation`. Tant que le registre est absent, l'API répond `status: awaiting_g1` (exports : 409) au lieu d'un vide ambigu.
2. **Worker prospectif séparé** (`services/forecasting/worker.py`) : refuse de tourner sans `forecasting.enabled = true` **et** un fichier de décision G1 existant ; une émission par (site, indicateur, modèle, origine) via `run_id` déterministe ; jamais de cible passée ; rapprochement des échéances et revue des vérifiées 48 h ; verrou consultatif ; session PostgreSQL en UTC. Le registre est fermé dans `config/sources.yaml`.
3. **Agent LangGraph** : garde (refus clinique, écriture, injection), puis planification déterministe (Qwen local autorisé seulement à l'intérieur de ce plan), puis outils typés en lecture seule, puis rédaction contrôlée ; tout nombre doit provenir des faits des outils, sinon `no_evidence`. SSE `progress / evidence / token / done / error`, 2 requêtes simultanées, 6 appels et 30 s au plus. Jeu de référence de 60 questions.
4. **Backtest pur** (`ml/evaluation`) : grille horaire sans imputation, découpage 60/20/20 purgé de 24 h, origines appariées, pinball/MASE/bootstrap par blocs, intervalles conformes appris sur la validation seule. Les archives réelles exigent `--allow-real-data` : la décision de les utiliser avant G1 appartient à l'utilisateur.
5. **UTC partout dans les comparaisons** : normalisation explicite (`as_utc`) dans la preuve, test au jour du changement d'heure.
6. **Outillage** : contexte Docker en liste blanche vérifié par un test d'import ; CI (pytest sur PostgreSQL 16 éphémère, build et tests web, construction Compose) ; `.env.example` sans secret ; scripts PowerShell compatibles 5.1 avec BOM ; observatoire local servi par l'API (repli SPA) ; `.gitattributes`.
7. **Droits** : le rôle de lecture reçoit `SELECT` sur les tables du registre si elles existent ; le rôle worker reçoit `SELECT, INSERT` (jamais `UPDATE`/`DELETE` : append-only).

## Limites

- La recette du modèle Qwen (fidélité de 95 % au moins, latence) et les inférences Chronos-2/TimesFM réelles restent à exécuter sur le matériel cible (G5, G6). Aucun poids n'a été téléchargé.
- La construction des images et la reprise Compose ne sont vérifiées qu'en CI ; le poste n'a pas de moteur Docker.
- Derrière Caddy, la limite de débit s'applique à l'adresse du proxy (globale). Corrigé le 29 décembre 2026 : chaque visiteur a son compte ([guide](../../infra/README.md#limite-de-lectures-par-visiteur)).

[ADR 0001](0001-developpement-pendant-g1.md), [ADR 0003](0003-hebergement-prototype.md), [Recette](../../reports/observatoire/recette.md)
