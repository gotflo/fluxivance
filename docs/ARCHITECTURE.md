# Guide de mise en œuvre — Fluxivance V6.0

Construire les interfaces entre services avec schémas Pydantic, migrations et tests de contrat ; ADR pour les changements. Aucun stockage non versionné des prévisions.

## Architecture et technologies

Architecture modulaire ; collecte et API séparées de l’inférence GPU et de l’agent.

> Flux de données  Sources qualifiées → collecteurs → PostgreSQL / brut → features as-of → baselines / ML / DL → registre immuable → validation prospective → API → observatoire et agent IA à outils.

| Module | Technologies et rôle |
| --- | --- |
| Fluxivance Data | Python 3.12, httpx, Pydantic, pandas, APScheduler ; polling, contrôle, archivage. |
| Fluxivance Context | zoneinfo, calendrier, GeoMet et autres connecteurs qualifiés ; géojointure et variables as-of. |
| Fluxivance Neural | PyTorch, chronos-forecasting, TimesFM, PEFT/LoRA, scikit-learn, LightGBM/XGBoost ; MLflow. |
| Fluxivance Verify | Python, SQLAlchemy, PostgreSQL ; rapprochement, scores, exports, jobs idempotents. |
| Fluxivance Insight | FastAPI / OpenAPI, React + TypeScript + Vite, ECharts, cartes de sites via coordonnées publiques (schéma local ou carte sans fond externe). |
| Fluxivance Agent | Qwen3-4B-Instruct-2507 quantifié, llama.cpp ou Ollama, LangGraph, Pydantic ; outils lecture seule et SSE. |
| Infrastructure | Docker Compose, PostgreSQL 16, Alembic, Caddy, GitHub Actions, pytest, Playwright, logs structurés. |

### Structure du dépôt

```text
CONTRIBUTING.md  README.md  docs/  config/  scripts/  apps/api/  apps/web/  services/{collectors,context,forecasting,validation,agent}/  packages/features/  ml/{baselines,deep,evaluation}/  infra/  migrations/  tests/  reports/
```

Planificateur séparé ; worker d’inférence indépendant et GPU local si utile. Pas de Kafka/Kubernetes obligatoire. Territoires YAML ; modèles, schémas, licences et artefacts versionnés.

## Modèle de données

PostgreSQL ; clés explicites, révisions et données brutes conservées.

| Table / clé primaire | Champs et contraintes essentiels |
| --- | --- |
| territory (id) | name, timezone, calendar_version, active. |
| site (id) | territory_id FK, provider_site_id unique par source, name, lat, lon, active. |
| source (id) | url, licence, attribution, enabled, schema_version, freshness_limit_min, qualification_status, checked_at, rights_scope. |
| raw_snapshot (id) | source_id FK, fetched_at, http_status, sha256, uri, schema_version ; unique source + hash + date de récupération. |
| ed_observation (id) | site_id, observed_at, known_at, ingested_at, raw_id, revision, patients_present, patients_waiting, stretchers_functional, occupied, occupancy_pct, over24h, over48h, stay_*_h, quality_flags ; unique site + observed_at + revision. |
| weather_observation (id) | station_id, observed_at, known_at, raw_id, temp_c, humidity_pct, wind_kmh, visibility_km, pressure_kpa, quality_flags ; uniquement connecteur qualifié. |
| feature_snapshot (id) | site_id, origin_at, cutoff_at, feature_version, JSONB values, source_revision_ids, sha256. |
| model_registry (version) | artifact_uri, base_model, revision, git_commit, train_range, config, metrics, status, created_at, licence. |
| forecast (id UUID) | site_id, origin_at, generated_at, target_at, horizon_h, lead_min, metric, point, q10, q90, risk, baseline, model_version, feature_id, run_id, status, sha256 ; unique run + site + horizon + metric. |
| evaluation (id) | forecast_id FK, observation_id FK nullable, evaluator_version, status, matched_at, actual, error, abs_error, sq_error, covered, brier ; révisions append-only. |
| job_run (id) | job_name, started_at, finished_at, status, rows, error_code, source_id. |

Index : site + observed_at DESC ; forecast target_at/status via jointure ; evaluation forecast_id ; job_run source_id + started_at. Le rôle applicatif de prévision ne reçoit pas UPDATE/DELETE sur forecast ; stockage brut protégé ; migration et backup testés.

## Contrats API

REST /api/v1, JSON, ISO 8601 UTC, pagination, unités explicites ; OpenAPI généré par FastAPI.

| Route | Entrées / sortie |
| --- | --- |
| GET /territories | Liste des territoires et timezone. |
| GET /sites?territory=saguenay | Permis, nom, coordonnées, statut. |
| GET /sites/{id}/latest | Relevé, observed_at, known_at, age_min, stale, source, units. |
| GET /sites/{id}/history | from, to, metric, cursor ; points et qualité. Limite 10 000 points. |
| GET /sites/{id}/forecasts | metric, horizon, from, to, mode ; point, q10/q90, target_at, statut, model_version. |
| GET /forecasts/{id}/proof | Prévision figée, métadonnées d’entrée, observation et évaluation, baseline, attribution. |
| GET /validation/metrics | site, metric, horizon, from/to, season, model ; MAE/RMSE/biais, n, coverage, baseline, missing. |
| GET /context | territory, from/to ; calendrier et météo qualifiée, disponibilité, sources. |
| GET /reports/export | type=observations\|forecasts\|evaluation ; CSV paginé/borné. |
| GET /health ; GET /sources | Statut technique, dernier succès, erreur, fraîcheur ; pas de secrets. |
| POST /assistant/query | Question, territory_id, site_ids, période ; réponse structurée, preuves, dates, limitations ; SSE (Accept: text/event-stream). Voir annexe C. |

### Exemple de réponse /forecasts/{id}/proof (fictif)

```text
{
  "forecast_id": "f-demo-01", "site_id": "51218394",
  "metric": "patients_waiting", "origin_at": "2026-12-03T14:50:00Z",
  "generated_at": "2026-12-03T15:02:00Z", "target_at": "2026-12-03T17:50:00Z",
  "horizon_h": 3, "lead_min": 168, "point": 20, "q10": 14, "q90": 27,
  "actual": 22, "absolute_error": 2, "status": "verified",
  "model_version": "demo", "baseline": 18, "source": "MSSS via patient.quebec"
}
```

Codes : 200 pour données présentes ou statut explicite, 400/422 validation, 404 identifiant inconnu, 429 débit, 503 service indisponible. Null ≠ zéro. Endpoints lecture publique limités ; gestion admin authentifiée. Exemple non réel.

## Interfaces et parcours

Un observatoire professionnel, responsive et centré sur la preuve plutôt que le classement des urgences.

| Écran | Contenu / interaction |
| --- | --- |
| Accueil territoire | Trois cartes ; présents, attente, occupation, heure de relevé, état source. Changement de territoire sans changement de code. |
| Fiche établissement | Courbes historiques, filtres 24 h/7 j/30 j selon couverture, profils horaires, saisons, unités, export. |
| Prévisions | Courbe observée + future, intervalles, 1/3/6 h ; statut expérimental/qualifié/abstention, fraîcheur et référence. |
| Contexte | Calendrier, météo et routes qualifiées ; provenance et variables utilisées. |
| Validation | Prédit vs observé, erreur, baseline, couverture, filtre site/cible/horizon/saison/version, lien vers preuve. |
| Assistant | Agent conversationnel : état, tendance, comparaison, prévision, preuve, performance ; appels d’outils et citations. |
| Administration | État des tâches, révisions, sources, dérive, logs, modèle en service ; accès protégé. |

### Parcours de démonstration

Choisir Saguenay → consulter Jonquière → sélectionner patients en attente et horizon 3 h → ouvrir une prévision échue → afficher observation, erreur, baseline et intervalle → exporter le rapport. Rejouer un épisode historique réellement archivé avec les informations connues à l’époque, sans produire une fausse prévision prospective.

### Agent analytique autonome

Fluxivance Agent : Qwen3-4B-Instruct-2507, LangGraph et outils get_latest, get_history, get_forecasts, get_proof, get_metrics, get_context. Calculs SQL/Python, validation, sources et dates ; SSE. Lecture seule, refus clinique et repli déterministe. Voir annexe C.

## Déploiement, sécurité et budget

Aucune démarche administrative obligatoire. Les ressources sous licence compatible sont admises ; tout achat exige accord préalable.

### Infrastructure et exploitation

Docker Compose : db, api, scheduler, web et workers IA. VPS CPU 2–4 vCPU, 4–8 Go RAM, 60–100 Go SSD pour le socle ; GPU local pour entraînement/inférence si nécessaire. TLS, firewall, secrets hors Git, sauvegarde chiffrée quotidienne. Mesurer RAM/VRAM, débit et coûts avant exposition publique.

| Poste | Estimation CAD | Hypothèse |
| --- | --- | --- |
| Données publiques | 0 $ | Socle MSSS/miroir, calendrier, ECCC ; ressources sous licence validées. |
| Logiciels / ML local | 0 $ | PyTorch et modèles Apache 2.0 ; GPU local si disponible. GPU cloud facultatif, hors total. |
| VPS | 15–35 $/mois | Provision de conception, pas un devis ni tarif vérifié. |
| Sauvegarde externe | 3–10 $/mois | Volume initial ; coûts à surveiller. |
| Nom de domaine | 15–30 $/an | Facultatif ; usage local sans domaine. |
| Total hébergé | 231–570 $/an | 12 × (15+3 à 35+10) + domaine ; avant taxes. |
| Développement | 320–480 h | Travail personnel non valorisé dans le budget d’hébergement. |

Développement local : 0 $ de services additionnels si matériel disponible, hors électricité. Budget VPS = socle CPU uniquement ; hébergement IA/GPU ou licence payante sur devis et accord. Mesurer stockage après 7 jours ; dédupliquer et compresser les snapshots.

### Exigences non fonctionnelles

NF01 — disponibilité interne visée 99 % mensuelle, hors panne externe identifiée ; NF02 — lecture p95 < 1 s à 50 utilisateurs concurrents ; NF03 — sauvegarde RPO ≤ 24 h et RTO ≤ 4 h ; NF04 — interface clavier et mobile, contraste lisible ; NF05 — aucune clé privée côté navigateur, droits minimaux et journalisation des opérations. Objectifs de recette à mesurer, non SLA.

### Protection et maintenance

Données agrégées seulement ; aucune identification patient ni saisie de renseignements médicaux. Lecture publique à débit limité ; admin protégé. Dépendances verrouillées, scans de vulnérabilité, tests CI, journaux structurés, alertes techniques locales ; rotation de logs. Vérifier périodiquement les licences et la disponibilité source ; désactiver proprement une source retirée.
