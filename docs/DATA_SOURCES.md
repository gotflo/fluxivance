# Guide de mise en œuvre — Fluxivance V6.0

Distinguer catalogue, URL directe et source activée. Lancer le diagnostic, compléter les preuves et produire coverage.csv (source_id, site_id, metric, start_utc, end_utc, expected_hours, valid_hours, coverage, duplicates, missing, known_at_quality).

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
