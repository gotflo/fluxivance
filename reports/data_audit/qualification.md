# Fluxivance : Audit des ressources de Saguenay

**Décision du 3 décembre 2026 à 15 h 33 à Saguenay.** Sept des treize ressources ont un usage qualifié, cinq ont des droits vérifiés assortis de limites opérationnelles et une est écartée. Temps aux Urgences alimente l'archive des trois hôpitaux depuis **03 h 52**. Le fichier officiel des personnes présentes est qualifié comme complément sur les portraits où les permis et les mesures sont présents. Au pointage, 29 réceptions et 27 observations ont été vérifiées. **G1 reste ouvert** pendant l'acquisition des sept jours de journaux et l'examen des interruptions. [Revue et preuves à jour](revue_s1_20261203/revue.md), [Registre des sources](../../config/sources.yaml), [Critères de recette V6.0](../../docs/CAHIER_DES_CHARGES.md#tests-et-critères-de-recette)

## Vérification des trois hôpitaux

Les chiffres ci-dessous proviennent du JSON du premier diagnostic. Le lot porte l'heure du **3 décembre à 04:50 UTC**, soit le 2 décembre à 23 h 50 à Saguenay. Il contient 120 permis distincts. Le premier téléchargement du diagnostic a commencé à 06:03:51 UTC. Sa durée exacte de transfert n'a pas été consignée. Le collecteur en exploitation date la fin de chaque réception.

| Installation | Permis | En attente d'un médecin | Présents | Civières occupées / fonctionnelles | Occupation |
| --- | --- | ---: | ---: | ---: | ---: |
| Chicoutimi | 51218394 | 32 | 71 | 40 / 41 | 98 % |
| Jonquière | 51224541 | 15 | 29 | 14 / 16 | 88 % |
| La Baie | 51221364 | 9 | 19 | 5 / 7 | 71 % |

Le JSON v1.0 compte 71 312 octets. Son SHA-256 est `284ea8d43a51a45b9dd104bfdb2a3424b26cc700e92a55664089c2219cc6bb79`. La fiche publique de Chicoutimi concordait à l'heure affichée. Celles de Jonquière et de La Baie montraient des relevés antérieurs. Le contrôle complémentaire dans Boussole retrouve les neuf valeurs des trois cibles sur l'heure civile correspondante. Ces services diffusent les mêmes données du MSSS. [Diagnostic initial](20261203T060351511184Z/audit.json), [Contrôles par installation](hopitaux/qualification.md)

Le miroir date le lot via `msssUpdatedAt`. Dans les CSV du ministère, l'heure du portrait et l'heure de diffusion ont deux champs distincts. La base garde les minutes déclarées du miroir dans `observed_at`, marque cette convention par `provider_batch_time` et inscrit la réception locale dans `known_at`. Aucune heure minute par minute propre à une installation n'est déduite. Les comptes de présents et d'attente sont des stocks agrégés. [Documentation du fournisseur](https://patient.quebec/donnees), [Dictionnaire et schémas reçus](hopitaux/qualification.md)

## Décisions sur les ressources

| Ressource | Ce qui a été reçu et vérifié | Usage retenu |
| --- | --- | --- |
| patient_quebec | JSON v1.0, trois permis et trois cibles présents. Droits MSSS CC BY 4.0, attribution additionnelle à patient.quebec. | **Qualifiée, active.** Archive interne des lots, disponibilité à la première réception locale. |
| msss_stretchers | Quatre CSV contenant les trois permis aux portraits de 05:00, 07:00, 14:00 et 19:00 UTC. | Qualifiée pour les civières, les séjours prolongés et le taux calculé. Chaque fichier reçu porte un seul portrait. |
| msss_people | Une ligne provinciale sans permis aux deux premiers contrôles. Aux deux suivants, 137 lignes et neuf indicateurs concordants par pilote. | **Qualifiée comme complément sur les lots renseignés**. Contrôler séparément la présence des trois permis, les dates et les mesures. [Rapprochements officiels](revue_s1_20261203/revue.md) |
| boussole_archive | 243 806 lignes CSV, du 10 août au 4 novembre UTC. | Qualifiée pour l'analyse rétrospective, disponibilité historique inconnue. |
| boussole_sites | 120 permis distincts. Identité et région des trois installations concordantes. | Référentiel qualifié, sans période de validité publiée. |
| github_archive | 255 782 lignes CSV, du 2 septembre au 2 décembre UTC, empreinte identique au blob Git épinglé. | Historique qualifié. Dédoublonner le recouvrement avec Boussole avant toute analyse. |
| github_sites | 120 permis distincts et coordonnées concordantes pour les trois pilotes. | Référentiel qualifié à la version Git conservée. |
| eccc_swob_sample | Bagotville Airport, 24/24 relevés horaires et 1 438/1 440 minutes le 2 décembre UTC. | Droits ECCC vérifiés. Suivi de sept jours requis avant activation. |
| eccc_climate_sample | 720 heures de novembre dans chacune des deux stations de Bagotville. Les précipitations sont absentes à YBG. | Droits vérifiés. Historique contextualisé par station et par variable. |
| hydro_meteo | Échantillon de 50 heures par station, fin au 2 juillet 2026. Certaines mesures sont reconstruites. | **Écartée du produit.** Licence CC BY-NC 4.0 incompatible avec le périmètre de réutilisation retenu. |
| saaq | Douze CSV annuels 2011 à 2022 lus en entier. 81 280 rapports en région 02, sur 1 717 407 au Québec. | Droits CC BY 4.0 vérifiés. Agrégats régionaux historiques. Le schéma ne permet pas d'attribution aux hôpitaux ou aux arrondissements. |
| mtmd | GeoJSON de 232 entités au premier contrôle et de 225 à la revue. Deux mentions explicites de Saguenay dans le dernier lot. | Droits vérifiés. Géographie d'agrégation, fuseau et suivi des versions à vérifier. |
| saguenay_road | Le GeoJSON est passé de 13 à 16 entraves. Le second lot comprend 6 mentions de Chicoutimi, 2 de Jonquière et 6 de La Baie. | Droits vérifiés. Usage descriptif. Fuseau des dates, fins ouvertes et retraits à traiter avant activation. |

Les sept ressources hospitalières sont rattachées à l'origine MSSS. La licence MIT du dépôt GitHub concerne son code. Pour chaque source, le registre précise les droits applicables à l'entraînement, au déploiement et à la redistribution, ainsi que les attributions à conserver. La redistribution autonome des enrichissements géographiques du miroir garde une portée incertaine. Aucun brut n'a été publié. [Preuves hospitalières](hopitaux/qualification.md), [Licences et couverture météo](meteo/qualification.md), [Licences et couverture routière](routes/qualification.md)

Les trois catalogues routiers ont été consultés via l'API de lecture CKAN documentée. Les contrôles JavaScript des pages HTML sont restés en place. Le registre contient les URL de données sélectionnées, les douze ressources annuelles SAAQ, le commit GitHub et les preuves par source. Les dix premières lignes d'un fichier, un catalogue et une page de licence ont des portées différentes des fichiers intégralement analysés. Les annexes indiquent les échantillons effectivement téléchargés. [Diagnostic des neuf URL directes et des quatre catalogues](20261203T060351511184Z/audit.json), [Journal des requêtes météo](meteo/requests.jsonl), [Journal des requêtes routières](routes/requests.jsonl)

## Couverture historique et limites temporelles

| Archive | Heures UTC attendues dans le fichier | Chicoutimi | Jonquière | La Baie |
| --- | ---: | ---: | ---: | ---: |
| Boussole | 2 050 | 2 023 | 2 030 | 2 029 |
| GitHub | 2 179 | 2 120 | 2 129 | 2 130 |

Chaque cellule indique le nombre d'heures renseignées pour chacune des trois cibles. Les deux archives partagent 1 490 clés UTC par site. Les paires renseignées concordent aux trois sites. Le 1er novembre, l'heure locale répétée sans décalage UTC a été conservée dans le brut et exclue du rapprochement. Les calculs conservent les zéros, les trous et les occupations au-delà de 100 %. Le tableau consolidé compte **111 séries source, permis et mesure**, dont 48 ministérielles. Le premier diagnostic en comptait 93. Les périodes historiques et l'heure de première réception passée restent insuffisantes pour conclure sur quatre saisons ou sur des prévisions rétrospectives. [Couverture consolidée](coverage.csv), [Couverture du premier diagnostic](hopitaux/coverage.csv), [Qualité et chevauchements](hopitaux/quality_hospital.json), [Couverture des stations météo](meteo/coverage.csv), [Couverture territoriale routière](routes/coverage.csv)

## Collecteur et archive

Le worker séparé utilise Python 3.12, HTTPX, Pydantic, APScheduler, PostgreSQL 16 et Alembic. Un passage admissible effectue un GET HTTPS, vérifie le schéma, l'attribution et les trois permis, puis conserve le JSON original compressé et son SHA-256. La transaction enregistre le brut, les observations modifiées et le résultat du passage. Une réponse identique conserve la trace de réception. Une correction d'un indicateur crée une révision. Les anomalies de schéma sont écartées des observations et le JSON reçu est placé en quarantaine. Un verrou PostgreSQL protège les appels concurrents. Le traitement des erreurs 429 et 5xx respecte `Retry-After` et l'espacement minimal, avec un seul essai de reprise par cycle. [Code du collecteur](../../services/collectors/worker.py), [Contrat et archive gzip](../../services/collectors/hospital.py)

**Pointage du 3 décembre à 15:29 UTC, soit 10 h 29 à Saguenay.** Le vérificateur en lecture seule a relu les **neuf fichiers gzip** et rapproché leur contenu des **douze observations**, soit quatre heures de lot distinctes par hôpital. Les neuf téléchargements enregistrés dans PostgreSQL ont réussi. Le dernier lot, daté de 14:50 UTC, a été reçu à 15:29:18 UTC. Sa fraîcheur et son empreinte ont été vérifiées. Les six premières captures précèdent la migration qui attache le brut à la version du registre de droits. Leur JSON contient toujours les attributions et leur SHA-256 est vérifiable. Les trois captures suivantes ont aussi passé le contrôle du contrat versionné. [Contrôle initial](verification_archive_20261203T101611143098Z.json), [Vérification finale des neuf bruts](verification_archive_20261203T152938996107Z.json)

**Interruption mesurée.** Entre les passages de 10:40 et de 15:29 UTC, le journal présente un écart de 4 h 49. Les quatre heures civiles de réception de 11:00 à 15:00 UTC sont vides. Windows a enregistré des transitions de veille et de reprise pendant cet intervalle. Au réveil, le dernier lot archivé avait dépassé le seuil de fraîcheur de deux heures et une ouverture de connexion PostgreSQL par le worker a expiré. Un passage de reprise en mode `once` a réussi, pendant que le processus automatique, toujours actif, respectait le verrou concurrent. Les trois nouvelles observations portent leur heure réelle de réception. Les heures manquées demeurent visibles. [État périmé avant reprise](verification_archive_20261203T152814633191Z.json), [Événements de veille Windows](veille_windows.json), [État du planificateur](planificateur.json)

La tâche Windows locale reprend la collecte à l'ouverture de session de l'utilisateur. Le déclenchement manuel de cette tâche a réussi. Le poste doit être allumé, connecté et en session pour poursuivre l'acquisition. PostgreSQL écoute seulement sur la boucle locale. Le GPU RTX 4060 Laptop a exécuté un noyau CUDA vérifié. Le PyTorch système est une distribution CPU. Les poids des modèles et leurs performances restent à évaluer aux étapes prévues. [Environnement, dépendances et essai CUDA](environnement.md), [Commandes et fonctionnement du planificateur](commandes.md)

## Recette et décision G1

| Vérification | État au 3 décembre |
| --- | --- |
| Diagnostic de départ | **FAIL initial**, conflit de paquet Python. **PASS après correction**, sept tests et diagnostic réseau terminé. |
| Environnement du collecteur | **PASS** pour Python 3.12.16, PostgreSQL 16.16, sessions en UTC et bibliothèques verrouillées. **BLOCKED** pour Docker Compose sur ce poste. |
| Contrat et intégrité, cas applicables de T01 à T04 | **PASS sur fixtures et base isolée** pour les délais, HTTP 429, 403, 500 et 503, changement de schéma, permis manquant, null, zéro, taux >100 %, vérification gzip, verrou, reprise bornée, annulation et corrections. |
| Tests du produit | **PASS**, 34 tests sous unittest et pytest après corrections. Pytest compte 18 sous-tests dans ces scénarios. [Résultats](revue_s1_20261203/pytest.txt) |
| Calendrier, sauvegarde restaurée et exploitation prolongée | **PASS** pour la restauration locale isolée et le test de changement d'heure des archives. **NON EXÉCUTÉ** pour le calendrier complet, la perte du poste et la recette opérationnelle RPO/RTO. [Restauration](revue_s1_20261203/restauration_20261203T203019018937Z.json) |
| Disponibilité contextuelle F08 et météo prévue | Connecteurs désactivés. Les sept jours d'exploitation manquent. Un bulletin météo exploratoire portait une heure de groupe future par rapport à sa réception. |
| Validation prospective et modèles | **NON EXÉCUTÉ.** Aucune prévision, aucun entraînement, aucun gain estimé. |
| G1 | **EN COURS.** La première revue d'une fenêtre de sept jours pourra avoir lieu le **10 décembre à 03 h 52** à Saguenay. L'interruption observée entre dans le bilan de couverture et peut prolonger la qualification. |

Le choix d'un PostgreSQL natif isolé permet de conserver le moteur et la version imposés pendant l'indisponibilité de Docker. Le rôle de la session worker ne peut ni modifier ni supprimer les observations et les snapshots. Les premiers résultats, les tabulations inattendues dans l'en-tête SAAQ et la correction du fuseau de la base figurent dans les preuves, avec les nouveaux contrôles qui ont réussi. Aucun compte externe, aucune dépense et aucune exposition publique. [Essais du collecteur](tests_collecteur.txt), [Résultat pytest](pytest.txt), [Résultat initial](tests_initial.txt), [Journal des commandes](commandes.md)

## Suite selon la chronologie V6.0

| Jalon | Travail restant et preuve attendue |
| --- | --- |
| S1 / G1 | Garder l'archive active. À J+7, relire les bruts, mesurer les heures reçues, les trous par site/cible, les doublons et le stockage. Examiner les passages périmés ou en échec. Décider G1 sur ces preuves. |
| S2 / G2 | Normalisation et historique trois sites, calendrier local, choix des sources contextuelles sur recette. |
| S3 / G3 | Features connues au cutoff, baselines et premier registre de prévisions futures et de rapprochements. |
| S4 / G4 | Preuve par prévision, exports, tests de restauration et MVP expérimental. |
| S5 / G5 | Agent local à outils en lecture seule et tests de fidélité, de refus et de concurrence. |
| S6 / G6 | Comparaison des baselines, du ML, de Chronos-2 et de TimesFM sur les mêmes origines. LoRA soumise à l'admissibilité du corpus. |
| S7 / G7 | Robustesse, ablations et recette technique. Bilans prospectifs à 30, 60 et 90 jours à partir des émissions réelles de G3. |

Les exigences et scénarios de recette sont indexés par F01 à F24 et T01 à T18 dans les spécifications. Les travaux engagés portent sur F01 à F04 et la qualification initiale de F08. [Feuille de route](../../docs/DEVELOPMENT_ROADMAP.md), [Critères fonctionnels et techniques](../../docs/CAHIER_DES_CHARGES.md#tests-et-critères-de-recette)
