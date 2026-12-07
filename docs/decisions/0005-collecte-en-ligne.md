# ADR 0005 : Collecte en ligne par GitHub Actions et archive publique

Proposition du 7 décembre 2026, à la demande du titulaire (collecte gratuite toutes les 15 minutes, indépendante du poste). **Statut : acceptée le 7 décembre 2026.** Les trois points soumis à décision ont été acceptés par le titulaire ; la décision et sa mise en œuvre sont consignées à la fin de ce document.

## Contexte

L'archive réelle dépend du poste Windows : la veille, les mises à jour et les arrêts créent des trous (ADR 0003). La VM gratuite proposée par l'ADR 0003 suppose la création d'un compte et une carte de vérification. Le titulaire a retenu une autre voie sans compte supplémentaire : GitHub Actions, gratuit et sans limite de minutes pour un dépôt public. Le dépôt sera publié sous `gotflo/fluxivance`.

## Décision proposée

1. **Workflow `collecte`** (`.github/workflows/collecte.yml`), déclenché aux minutes 4, 19, 34 et 49 de chaque heure et à la demande. Il réutilise le téléchargement (`worker.fetch`) et la validation (`parse_batch`) du collecteur local, et n'installe que `services/collectors/requirements.txt`.
2. **Archive dans la branche orpheline `archive`** du même dépôt : brut gzip adressé par SHA-256 (même disposition que `data/archive`), contrat de source utilisé, manifeste JSONL en ajout seulement et fichier d'état. Le workflow n'écrit nulle part ailleurs et n'accède à aucune base.
3. **Import local explicite** (`scripts/import_online_archive.py`) vers PostgreSQL, par le même chemin d'insertion que le worker, avec `known_at` égal au `fetched_at` du manifeste. Le journal des exécutions en ligne est une nouvelle table `online_run` (migration `0005_collecte_en_ligne`). Le journal `job_run` reste réservé au worker local, dont l'échéancier, les reprises et les suspensions ne sont pas modifiés.
4. **Contrôle** : `scripts/verify_archive.py` réunit les deux journaux pour les échéances de collecte et vérifie le lien de chaque capture importée.

## Points soumis à décision

- **Redistribution publique.** La branche `archive` d'un dépôt public redistribue le JSON brut de patient.quebec, qui couvre les 120 permis du Québec et inclut l'agrégation et la géolocalisation de Temps aux Urgences. Le registre qualifié (`rights_scope.redistribution`) indique que les données MSSS peuvent être partagées sous CC BY 4.0, mais que la licence d'une redistribution autonome de ces enrichissements géographiques n'est pas explicitée. L'archive applique l'attribution complète du registre, le lien vers la licence, l'absence d'affiliation et la mention des transformations (compression gzip seulement). Le choix de publier le brut intact, plutôt qu'un extrait limité aux trois sites, préserve l'empreinte SHA-256 et le rejeu exact. Il reste une décision du titulaire, éventuellement après demande écrite à patient.quebec.
- **Deux producteurs simultanés.** L'ADR 0001 prévoit un seul collecteur réel. Tant que le worker local tourne, la source reçoit deux requêtes par quart d'heure, de deux clients distincts qui respectent chacun l'espacement de cinq minutes. Les deux archives ne se mélangent qu'à l'import, sous le verrou consultatif du worker. Le titulaire choisit entre garder les deux (redondance) ou mettre le poste en pause.
- **Niveau de migration de la base réelle.** L'ADR 0001 maintient la base réelle sur `0003_contrat_requis` pendant G1. L'import exige `0005_collecte_en_ligne`, donc aussi `0004_prevision` (tables de prévision vides et inertes). La collecte en ligne fonctionne sans cette migration ; seul l'import local l'attend.

## Conséquences et risques

- Les exécutions planifiées de GitHub peuvent être retardées ou sautées en période de charge ; elles apparaissent comme échéances manquées dans `verify_archive.py`.
- Une capture en ligne reçue avant une capture locale du même lot n'est pas intégrée (`out_of_order`) : elle avancerait la date de connaissance d'une révision déjà enregistrée, ce que le registre en ajout seulement interdit. La donnée reste dans l'archive publique.
- Le statut de source affiché par l'API lit `job_run` seulement. L'affichage des exécutions en ligne demande une adaptation de `apps/api`, hors de cette décision.
- La branche grossit d'environ 0,2 à 0,5 Go par an selon le nombre de lots distincts (estimation dans le guide). Une rotation annuelle de branche reste possible.

## Décision du titulaire

Le 7 décembre 2026, le titulaire accepte les trois points :

1. **Redistribution publique.** Le JSON brut est publié intact dans la branche `archive`, avec l'attribution, la licence, la mention des transformations et l'absence d'affiliation décrites plus haut. La licence des enrichissements de géolocalisation reste à confirmer auprès de patient.quebec. En cas de demande du fournisseur, la collecte en ligne est suspendue par la variable `COLLECTE_EN_LIGNE`.
2. **Deux producteurs.** Le worker local et la collecte en ligne tournent tous les deux, pour la redondance. Chacun respecte l'espacement de cinq minutes.
3. **Migration de la base réelle.** La base réelle passe de `0003_contrat_requis` à `0005_collecte_en_ligne` pendant G1. Les tables de prévision créées par `0004_prevision` restent vides : la porte `forecasting` de `config/sources.yaml` reste fermée jusqu'à la décision G1. Ce point modifie le point 3 de l'[ADR 0001](0001-developpement-pendant-g1.md).

## Mise en œuvre

Toutes les heures sont en UTC, le 7 décembre 2026.

- **10 h 15.** Variable de dépôt `COLLECTE_EN_LIGNE` mise à `actif`, puis premier passage manuel (exécution 47798394410) : HTTP 200, validation `ok` pour les trois sites, lot du fournisseur de 09 h 50. La branche `archive` a été créée par ce passage.
- **10 h 17.** Sauvegarde de la base réelle avant migration (`pg_dump`, format personnalisé, conservée hors du dépôt), puis migration à `0005_collecte_en_ligne` et nouvelle attribution des droits du collecteur et du lecteur.
- **10 h 18.** Import de la branche `archive` : une exécution en ligne journalisée dans `online_run`, sans révision nouvelle (lot déjà reçu par le worker local). Un second import n'ajoute rien. Contrôle de l'archive : intégrité PASS, droits du collecteur PASS.

Conséquences sur le code :

- **Ouverture du registre dans l'API.** L'API considérait le registre ouvert dès que ses tables existaient, ce qui supposait la migration 0004 postérieure à G1. Le registre est maintenant ouvert seulement si la porte `forecasting` est ouverte ou si une émission est déjà inscrite. Sinon, l'API répond toujours `awaiting_g1`.
- **Initialisation des conteneurs.** `infra/entrypoint.py` vise désormais `0005_collecte_en_ligne`, pour qu'une base restaurée depuis le poste soit acceptée par l'hébergement de l'ADR 0003.
- **Installation locale.** `scripts/local_archive.ps1 setup` applique `0005_collecte_en_ligne`. `scripts/provision_reader.py` accorde aussi la lecture de `online_run`.

[Guide d'exploitation](../../infra/COLLECTE_EN_LIGNE.md) · [ADR 0001](0001-developpement-pendant-g1.md) · [ADR 0003](0003-hebergement-prototype.md)
