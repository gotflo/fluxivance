# Fluxivance — Cahier des charges V6.0

Transcription intégrale de la version Word de référence (3 décembre 2026).

**DOCUMENT DE RÉFÉRENCE  /  DÉVELOPPEMENT PRODUIT**

Fluxivance

Cahier des charges

Predictive Healthcare Intelligence
L’intelligence qui anticipe les flux hospitaliers.

Cas d’application initial : Chicoutimi, Jonquière et La Baie (Saguenay, Québec). Architecture réutilisable pour d’autres territoires disposant de données publiques compatibles.

**Version 6.0  •  3 décembre 2026  •  Référence finale de conception**

> Principe directeur  Aucune donnée privée ni démarche administrative. Ressources ouvertes ou sous licence accessible et compatible ; accès et droits testés avant activation. Deep Learning et agent IA intégrés au projet.

### Finalité

Transformer les relevés hospitaliers agrégés et leur contexte territorial en informations vérifiables : état actuel, prévisions probabilistes, explications et confrontation systématique aux observations futures. Aucun conseil médical ou de destination.

### Livraison attendue

Plateforme web indépendante, archive auditable, moteur de prévision Deep Learning, moteur de validation prospective, agent IA à outils, rapports, documentation et déploiement reproductible.

Devise : Observer · Comprendre · Anticiper · Vérifier. Nom retenu pour le projet ; disponibilité juridique et domaine non confirmés. Les seuils, délais et coûts sont des objectifs. Aucun modèle local n’a encore été entraîné ou évalué.

**SECTION 01  /  FLUXIVANCE**

## Synthèse et périmètre

Décision de conception : priorité au produit, à la disponibilité des données et à la preuve de performance.

Fluxivance est un observatoire générique d’achalandage des urgences, fondé sur les données ouvertes et le Deep Learning. Saguenay est le premier cas d’application, non le commanditaire. L’architecture doit accueillir d’autres territoires par configuration.

| Inclus et réalisable | Hors périmètre |
| --- | --- |
| Relevés agrégés publics ; collecte horaire, historique local et indicateurs comparables. | Dossiers individuels, arrivées/départs, triage, diagnostic, temps d’attente individuel. |
| Calendrier, météo, routes et archives autorisées : activation après test local documenté. | Données non accessibles ou droits incompatibles ; aucune dépendance à une source non qualifiée. |
| Prévisions 1/3/6 h ; 12/24 h si validées ; baselines, ML et Deep Learning obligatoires à comparer. | Optimisation clinique, simulation de flux sans données et prévisions non qualifiées en service. |
| Comparaison des trois sites, exports et agent IA local à appels d’outils. | Partenariat, accès au SI hospitalier, choix de destination, gestion du personnel et transferts. |

### Sommaire

| Pages | Contenu |
| --- | --- |
| 3–5 | Existant, cas d’utilisation, données et preuves d’accès |
| 6–9 | Collecte, fusion temporelle, prévision et validation |
| 10–12 | Architecture, modèle de données, contrats API |
| 13–14 | Interfaces et exigences fonctionnelles |
| 15–16 | Chronologie, recette et tests |
| 17–18 | Déploiement, budget, sécurité, livrables et impact |
| 19–20 + annexes | LinkedIn, références, qualification, DL, agent et kit de démarrage (annexe E) |

**SECTION 02  /  FLUXIVANCE**

## Existant et différenciation

Ce que les outils existants démontrent et ce que le projet doit réellement apporter.

| Existant vérifié | Ce qui existe | Décision Fluxivance |
| --- | --- | --- |
| Québec.ca [R1] | Situation officielle, indicateurs et estimations. | Réutiliser définitions et provenance ; ne pas reproduire un palmarès. |
| Temps aux Urgences [R2] | API JSON publique, relevé courant, localisation, historique sur les pages. | Consommer l’API ; ne pas dupliquer le service de conseil de destination. |
| Urgences Québec [R3] | Historique et profils horaires régionaux ; tendance et comparaison. | Ne pas présenter le suivi historique comme une nouveauté ; archive exportable non confirmée. |
| ForecastED [R10] | Prévisions et évaluation prospective sur trois mois. | Registre et comparaison en continu ; pas de simulation de flux sans données. |
| Étude UC San Diego [R11] | Comparaison économétrie, ML, modèles de fondation ; données internes. | Comparer baselines, ML et modèles de fondation sur données ouvertes. |
| Vural et al. [R12] | Cadre IA de prévision de congestion. | Évaluer les modèles sur les cibles et horaires réellement observables. |

### Valeur ajoutée à démontrer

- Fiche de preuve par prévision : horodatage, modèle, entrées disponibles, estimation, incertitude, observation ultérieure et erreur.

- Comparaison locale vs multisite, ablations du calendrier, de la météo et des routes qualifiées ; gains nuls et négatifs publiés.

- Produit transférable par configuration, autonome, reproductible et capable de s’abstenir lorsque les données sont insuffisantes.

> Positionnement honnête  Les prévisions et validations existent déjà. L’innovation proposée est une combinaison locale et vérifiable de ces capacités avec un socle de données ouvertes ; une supériorité ne pourra être affirmée qu’après comparaison mesurée.

**SECTION 03  /  FLUXIVANCE**

## Cas pilote : Saguenay

Trois services d’urgence ; aucune affiliation institutionnelle supposée.

| Établissement | Identifiant API (permis) | Rôle dans le pilote |
| --- | --- | --- |
| Hôpital de Chicoutimi | 51218394 [R4a] | Site A ; série distincte. |
| Hôpital et centre de réadaptation de Jonquière | 51224541 [R4b] | Site B ; série distincte. |
| Hôpital de La Baie | 51221364 [R4c] | Site C ; série distincte. |

Les identifiants sont visibles dans les pages publiques de l’API ; contrôler les trois entrées dans le JSON au premier lancement. Conserver la configuration territory=saguenay, timezone=America/Toronto, identifiant du fournisseur et coordonnées de l’API. Ne pas coder les noms dans le modèle.

### Utilisateurs et usages

| Utilisateur | Question | Sortie |
| --- | --- | --- |
| Analyste | Comment évolue l’occupation ? | Courbes par site, profils horaires, saison, données fraîches. |
| Développeur / analyste ML | Les prévisions sont-elles fiables ? | Comparaison baseline, erreurs, données d’entrée et version. |
| Observateur territorial | Un pic est-il attendu dans les prochaines heures ? | Prévision avec intervalle et statut de qualification, sans avis médical. |

### Indicateurs hospitaliers cibles

Cible principale : patients en attente d’un médecin à +3 h. Cibles : attente, présents et taux d’occupation à +1, +3, +6 h ; +12/+24 h expérimentaux si évaluables. Conserver les civières, séjours prolongés et durées moyennes comme contexte.

Le taux d’occupation = 100 × civières occupées / civières fonctionnelles ; un dépassement de 100 % est possible. Les nombres présents et en attente sont des stocks, pas des flux. Le produit ne prédit ni le nombre de nouvelles admissions ni l’attente individuelle.

**SECTION 04  /  FLUXIVANCE**

## Sources de données retenues

Audit web du 3 décembre 2026. Accès public et gratuit ne signifie pas disponibilité permanente.

| Source / preuve | Données et fréquence | Décision |
| --- | --- | --- |
| MSSS via patient.quebec [R2] | GET JSON sans clé ; ~1 relevé/h. Réponse consultée le 03/12/2026 ; msssUpdatedAt 03:50 UTC. | P0 : ingestion de repli ou principale. Poll 15 min ; attribution MSSS + patient.quebec. |
| Calendrier [R5] | Heure, jour, mois, saison, fériés québécois ; règles locales générées par code. | P0 : aucun appel réseau. Versionner les règles ; vendredi saint et lundi de Pâques séparés. |
| ECCC / GeoMet [R6–R8] | JSON SWOB et climate-hourly consultables ; relevés locaux de Bagotville visibles publiquement. | P1 : test station/horaires ; observations et prévisions datées si qualifiées. |
| Québec.ca / Données Québec [R1, R9] | Publication officielle, métadonnées CC BY 4.0 ; CSV horaires documentés. | P0 : tester les CSV 7 j en S1 ; utiliser si lisibles, sinon miroir JSON. |

### Contrat de disponibilité

Le JSON patient.quebec a répondu à nouveau le 03/12/2026. Les deux CSV MSSS, le CSV Boussole et la requête climate-hourly de test n’ont pas été récupérés lors de la préparation du cahier. Ils doivent être testés dans un environnement réseau autorisé. L’échec ici ne prouve pas leur indisponibilité.

### Sources supplémentaires à qualifier

Boussole Santé annonce un extrait libre (10/08–03/11/2026), GitHub une archive courte. Hydro-Québec, SAAQ et entraves routières sont des candidats, non des dépendances. Ressources sous licence compatible admises ; achat facultatif sur accord préalable, aucune démarche administrative requise.

**SECTION 05  /  FLUXIVANCE**

## Collecter et fusionner

Le premier livrable opérationnel est l’archive, à démarrer dès le jour 1.

### Pipeline hospitalier

- Appeler GET https://patient.quebec/api/public/v1/urgences toutes les 15 minutes (96 appels/jour), timeout 15 s, retry borné et cache ; respecter la limite recommandée de 5 min.

- Archiver le JSON brut compressé, SHA-256, fetched_at, code HTTP et schéma. Filtrer les trois permis pour le produit ; conserver les autres sites autorisés dans le corpus d’apprentissage facultatif.

- Vérifier que msssUpdatedAt correspond bien au relevé utilisé pour chaque site ; conserver observed_at, ingested_at et known_at (première disponibilité constatée). generatedAt ne représente pas l’heure de mesure. Marquer stale=true ou ancienneté > 120 min (seuil proposé).

- Dédupliquer sur source, site, horodatage et empreinte. Une correction crée une nouvelle révision ; une valeur manquante reste null, jamais zéro. En cas d’arrêt : afficher dernière valeur datée et suspendre les nouvelles prévisions.

### Test de démarrage — sans clé ni compte

```text
curl --fail --max-time 15 https://patient.quebec/api/public/v1/urgences -o snapshot.json
```

Vérifier schemaVersion, msssUpdatedAt, stale et hospitals ; confirmer les trois permis, les champs numériques, les valeurs nulles et la concordance avec les fiches publiques. Enregistrer le résultat, le fichier et son empreinte.

### Mapping réel du JSON [R2]

| Champ du fournisseur | Champ canonique |
| --- | --- |
| id, name, lat, lng, city, region | site_id, name, coordinates, territory |
| emergency.patientsTotal / patientsWaitingForPhysician | patients_present / patients_waiting |
| emergency.functionalStretchers / occupiedStretchers / occupancyPct | stretchers_functional / occupied / occupancy_pct |
| emergency.patientsOver24h / patientsOver48h | over24h / over48h |
| emergency.avgStayStretcherHours / avgStayAmbulatoryHours | stay_stretcher_h / stay_ambulatory_h |
| msssUpdatedAt, dataUpdatedAt, stale | observed_at, provider_fetched_at, stale |

Le miroir décrit un relevé courant. Importer les CSV MSSS et archives tierces seulement après contrôles de licence, schéma, couverture et dates. Dédupliquer les chevauchements ; conserver les trous. Démarrer la collecte dès J1.

**SECTION 06  /  FLUXIVANCE**

## Contexte et préparation des données

Jointure temporelle as-of ; éviter les fuites et les associations artificielles.

### Météo publique : procédure de qualification

Source : https://api.weather.gc.ca/collections/swob-realtime/items?f=json [R6]. Le catalogue GeoMet est public ; les données régionales n’ont pas été récupérées ici. Identifier la station de Bagotville via le catalogue officiel, vérifier station, coordonnées, unités, horodatage et au moins 24 h d’observations. Tester le connecteur pendant 7 jours ; sinon le laisser désactivé.

Archive météo : climate-hourly [R7] et Hydro-Québec [R18] (valeurs parfois reconstruites). Joindre les observations disponibles au cutoff ; prévisions météo uniquement si émission, disponibilité et validité horodatées. Ne jamais utiliser météo future réalisée.

| Bloc | Variables effectivement calculables |
| --- | --- |
| Hôpital | Valeurs à t, retards 1/3/6/24/168 h si disponibles, moyennes 3/6/24 h, variations, masque manquant ; autres sites au même cutoff. |
| Calendrier | Heure locale, jour de semaine, week-end, mois, saison météo (déc–fév, mars–mai, juin–août, sept–nov), jours fériés CNESST ; sin/cos heure et jour. |
| Contexte qualifié | Météo, retards, qualité ; entraves actives connues au cutoff et profils SAAQ historiques si utilisables. Aucune assimilation à des admissions. |

### Règles de fusion

UTC en base, heure locale pour calendrier ; gérer les jours 23/25 h. Station et aire géographique versionnées. Jointure known_at ≤ cutoff_at ; aucun forward-fill de cible. Météo antérieure ≤ 2 h ou null ; calendrier futur déterministe. Les accidents anciens ne sont que des profils de contexte.

**SECTION 07  /  FLUXIVANCE**

## Moteur de prévision

Deep Learning obligatoire à expérimenter ; modèle servi choisi par évaluation. Voir annexe B.

| Étape | Modèle et condition |
| --- | --- |
| Dès les premiers relevés | Persistance : dernière valeur connue. Mode expérimental, uniquement si source fraîche. |
| Après 7 jours valides | Naïfs quotidien et hebdomadaire ; historique exact disponible, sinon abstention ou persistance. |
| Dès corpus exploitable | ETS, LightGBM/XGBoost ; Chronos-2 zero-shot et TimesFM 2.5 en challengers. Comparaison à données identiques. |
| Après historique suffisant | Chronos-2 LoRA, GRU/TFT compact si utile ; champion par site/cible/horizon. Calibration sur validation séparée. |

### Entraînement et sorties

Prévoir 1/3/6 h, puis 12/24 h si qualifiées, depuis le dernier relevé MSSS ; conserver generated_at et lead_min. Ne jamais émettre une cible passée. Comptes non négatifs, taux non plafonné ; quantiles q10/q50/q90, intervalles et risque calibrés si effectif suffisant.

Seuils initiaux : zero-shot dès contexte suffisant ; fine-tuning après audit, cible ≥ 60 jours et ≥ 80 % couverture par série retenue. Séparer train, sélection, calibration et test. Ces seuils sont des conditions minimales d’expérimentation, non une garantie de qualité. Quatre saisons : couverture réelle, idéalement ≥ 12 mois.

### Évaluation rétrospective et ablations

Rolling-origin, test final verrouillé ; M0 naïfs, M1 hôpital, M2 calendrier, M3 multisite, M4 météo, M5 routes qualifiées. Retirer un bloc à la fois. Comparer baselines, ML, zero-shot et fine-tuning aux mêmes origines ; aucune causalité ni transfert patient déduit.

**SECTION 08  /  FLUXIVANCE**

## Validation prospective

Le cœur du produit : prouver ce que l’on a prédit avant que l’événement se produise.

| Étape | Règle de preuve |
| --- | --- |
| 01 — Émission | Créer forecast_id, origin_at, generated_at, target_at, modèle, snapshot de features, baseline et empreinte ; transaction append-only. |
| 02 — Attente | Aucun changement des prévisions ; une nouvelle version est une nouvelle émission. Cible future uniquement. |
| 03 — Observation | À réception du relevé MSSS via l’API, rechercher la cible du même site et métrique. Ancrage horaire conservant minutes source ; tolérance ≤ 10 min, écart tracé. Jamais de réutilisation d’une observation pour deux heures cibles différentes. |
| 04 — Rapprochement | pending → verified ; missing/invalid/conflict après 24 h de grâce ; conserver les révisions tardives comme nouvelles évaluations, sans écrasement. |
| 05 — Évaluation | Calculer erreur signée, absolue, carrée, couverture intervalle et risque ; comparer sur mêmes cibles que baseline ; publier effectif et couverture. |
| 06 — Amélioration | Versionner modèle candidat ; promotion contrôlée par tests et rapport, rollback possible. |

### Indicateurs de recette et de fiabilité

MAE (patients ou points de pourcentage), RMSE, biais moyen, couverture/largeur intervalle ; risque de dépassement de 100 % uniquement si probabilités calibrées et classes observées (Brier, PR-AUC, faux positifs). Taux de prévisions rapprochées = vérifiées / éligibles arrivées à échéance. Publier aussi abstentions, données périmées et manquantes.

Objectifs internes : ≥ 95 % des prévisions éligibles rapprochées sur 30 jours et gain MAE cible de 10 % contre la meilleure baseline sur attente +3 h ; comparer les sites séparément, signaler incertitude (bootstrap par blocs si suffisant) ; pas de promotion si gain non démontré. Calibration 80 % : tolérance proposée 70–90 % avec effectif et largeur raisonnables, à verrouiller avant le test.

> Validation terrain accessible  La vérité de référence est le relevé agrégé MSSS publié ultérieurement, via le même miroir ; ce n’est pas une mesure indépendante au chevet. Aucun contact avec les hôpitaux requis. Après 90 jours : 58 320 valeurs théoriques pour 3 sites × 3 cibles × 3 horizons × 24 × 90 ; non indépendantes et non garanties.

**SECTION 09  /  FLUXIVANCE**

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

**SECTION 10  /  FLUXIVANCE**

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

**SECTION 11  /  FLUXIVANCE**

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

**SECTION 12  /  FLUXIVANCE**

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

**SECTION 13  /  FLUXIVANCE**

## Exigences fonctionnelles

P0 = socle ; P1 = réalisation produit, qualification des données conditionnelle. DL et agent obligatoires à intégrer ; promotion seulement après évaluation.

| ID/P | Exigence | Critère de recette |
| --- | --- | --- |
| F01 P0 | Configurer territoire, fuseau et sites. | Ajouter un site de test sans modifier le code. |
| F02 P0 | Collecter JSON hospitalier toutes les 15 min. | 3 permis contrôlés, 7 jours de logs. |
| F03 P0 | Archiver et dédupliquer le brut. | Relance identique sans doublon métier. |
| F04 P0 | Normaliser et contrôler les champs. | Null, taux >100 %, révision préservés. |
| F05 P0 | Afficher état, fraîcheur et source. | Panne simulée → statut périmé. |
| F06 P0 | Historique et export CSV. | Dates, unités, filtres exacts. |
| F07 P0 | Calendrier et saisons générés. | Tests fériés et changement d’heure. |
| F08 P1 | Qualifier sources contextuelles. | Licences, accès, échantillon, qualité, 7 j ou désactivation motivée. |
| F09 P0 | Features as-of et provenance. | Rejet d’une entrée future. |
| F10 P0 | Persistance + naïfs disponibles. | Prévision future avec baseline versionnée. |
| F11 P0 | Registre immuable. | UPDATE/DELETE non autorisés. |
| F12 P0 | Rapprocher avec observations futures. | États, révisions et écart temporel vérifiés. |
| F13 P0 | Calculer MAE/RMSE/biais et couverture. | Résultats exacts sur fixture. |
| F14 P0 | Écran preuve par prévision. | Reconstitution complète d’un cas. |
| F15 P0 | Abstention et couverture. | Aucune prévision périmée publiée. |
| F16 P1 | Intégrer et comparer ML + DL. | Chronos-2 et baseline testés ; LoRA si corpus suffisant. |
| F17 P1 | Intervalles calibrés. | Quantiles ordonnés, couverture documentée. |
| F18 P1 | Ablations contexte/multisite. | Mêmes origines, gain négatif inclus. |
| F19 P1 | Rapports 30/60/90 jours. | Indicateurs par site/horizon et effectif. |
| F20 P1 | Agent IA local à outils. | Appels réels, SSE, preuves, tests de fidélité et repli. |
| F21 P1 | Alerte expérimentale de dépassement. | Brier et faux positifs ; désactivée si non qualifiée. |
| F22 P0 | Administration et audit. | État jobs, versions, erreurs accessibles. |
| F23 P0 | Export reproductible / replay. | Snapshots et versions identifiables. |
| F24 P0 | Déploiement autonome et sauvegardes. | Restauration testée, documentation complète. |

**SECTION 14  /  FLUXIVANCE**

## Chronologie de développement

Estimation de charge pour une personne expérimentée ; collecte et validation en parallèle.

| Sprint | Travaux à exécuter dans l’ordre | Livrable / dépendance |
| --- | --- | --- |
| S1 • J1–7 | Lire CONTRIBUTING.md ; repo, Docker, DB ; audit des sources, licences et archives ; lancer collecte J1 après contrôle du JSON. | G1 : 7 jours de couverture ; si API indisponible, corriger avant toute prévision. |
| S2 • J8–14 | Normalisation, calendrier, interface, météo/routes si qualifiées ; import historique contrôlé. | G2 : trois sites et historique ; météo activée seulement si recette. |
| S3 • J15–21 | Features, persistance/naïfs ; forecast append-only, job de validation, états et fixtures. | G3 : début du registre prospectif. |
| S4 • J22–35 | Dashboard validation, preuve, exports, tests UTC, relecture, sauvegarde et reprise. | G4 : MVP fonctionnel expérimental. |
| S5 • J36–49 | Agent Qwen, outils, LangGraph, SSE ; sécurité, monitoring et rapports. | G5 : démonstration ; bilan G3+30 si échéance atteinte. |
| S6 • J50–70 | Chronos-2 zero-shot, TimesFM, ML ; corpus, splits, calibration ; LoRA si éligible. | G6 : rapport DL/ML vs baseline ; champion ou repli. |
| S7 • J71–112 | LoRA/TFT si éligibles, ablations, recette agent, robustesse, déploiement et documentation. | G7 : livraison technique 16 semaines ; qualification séparée. |
| G3 + 30/60/90 j | Bilans prospectifs distincts ; comparer baseline et challenger à partir de son émission. | Qualification par site/cible/horizon ; poursuivre archive. |
| Après ~12 mois | Analyser quatre saisons réellement couvertes, si effectifs suffisants. | Bilan annuel ; aucune promesse de gain saisonnier préalable. |

Charge estimée : 320–480 h (20–30 h/semaine sur 16 semaines), hors attente de données. DL et agent intégrés et testés ; seule la promotion du modèle dépend des résultats. Collecte et validation prospectives en continu.

**SECTION 15  /  FLUXIVANCE**

## Tests et critères de recette

La réussite technique et la qualification prédictive sont deux décisions différentes.

| Test | Scénario et résultat attendu |
| --- | --- |
| T01 — source | Timeout, HTTP 429/500, changement de schéma, permis absent → retry borné, alerte, aucune valeur inventée. |
| T02 — ingestion | Même relevé répété puis corrigé → une observation initiale + révision ; brut vérifiable. |
| T03 — temps | Changement d’heure, source tardive, cible passée → UTC correct, pas de fuite ni prévision rétroactive. |
| T04 — qualité | Zéro, null, taux >100 %, dénominateur nul → distinctions et flags ; aucun plafonnement. |
| T05 — météo | Station incohérente, données absentes, unités non reconnues → rejet ; modèle sans météo fonctionne. |
| T06 — immutabilité | Tentative UPDATE, double job, changement de modèle → rejet, idempotence, versions conservées. |
| T07 — rapprochement | Retard, correction, écart >10 min, manquant → statut et révision justes, pas d’imputation. |
| T08 — scores | Fixtures 32/35, 18/16, 9/10 → MAE 2 ; RMSE √(14/3) ; couverture et effectifs exacts. |
| T09 — ML/DL | Split temporel, quantiles, comparaison zero-shot/LoRA/ML, ablation, données faibles → pas de leakage ; baseline maintenue si nécessaire. |
| T10 — API/UX | OpenAPI, pagination, mobile, clavier ; 50 lecteurs simultanés, p95 lecture <1 s sur serveur cible, à mesurer. |
| T11 — sécurité | Agent : injection, outils non autorisés, chiffre sans preuve, triage → refus, repli et journaux sans secret. |
| T12 — reprise | Coupure, redémarrage, backup/restauration → RPO ≤24 h, RTO ≤4 h (objectifs internes). |

### Décision de recette

MVP : socle P0 et tests correspondants. Produit final : DL et agent intégrés avec tests annexes B–C ; sources optionnelles qualifiées ou écartées par rapport. Kit de démarrage et gates en annexe E. Qualification prédictive distincte ; aucun usage clinique validé.

**SECTION 16  /  FLUXIVANCE**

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

**SECTION 17  /  FLUXIVANCE**

## Livrables, résultats et impact

Résultats attendus : vérifiables, pas des performances déjà obtenues.

| Livrable | Critère observable |
| --- | --- |
| Code et documentation | README exécutable, .env.example, compose, migrations, tests CI, licences et registre de sources. |
| Archive et data dictionary | Export par site, date, source et révision ; couverture et qualité mesurées. |
| Observatoire web | Trois sites, histoire, comparaison, prévisions, validation et exports fonctionnels. |
| Moteur prédictif | Baselines et Chronos-2 testés ; comparatif ML/DL, LoRA si corpus suffisant ; champion reproductible. |
| Validation Engine | Prévisions figées, rapprochement automatique, preuves et scores ; rapports 30/60/90 jours. |
| Rapport technique | Résultats par site/horizon, limites, ablations, erreurs et abstentions ; mode expérimental si nécessaire. |
| Démonstration | Un épisode réellement archivé et une prévision échue ; aucun chiffre de simulation présenté comme réel. |

### Mesurer l’impact produit

Indicateurs : couverture horaire par site, fraîcheur médiane/p95, disponibilité de l’application, taux de rapprochement, MAE relative à baseline, calibration, taux d’abstention et temps d’accès à une preuve. L’impact visé est la compréhension des variations et la transparence des modèles ; pas de réduction de temps d’attente, de mortalité ou de coûts hospitaliers revendiquée.

### Risques et décisions de repli

Source interrompue : suspendre les nouvelles prévisions ; afficher dernière mesure. Historique court : zero-shot expérimental ou baseline. Contexte absent : hôpital + calendrier. DL moins performant : baseline/ML. Agent indisponible : réponses déterministes. Changement de schéma : rollback. Ajouter un territoire après qualification.

> Critère de finalité  Un utilisateur doit pouvoir ouvrir une prévision, vérifier qu’elle a été produite avant l’événement, comprendre ses entrées, voir la valeur publiée ensuite et reproduire le calcul de son erreur.

**SECTION 18  /  FLUXIVANCE**

## Publication LinkedIn

Brouillon à publier uniquement après réalisation ; remplacer tous les champs entre crochets.

Et si les données ouvertes permettaient de mieux anticiper l’évolution de l’achalandage des urgences, tout en vérifiant systématiquement la fiabilité de chaque prédiction ?

C’est autour de cette question que j’ai développé Fluxivance — Predictive Healthcare Intelligence. Sa devise : Observer, Comprendre, Anticiper, Vérifier. Pour son premier cas d’application, j’ai choisi les trois services d’urgence de Saguenay : Chicoutimi, Jonquière et La Baie.

L’objectif : associer collecte automatisée, Deep Learning de séries temporelles, agent IA à outils et validation prospective. Chaque prévision est figée avant son échéance, puis comparée au relevé publié ultérieurement.

Voici ce que le projet a permis de démontrer sur la période [DATES RÉELLES] :

- [N] relevés collectés et [N] prévisions rapprochées sur [N] éligibles, soit [X %].

- [MODÈLE RETENU] : MAE [VALEUR + UNITÉ] contre [BASELINE + VALEUR], pour [SITE, CIBLE, HORIZON].

- [RÉSULTAT RÉEL] des ablations multisites, calendrier, météo/routes et de l’agent IA : fidélité des chiffres et latence.

- [RÉSULTAT RÉEL] sur la calibration, les erreurs et les limites rencontrées.

Ce projet indépendant montre comment l’ingénierie des données et l’intelligence artificielle peuvent contribuer à une observation territoriale plus transparente et reproductible. Il n’est ni un outil de triage ni un service médical.

Technologies : [STACK EFFECTIVEMENT UTILISÉE]. Démo : [LIEN]. Code : [LIEN]. Rapport : [LIEN].

#Fluxivance #OpenData #DataEngineering #DeepLearning #AgenticAI #HealthTech #SmartCity

### À joindre

Capture de l’observatoire, graphique réel prévisions/observations, tableau de comparaison baseline/ML et lien vers le rapport. Ne pas inventer de partenaire, de gain ou de source. Si aucun gain ML n’est démontré, publier le résultat négatif et l’intérêt du moteur de validation.

**SECTION 19  /  FLUXIVANCE**

## Références et preuve d’accès

Consultées le 3 décembre 2026. Références primaires et comparaisons ciblées ; pas une revue exhaustive.

[R1] Québec.ca — Situation dans les urgences au Québec.

https://www.quebec.ca/sante/systeme-et-services-de-sante/organisation-des-services/donnees-systeme-sante-quebecois-services/situation-urgences

[R2] Temps aux Urgences — documentation et réponse JSON publique (source principale).

https://patient.quebec/donnees  |  https://patient.quebec/api/public/v1/urgences

[R3] Urgences Québec — méthodologie et historique régional.

https://urgencesquebec.ca/fr/a-propos  |  https://urgencesquebec.ca/fr/region/saguenay-lac-saint-jean

[R4a] Identifiant Chicoutimi.

https://patient.quebec/en/hospitals/51218394-hopital-de-chicoutimi

[R4b] Identifiant Jonquière.

https://patient.quebec/hopitaux/51224541-hopital-et-centre-de-readaptation-de-jonquiere

[R4c] Identifiant La Baie.

https://patient.quebec/hopitaux/51221364-hopital-de-la-baie

[R5] CNESST — Liste des jours fériés au Québec.

https://www.cnesst.gouv.qc.ca/fr/conditions-travail/conges/jours-feries/liste-jours-feries

[R6] ECCC — GeoMet SWOB, données JSON et schéma.

https://api.weather.gc.ca/collections/swob-realtime/items?f=json  |  https://api.weather.gc.ca/collections/swob-realtime/schema?f=html

[R7] ECCC — climat horaire et observations de Bagotville.

https://api.weather.gc.ca/collections/climate-hourly/items?f=json  |  https://weather.gc.ca/past_conditions/index_e.html?station=MBE

[R8] ECCC — Licence du Datamart du SMC.

https://eccc-msc.github.io/open-data/licence/readme_fr/

[R9] Données Québec — Fichier horaire MSSS, CC BY 4.0 (CSV non récupéré).

https://www.donneesquebec.ca/recherche/dataset/fichier-horaire-des-donnees-de-la-situation-a-l-urgence

[R10] ForecastED — A Prospective, Real-time Evaluation (2009).

https://pmc.ncbi.nlm.nih.gov/articles/PMC2732235/

[R11] UC San Diego — comparaison prospective des modèles, npj Health Systems (2025).

https://www.nature.com/articles/s44401-025-00054-z

[R12] Vural et al. — An AI-Based Framework for Predicting ED Overcrowding (2025).

https://medinform.jmir.org/2025/1/e73960/

[R13] Hyndman & Athanasopoulos — Forecasting: Principles and Practice, 3e éd.

https://otexts.com/fpp3/

[R14] SAAQ — rapports d’accident (candidat historique, non temps réel).

https://www.donneesquebec.ca/recherche/dataset/rapports-d-accident

[R15] MTMD et Ville de Saguenay — jeux routiers (qualification préalable).

https://www.donneesquebec.ca/recherche/dataset/travaux-routiers  |  https://www.donneesquebec.ca/recherche/dataset/sag_entrave_a_la_circulation

**ANNEXE A1  /  FLUXIVANCE**

## Qualification des sources

Inventaire vérifié sur le Web le 3 décembre 2026 ; téléchargement complet non assimilé à la documentation.

| Source / accès | État, licence et décision |
| --- | --- |
| MSSS CSV [R9] | Deux CSV 7 jours, CC BY 4.0. Catalogues vérifiés ; téléchargements non obtenus ici. À faire : test HTTP, encodage, colonnes et rapprochement miroir. |
| patient.quebec [R2] | JSON réel consulté ; attribution MSSS + patient.quebec. Collecte P0 immédiate, sans clé. Pas d’historique complet garanti. |
| Boussole Santé [R16] | Extrait libre annoncé : 243 806 lignes du 10 août au 3 novembre 2026, 120 urgences ; CC BY 4.0 source MSSS. Téléchargement non confirmé. Offre payante annoncée mais page indique non construite : exclue du budget. |
| GitHub [R17] | Archive documentée : 30 115 lignes, 2–12 septembre 2026 ; CC BY 4.0 données, MIT code. Même origine que Boussole ; dédupliquer, ne pas la traiter comme indépendante. Fichier brut non récupéré ici. |
| ECCC [R6–R8] | GeoMet et climat ouverts, accès anonyme ; licence SMC avec attribution. Tester station Bagotville et paramètres, observations et prévisions émises. |
| Hydro-Québec [R18] | Historique météo 59 stations ; Bagotville et Jonquière. Catalogue annonce 1995–veille, 7 variables, valeurs parfois interpolées/reconstruites. Vérifier licence exacte et dates réellement reçues avant import. |
| SAAQ [R14] / routes [R15] | CC BY 4.0 : accidents historiques, travaux/entraves actuels. GeoJSON annoncé ; téléchargement local à tester. Pas de temps réel accidentologique garanti. |
| Calendrier [R5] | Calcul local, aucune dépendance réseau. Saisons, heure, jour, fériés versionnés. |

Règle : P0 démarre sans archive externe. P1 ne signifie pas donnée déjà acquise. Un jeu public sous licence peut être utilisé si l’usage (entraînement, déploiement, éventuelle redistribution) est permis. Toute dépense facultative est soumise à accord préalable.

**ANNEXE A2  /  FLUXIVANCE**

## Audit et fusion

Livrable S1 : rapport reproductible de qualification, avant tout entraînement réel.

### A. Exécuter l’audit réseau

Utiliser config/sources.yaml et scripts/audit_sources.py du kit (amorce à compléter). Python/httpx, réseau autorisé, délais bornés, limites respectées. Pour chaque URL : HTTP, URL finale, type, taille, date, SHA-256, encodage, licence, attribution, échantillon et parseur. Un HTTP 200 HTML ne valide pas un CSV.

MSSS : télécharger Releve_horaire_urgences_7jours.csv et Releve_horaire_urgences_7jours_nbpers.csv depuis le catalogue [R9]. Boussole : archive-120-urgences-horaire.csv et facilities-120-urgences.csv [R16]. GitHub : cloner [R17], enregistrer commit et dates. Hydro-Québec : API Explore 2.1 [R18], filtrer station après inspection du schéma ; ECCC : sélectionner station et unités. MTMD/municipalité : télécharger GeoJSON ; SAAQ : télécharger fichiers annuels effectivement proposés.

### B. Vérifier l’éligibilité

Pour chaque site et variable : plage min/max, nombre d’heures, doublons, nulls, conflits, fréquence, fuseau, disponibilité historique, couverture par saison. Convertir dates UTC ; préserver minutes source et provenance. Pour archives historiques sans known_at vérifiable, marquer disponibilité reconstruite et séparer le backtest de la vraie validation prospective. Rapport JSON/CSV + résumé Markdown ; aucun chiffre inventé.

### C. Activer uniquement les sources conformes

Statuts : documented → fetched → parsed → rights_verified → qualified ; sinon rejected/pending avec motif. Le script ne délivre jamais seul le statut qualified. Activer après revue droits, qualité, couverture et test du connecteur. Réconcilier archives en staging ; pas d’écrasement. Interface et évaluation centrées sur les trois sites.

### D. Données contextuelles et anti-fuite

weather_forecast : station, issued_at, valid_at, known_at, variable, valeur, version ; seulement issued_at/known_at ≤ cutoff. road_event : identifiant, géométrie, type, valid_from/to, known_at, statut, source ; agrégation par zone/rayon documenté. SAAQ : profils historiques par secteur, mois, heure et gravité si localisation/horaires suffisants ; pas de signal futur inventé. Prévisions météo collectées dès activation, pas météo réalisée à la place. Masque manquant et ablations pour chaque bloc.

**ANNEXE B1  /  FLUXIVANCE**

## Deep Learning : modèles retenus

Les modèles de fondation sont des réseaux neuronaux préentraînés ; aucun n’est déjà spécialisé sur nos urgences.

| Modèle | Rôle et justification |
| --- | --- |
| Chronos-2 (120 M) [R19] | Candidat principal, Apache 2.0 : Transformer séries temporelles, univarié/multivarié, covariables historiques et futures connues, quantiles. Zero-shot puis adaptation LoRA via Chronos2Pipeline.fit(). |
| TimesFM 2.5 (200 M) [R20] | Challenger Apache 2.0 ; prévision de séries et covariables via XReg. Comparer sur mêmes origines. Ne pas supposer supériorité. |
| GRU / TFT [R21] | Réseau compact PyTorch ; TFT multi-horizon interprétable, si corpus suffisant. Challenger local ou multisite. Complexité justifiée par résultats. |
| Moirai 2.0 [R22] | Licence CC BY-NC 4.0 : usage non commercial. Non retenu dans le socle réutilisable ; pas de dépendance. |
| Naïfs, ETS, LightGBM/XGBoost | Références indispensables : l’étude UC San Diego [R11] illustre l’intérêt de comparer familles statistiques, ML et fondation. |

### Pipeline d’apprentissage

1. Construire séries régulières UTC par site/cible, masquer les trous ; contexte 168 h initial si disponible, tester 24/72/168 h. 2. Zero-shot sur 1/3/6 h, 12/24 h expérimentaux. 3. Entraîner ML et DL sur mêmes fenêtres ; modèles globaux facultatifs avec identifiants/capacité et covariables qualifiées. 4. Fine-tuner Chronos-2 en LoRA (petit batch, early stopping, graines, checkpoint) uniquement sur train ; mesurer mémoire et durée. 5. Calibrer quantiles sur validation dédiée. 6. Tester sur périodes futures verrouillées et sur trois hôpitaux ; publier métriques et limites.

Les archives historiques peuvent accélérer l’expérimentation, mais ne valident pas quatre saisons. Le GPU local est un moyen de développement, pas une exigence de production ; inférence CPU ou GPU selon benchmark. Aucun fine-tuning lourd ni performance garantie.

**ANNEXE B2  /  FLUXIVANCE**

## Sorties et qualification des modèles

Le réseau neuronal prédit ; le moteur de validation choisit le champion, même si c’est un modèle classique.

### Sortie canonique par site et horizon

Quantiles q10, q50, q90, estimateur point=q50, risque calibré de dépassement de 100 % si disponible, âge de données, source_revision_ids, modèle et revision du checkpoint, feature_snapshot, horizon nominal et lead réel, statut experimental/qualified/abstained. Les valeurs négatives de comptes sont corrigées selon une règle documentée avant évaluation ; taux non plafonné. Ne pas transformer automatiquement des quantiles clairsemés en probabilité précise.

### Évaluation et critères

Comparaison naïf persistance, saisonnier, ML, Chronos-2 zero-shot, TimesFM, Chronos-2 LoRA, GRU/TFT si éligible. MAE, RMSE, biais, MASE si dénominateur valide, pinball, couverture/largeur, Brier/PR-AUC pour événements si effectif suffisant. Rapport par site, cible, horizon et saison ; intervalles bootstrap par blocs si possible. Le critère cible de gain 10 % MAE sur attente +3 h est un objectif, pas une promesse. Le champion doit dépasser la meilleure baseline sur test temporel et confirmer en prospective ; sinon conserver baseline et DL en shadow.

### Tests et exploitation

T13 : téléchargement checkpoint, empreinte, licence, inférence reproductible sur fixture ; shapes/quantiles/non-négativité vérifiés. T14 : fine-tuning sans fuite, poids sauvegardés, réexécution, temps et VRAM mesurés. T15 : simulateur de panne worker, budget mémoire, repli modèle champion et registre préservé. T16 : comparaison zero-shot vs LoRA avec mêmes origines ; test verrouillé et rapport des résultats négatifs.

MLOps : enregistrer revision HF, hash des poids et données, Git commit, version dépendances, hyperparamètres et calibrateur dans MLflow ; promotion manuelle contrôlée, rollback. Recalculer les scores après révisions officielles sans modifier les prévisions. Surveiller dérive et fraîcheur ; réentraînement candidat seulement après données suffisantes.

**ANNEXE C  /  FLUXIVANCE**

## Agent IA réactif et vérifiable

Un LLM outillé, distinct du modèle de séries temporelles. Pas de chatbot qui devine les chiffres.

### Architecture retenue

Qwen/Qwen3-4B-Instruct-2507 [R23], Apache 2.0, tool calling ; quantification 4 bits candidate via llama.cpp ou Ollama après validation du modèle et du template. LangGraph orchestre : intention → choix d’outils autorisés → résultats structurés → contrôle de provenance → réponse française. FastAPI SSE diffuse état et texte ; timeouts, annulation et cache. Pas de requête SQL libre, pas d’accès en écriture, pas de navigation web arbitraire.

| Outil | Retour attendu |
| --- | --- |
| get_latest / get_history | Site, série, date, unité, qualité, provenance. |
| get_forecasts / get_proof | Prévision enregistrée, incertitude, observation, erreur, version. |
| compare_sites / get_metrics | Comparaisons et scores calculés par Python/SQL. |
| get_context / get_source_status | Variables qualifiées et disponibilité ; explications sans causalité. |
| get_model_comparison | Baselines, DL, métriques et résultats d’ablation déjà calculés. |

### Contrats, qualité et latence

POST /api/v1/assistant/query : question, territory_id, site_ids, période ; réponse answer, evidence_ids, tool_calls, limitations, generated_at, status. SSE : progress, evidence, token, done/error. Max 6 appels par requête, délai global 30 s proposé, progression en <2 s visée, mesurer p50/p95 sur matériel cible. Si LLM indisponible ou preuve invalide, gabarit déterministe avec mêmes données. Aucune affirmation numérique non vérifiable ; refus des questions médicales/triage.

T17 : au moins 50 questions de référence (français, dates, comparaisons, données manquantes, injections, triage) ; ≥ 95 % fidélité factuelle et 100 % refus des écritures/triage sur ce jeu, seuils de recette proposés. T18 : 10 requêtes simultanées, mesurer premier événement et réponse finale ; limiter concurrence si VRAM insuffisante. Fine-tuning LLM non requis : privilégier outils et exemples synthétiques vérifiés ; LoRA/QLoRA seulement si défaut mesuré, avec jeu de test distinct. RAG sur documentation locale versionnée si utile.

**ANNEXE D  /  FLUXIVANCE**

## Références complémentaires

Sources consultées le 3 décembre 2026. Les liens de téléchargement non aboutis sont des cibles de test, pas des données acquises.

[R16] Boussole Santé — documentation des extraits libres ; offre organisation distincte.

https://sante.handled.tools/donnees | https://sante.handled.tools/archive

[R17] Arephan/quebec-er-wait-times — archive courte et licences.

https://github.com/Arephan/quebec-er-wait-times

[R18] Hydro-Québec — historique météo et console API.

https://donnees.hydroquebec.com/explore/dataset/historique-donnees-meteo/api/

[R19] Amazon — Chronos-2, licence et API de fine-tuning.

https://huggingface.co/amazon/chronos-2 | https://github.com/amazon-science/chronos-forecasting

[R20] Google Research — TimesFM 2.5, Apache 2.0.

https://huggingface.co/google/timesfm-2.5-200m-pytorch

[R21] Lim et al. — Temporal Fusion Transformers.

https://arxiv.org/abs/1912.09363

[R22] Salesforce — Moirai 2.0, CC BY-NC 4.0.

https://huggingface.co/Salesforce/moirai-2.0-R-small

[R23] Qwen — Qwen3-4B-Instruct-2507, Apache 2.0.

https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507

[R25] ECCC — accès anonyme et gratuit, conditions d’utilisation.

https://eccc-msc.github.io/open-data/readme_en/ | https://eccc-msc.github.io/open-data/licence/readme_en/

[R26] LangGraph — orchestration et exécution contrôlable.

https://docs.langchain.com/oss/python/langgraph/overview

**ANNEXE E1  /  FLUXIVANCE**

## Identité et kit de développement

Identité retenue ; dépôt de démarrage fourni séparément au format ZIP. Les décisions de recette du cahier des charges font foi.

### Identité du produit

Fluxivance = Flux + Vigilance + Avance. Signature : Predictive Healthcare Intelligence. Promesse : L’intelligence qui anticipe les flux hospitaliers. Devise : Observer · Comprendre · Anticiper · Vérifier.

Palette proposée : bleu nuit #102C3C, turquoise #53DAC0, fond clair #F5F7FA. Typographie sans sérif, graphiques accessibles et sobres ; distinguer observé/prédit par motif et libellé, pas seulement par couleur. Aucun logo institutionnel ni signe d’affiliation. Disponibilité marque/domaine à vérifier avant commercialisation [R28].

### Six modules et un seul produit

Fluxivance Data — collecter et archiver ; Context — synchroniser le contexte ; Neural — prévoir et calibrer ; Verify — confronter aux observations ; Agent — interroger les preuves ; Insight — visualiser et rapporter. Les services techniques restent indépendants du nom du territoire.

### Organisation du dépôt

CONTRIBUTING.md : règles permanentes de travail. README.md : prise en main. docs/ : cahier des charges intégral en Markdown, architecture, sources, roadmap, entraînement, agent, validation, critères de recette et identité. config/sources.yaml : registre initial non activé. scripts/audit_sources.py : diagnostic HTTP/format/empreinte. tests/ : tests locaux du diagnostic.

Les règles de CONTRIBUTING.md ne donnent aucune autorisation réseau automatique. Utiliser des permissions limitées et uniquement les URL documentées. Aucune publication, dépense, authentification ou action externe non autorisée.

### Livrable attendu de chaque phase

Un commit ou diff lisible, les commandes réellement exécutées et leur statut, les tests passés/échoués/non exécutés, les chemins vers les preuves, les limites et la prochaine tâche. Les données volumineuses et secrets restent hors Git. Toute modification du périmètre est documentée dans une décision d’architecture (ADR).

**ANNEXE E2  /  FLUXIVANCE**

## Mission initiale

Exécuter d’abord la qualification réelle des ressources, sans supposer que les téléchargements fonctionnent.

### Ordre de travail obligatoire

1. Inspecter le dépôt et l’environnement : Python, Git, Docker, réseau, espace disque, GPU/CUDA ; ne pas modifier les droits de sécurité. Lire CONTRIBUTING.md et les spécifications. Créer le backlog S1–S7.

2. Exécuter le diagnostic fourni : python scripts/audit_sources.py --config config/sources.yaml --out reports/data_audit. Consigner les erreurs réelles. Consulter les catalogues et télécharger les ressources candidates autorisées ; compléter les URL et parseurs à partir des schémas observés.

3. Produire le rapport de couverture par permis/cible et les preuves de licence ; différencier source indisponible, droits incertains, format invalide et donnée trop courte. Ne pas activer automatiquement une source, même après HTTP 200. Faire approuver tout achat.

4. Si le JSON hospitalier passe la qualification, démarrer le collecteur et son archivage dès J1. Si aucune source hospitalière ne passe, signaler le blocage : avancer sur les fixtures explicitement synthétiques et ne publier aucune prévision réelle.

5. Construire progressivement le socle, Verify, Neural et Agent selon les gates. Les tests sur fixtures prouvent le logiciel uniquement. Le DL reste obligatoire dans le produit ; le fine-tuning, la promotion et les enrichissements dépendent des preuves.

### Consigne de démarrage

« Lire CONTRIBUTING.md et docs/CAHIER_DES_CHARGES.md. Exécuter la phase 0 / S1 du plan, avec les accès autorisés. Vérifier les sources réelles, compléter les preuves et le rapport d’audit, puis proposer les connecteurs qualifiables. N’inventer aucune donnée ni aucun résultat. Ne pas passer au développement prédictif sur données réelles tant que G1 n’est pas satisfait. Rendre les commandes, tests, erreurs, décisions et le prochain backlog. »

### Références complémentaires

[R28] OPIC — Recherche de marques : https://ised-isde.canada.ca/cipo/trademark-search/srch?lang=eng

**ANNEXE E3  /  FLUXIVANCE**

## Contrôle des jalons et livraison

Gates de produit : ne jamais confondre une intégration technique avec une performance validée.

### G1 — Données

Rapport réseau + droits + schéma + couverture, registre d’activation et collecte 7 jours. Un échec de source facultative n’empêche pas le socle ; une absence totale de données hospitalières bloque les prévisions réelles.

### G2–G4 — Socle et Verify

Trois sites, UTC, données datées, baselines, registre append-only, preuve, rapprochement, historique et exports. Tests T01–T08 et T10/T12 applicables. Le MVP reste expérimental.

### G5 — Agent

Outils lecture seule, réponses sourcées, SSE, refus clinique, tests adversariaux, concurrence et repli. Rapport de fidélité et latence sur le matériel cible.

### G6 — Neural

Chronos-2 zero-shot et TimesFM comparés aux baselines/ML. LoRA si corpus admissible ; jeux temporels verrouillés et métriques par site/horizon. Si aucun gain, garder le champion classique et le DL en mode shadow.

### G7 — Livraison technique

Build reproductible, migrations, tests CI, sauvegarde/restauration, sécurité, guide opérateur, démo réelle si données disponibles. Qualification prospective distincte à 30/60/90 jours ; couverture annuelle pour les saisons.

Définition de terminé : un jalon est accepté uniquement avec les artefacts, tests et limites consignés. Indiquer PASS / FAIL / BLOCKED / NON EXÉCUTÉ. Aucun seuil de performance n’est considéré atteint sans résultat mesuré. Le cahier des charges peut évoluer par ADR, sans effacer l’historique.
