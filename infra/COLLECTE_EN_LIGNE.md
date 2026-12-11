# Collecte en ligne avec GitHub Actions

Le workflow `collecte` (`.github/workflows/collecte.yml`) archive le flux hospitalier qualifié toutes les 15 minutes, sans dépendre du poste Windows ni d'un serveur. Il écrit uniquement dans la branche orpheline `archive` du dépôt. Il n'accède à aucune base de données et n'utilise aucun secret ajouté : seulement le jeton temporaire du workflow, limité à ce dépôt avec le droit `contents: write`. Les choix et les points soumis à décision sont décrits dans l'[ADR 0005](../docs/decisions/0005-collecte-en-ligne.md).

## Activation

Chaque déclenchement s'arrête sans rien collecter tant que la variable de dépôt `COLLECTE_EN_LIGNE` ne vaut pas `actif`. Le workflow a été livré inactif, puis **activé le 7 décembre 2026 à 10 h 15 UTC**, après la décision du titulaire sur les points de l'ADR 0005. Commandes utilisées :

```powershell
gh variable set COLLECTE_EN_LIGNE --body actif --repo gotflo/fluxivance
gh workflow run collecte --repo gotflo/fluxivance
```

Pour suspendre sans toucher au code : `gh variable set COLLECTE_EN_LIGNE --body inactif --repo gotflo/fluxivance`. La même variable commande le workflow `controle`.

## Déclenchement fiable

Le déclenchement planifié de GitHub ne tient pas la cadence : le 7 décembre 2026, entre 10 h 15 et 23 h 13 UTC, il n'a lancé qu'un passage sur 52 créneaux ([ADR 0007](../docs/decisions/0007-exploitation-sans-poste.md)). Un service externe lance donc les workflows par l'API de GitHub. Ces étapes demandent la création d'un compte et d'un jeton : elles reviennent au titulaire.

Une fois la [VM](DEPLOIEMENT_GRATUIT.md) en service, son collecteur tient la cadence de G1 et importe chaque heure cette branche. Le déclenchement externe reste utile pour que la copie publique soit régulière, mais il n'est plus indispensable.

**En service depuis le 11 décembre 2026.** Le titulaire a créé le jeton et les deux tâches selon les étapes ci-dessous. Premiers lancements externes, tous réussis (événement `workflow_dispatch`) : `collecte` à 18 h 04, 18 h 19, 18 h 34 et 18 h 49 UTC, de 22 à 24 secondes chacun ; `controle` à 18 h 52 UTC, intégrité de l'archive PASS. Le jeton expire le 10 décembre 2027 : le renouveler avant, puis remplacer sa valeur dans les deux tâches.

**1. Jeton à granularité fine.** Sur GitHub : Settings, Developer settings, Personal access tokens, Fine-grained tokens, Generate new token.

| Champ | Valeur |
| --- | --- |
| Token name | `fluxivance-declencheur` |
| Expiration | 1 an au plus, avec un rappel pour le renouveler |
| Repository access | Only select repositories : `gotflo/fluxivance` |
| Repository permissions | Actions : Read and write (Metadata : Read-only est ajouté d'office) |

Le jeton n'est affiché qu'une fois. Il ne doit être écrit ni dans le dépôt, ni dans un journal, ni dans un message.

**2. Deux tâches sur cron-job.org** (gratuit, sans carte bancaire). Après la création du compte : Create cronjob, puis l'onglet Advanced pour la méthode, les en-têtes et le corps.

| Champ | Tâche `collecte` | Tâche `controle` |
| --- | --- | --- |
| URL | `https://api.github.com/repos/gotflo/fluxivance/actions/workflows/collecte.yml/dispatches` | `https://api.github.com/repos/gotflo/fluxivance/actions/workflows/controle.yml/dispatches` |
| Planification | Personnalisée, minutes 4, 19, 34 et 49 de chaque heure | Personnalisée, minute 52 de chaque heure |
| Méthode | POST | POST |
| En-têtes | `Accept: application/vnd.github+json`, `Authorization: Bearer <jeton>`, `X-GitHub-Api-Version: 2022-11-28`, `Content-Type: application/json` | Les mêmes |
| Corps | `{"ref":"main"}` | `{"ref":"main"}` |

Le fuseau de la tâche ne change pas les minutes : celui proposé par le compte (America/Toronto) diffère de l'UTC d'un nombre entier d'heures. Les tâches en service l'ont gardé.

GitHub répond `204` quand l'exécution est créée. Dans l'onglet Actions, les exécutions apparaissent avec l'événement `workflow_dispatch` toutes les 15 minutes.

**3. Révocation.** Supprimer le jeton dans les réglages de GitHub arrête aussitôt les déclenchements externes. Le déclenchement planifié de GitHub reste en place comme secours ; un passage lancé moins de 300 secondes après le précédent n'appelle pas la source.

## Ce qui s'exécute

- **Déclenchement** : par le service externe ci-dessus, aux minutes 4, 19, 34 et 49 de chaque heure (UTC) ; par le planificateur de GitHub aux mêmes minutes, en secours ; et à la demande (`workflow_dispatch`). Groupe de concurrence `collecte-archive` : une exécution à la fois, celle en cours n'est jamais annulée. Durée maximale : 12 minutes.
- **Préparation** : copie de la branche principale sans conserver d'identifiants, Python 3.12, installation de `services/collectors/requirements.txt` seulement.
- **Collecte** : `python -m services.collectors.online`, qui :
  1. clone la branche `archive` en dépôt nu, profondeur 1, sans blobs (seuls les arbres sont transférés). Si la branche n'existe pas, elle est créée au premier envoi par un commit sans parent ;
  2. lit `state/patient_quebec.json` (dernier appel, échéance, suspension) ;
  3. retient les sources comme le worker local : `patient_quebec`, activée, `qualified`, `qualified_url` identique à `url`, en HTTPS ;
  4. envoie une requête GET par la fonction `worker.fetch` du collecteur local : même en-tête `User-Agent: Fluxivance/0.1 (public-data-archive)`, délai total de 15 s, 2 Mio au plus, `Content-Type: application/json` exigé, certificats TLS vérifiés ;
  5. valide le corps avec `parse_batch` (schéma 1.0, trois sites configurés, licence, attribution, heures du fournisseur non futures) ;
  6. ajoute les fichiers et pousse un commit `Collecte AAAA-MM-JJTHH:MMZ` (début de l'exécution, UTC) avec l'identité `github-actions[bot] <41898282+github-actions[bot]@users.noreply.github.com>`.
- **Refus de poussée** : si la branche a avancé entre-temps, le module reprend la nouvelle tête et y rejoue les ajouts de l'exécution (même effet qu'un rebase, sans conflit possible sur le manifeste). Au plus 4 essais, après 5, 10 puis 20 secondes.
- **Code de sortie** : 0 si l'archive est poussée, y compris quand la source a échoué (avertissement dans le résumé de l'exécution) ; 2 si l'archive n'a pas pu être écrite ; 3 si la source vient de répondre 401, 403, 410 ou 451.

## Respect de la source

- Une requête réussie au plus par ressource et par exécution.
- Erreur réseau, 429 ou 5xx : un seul nouvel essai dans l'exécution, après au moins `min_interval_seconds` du registre (300 s, espacement demandé par l'API publique) ou le `Retry-After` s'il est plus long. Si l'attente dépasse 6 minutes, pas de nouvel essai : l'échéance est inscrite dans l'état (`not_before`) et les exécutions suivantes la respectent.
- 401, 403, 410 ou 451 : suspension (`"suspended": true` dans l'état). Les exécutions suivantes n'appellent plus la source. La reprise demande une vérification humaine, puis la remise de `suspended` à `false` dans `state/patient_quebec.json` sur la branche `archive`.
- Deux exécutions rapprochées (une exécution retardée suivie d'une exécution à l'heure) : la seconde n'appelle pas la source si le dernier appel date de moins de 300 s.
- Autre code ou représentation inattendue : échec consigné, prochain essai à l'exécution suivante.

## Où vont les données

Branche `archive` du dépôt, sans historique commun avec la branche principale.

| Chemin | Contenu |
| --- | --- |
| `README.md` | Attribution, licence, absence d'affiliation, description |
| `.gitattributes` | `* -text` : aucune conversion de fin de ligne, les empreintes portent sur les octets exacts |
| `raw/patient_quebec/<xx>/<sha256>.json.gz` | Réponse valide compressée en gzip (horodatage gzip nul). `<sha256>` est l'empreinte des octets reçus, `<xx>` ses deux premiers caractères. Même disposition que `data/archive/patient_quebec`. Écrit seulement si l'empreinte est nouvelle. |
| `raw/patient_quebec/quarantine/<xx>/<sha256>.json.gz` | Réponse JSON refusée par la validation, comme la quarantaine du worker |
| `contracts/<sha256>.json` | Entrée du registre et `collection_scope` utilisés. L'empreinte est celle de `contract_hash`, identique à `source_contract.sha256` en base. |
| `manifest/AAAA/MM/JJ.jsonl` | Une ligne par exécution et par ressource, en ajout seulement, classée par jour UTC du début de l'exécution |
| `state/patient_quebec.json` | Dernier appel, `not_before`, suspension et motif |

## Format du manifeste

Chaque ligne est un objet JSON en UTF-8. Les instants sont en UTC au format ISO 8601 avec le suffixe `Z`.

| Champ | Sens |
| --- | --- |
| `v` | Version du format (1) |
| `run_id` | `<GITHUB_RUN_ID>.<GITHUB_RUN_ATTEMPT>` |
| `run_started_at` | Début de l'exécution |
| `collected_by` | `online-collect` |
| `code_version` | Commit du code exécuté (`GITHUB_SHA`) |
| `source_id`, `url` | Ressource |
| `outcome` | `fetched` (corps valide), `failed`, `skipped` (aucune requête) |
| `skip_reason` | `min_interval`, `not_before`, `suspended`, `disabled` ou `unqualified_url` |
| `requested_at` | Début du dernier essai |
| `fetched_at` | Fin de réception du corps, ou instant du constat d'échec. Pour une capture importée, c'est le `known_at` des observations. |
| `attempts` | Nombre d'essais (0 sans requête) |
| `http_status` | Code HTTP du dernier essai, `null` sans réponse |
| `etag`, `last_modified` | En-têtes `ETag` et `Last-Modified`, s'ils sont présents |
| `sha256`, `size` | Empreinte et taille en octets du corps reçu, non compressé |
| `path`, `stored` | Chemin du gzip ; `stored` vaut `true` si cette exécution l'a ajouté, `false` s'il existait déjà |
| `contract_sha256` | Contrat de source utilisé |
| `validation` | `status` (`ok`, `stale`, `invalid`), `error`, `provider_batch_at` (`msssUpdatedAt`), `provider_data_at` (`dataUpdatedAt`), `provider_stale`, `sites` |
| `next_attempt_at` | Prochaine tentative permise, `null` après une suspension ou sans requête |
| `error` | Code court (`http_503`, `ReadTimeout`, `schema:...`), `null` en cas de succès |

## Contrôle en ligne

Le workflow `controle` (`.github/workflows/controle.yml`) examine l'archive sans poste, une fois par heure à la minute 52 et à la demande :

1. copie complète de la branche `archive` ;
2. base PostgreSQL 16 jetable, propre à l'exécution, migrée à la dernière révision, avec le rôle `fluxivance_worker` ;
3. import de toute la branche par `scripts/import_online_archive.py`, avec les mêmes contrôles que l'import local ;
4. revue par la fonction de `scripts/verify_archive.py`, en lecture seule avec le rôle du collecteur ;
5. publication par `scripts/online_control.py` dans `controle/` sur la branche `archive`, avec reprise après un refus de poussée.

| Fichier | Contenu |
| --- | --- |
| `controle/ETAT.md` | Résumé lisible sur la page du dépôt : statut de G1, points de revue, échéances manquées, heures couvertes par site, dernière capture |
| `controle/etat.json` | Rapport complet du dernier contrôle, au format de `verify_archive.py` |
| `controle/historique.jsonl` | Une ligne par contrôle, en ajout seulement : progression de G1 dans le temps |

Le résumé de chaque exécution s'affiche aussi dans l'onglet Actions. La base ne contient que les captures de la collecte en ligne ; les captures du poste n'y figurent pas.

## Importer dans l'archive locale

L'import exige une base migrée à `0005_collecte_en_ligne`, ce qui inclut `0004_prevision`. La base réelle du poste y a été migrée le 7 décembre 2026, après sauvegarde (ADR 0005). La migration accorde `SELECT, INSERT` sur `online_run` au rôle `fluxivance_worker` s'il existe ; `services/collectors/provision.py` fait de même lors d'un nouveau provisionnement.

Obtenir une copie de la branche, depuis la racine du dépôt :

```powershell
git fetch origin archive
git worktree add ..\fluxivance-archive origin/archive
# Mises à jour suivantes
git fetch origin archive
git -C ..\fluxivance-archive checkout --detach origin/archive
```

Simuler, importer puis contrôler, avec les variables libpq du lanceur local :

```powershell
$env:PGHOST = '127.0.0.1'; $env:PGPORT = '55432'; $env:PGDATABASE = 'fluxivance'
$env:PGUSER = 'fluxivance_worker'; $env:PGPASSFILE = (Resolve-Path data/local/pgpass); $env:PYTHONUTF8 = '1'
.\.venv\Scripts\python.exe -m scripts.import_online_archive --archive-dir ..\fluxivance-archive --dry-run
.\.venv\Scripts\python.exe -m scripts.import_online_archive --archive-dir ..\fluxivance-archive
.\.venv\Scripts\python.exe scripts/verify_archive.py --out reports/observatoire
```

Fonctionnement :

- Les lignes sont traitées dans l'ordre de `requested_at`. Chacune est importée une seule fois : l'empreinte SHA-256 de la ligne est unique dans `online_run.manifest_sha256`. Relancer l'import ne crée aucun doublon.
- L'import prend le même verrou consultatif PostgreSQL que le worker (attente de 60 s au plus) : aucune requête du worker ne s'intercale.
- Pour une capture valide : contrôle de l'empreinte et de la taille, du contrat et de sa qualification, puis `parse_batch` avec le `fetched_at` du manifeste. Le gzip est copié sous `data/archive/patient_quebec/<xx>/<sha256>.json.gz` (contrôle d'intégrité s'il existe déjà), puis `worker.persist` crée le `raw_snapshot` (`fetched_at` du manifeste) et les révisions d'observation (`known_at` égal à `fetched_at`). La ligne `online_run` relie l'exécution à sa capture.
- **Ordre des révisions.** Les révisions sont en ajout seulement et `verify_archive.py` les rejoue dans l'ordre des réceptions. Une capture identique à l'état connu à son instant n'ajoute rien. Une capture différente n'est intégrée que si aucune capture du même lot n'a été reçue après elle. Sinon, elle est journalisée `out_of_order`, sans `raw_snapshot` ni observation. C'est le cas d'un lot vu en ligne quelques minutes avant le worker local, si l'import a lieu après : l'observation existe déjà, seule sa date de connaissance plus précoce n'est pas reprise.
- Statuts de `online_run` : `ok`, `stale`, `failed`, `suspended`, `skipped` (aucune requête), `out_of_order`. Une capture refusée par la validation est copiée dans la quarantaine locale.
- Un fichier absent ou illisible dans la copie locale n'est pas journalisé : la ligne sera reprise au prochain import.
- Code de sortie : 0 sans erreur, 1 si des lignes restent à reprendre, 2 si l'import est bloqué (migration absente, verrou occupé, connexion).

`scripts/verify_archive.py` lit `online_run` quand la table existe. Les appels effectifs à la source, locaux ou en ligne, sont réunis pour les échéances manquées, les heures journalisées et les intervalles. Chaque capture doit être reliée à exactement une exécution, locale ou en ligne, avec les mêmes contrôles d'horloge, de statut et de nombre de révisions. Le rapport ajoute la section `online_runs` et le point de revue `acces_en_ligne_suspendu`. Avant l'import, les exécutions en ligne ne sont pas visibles de ce contrôle : le manifeste de la branche en est la preuve.

## Mettre en pause ou arrêter

- Pause : onglet Actions, workflow `collecte`, "Disable workflow", ou `gh workflow disable collecte`. Reprise : `gh workflow enable collecte`.
- Exécution immédiate : `gh workflow run collecte`, ou "Run workflow" dans l'onglet Actions.
- Arrêt définitif : supprimer `.github/workflows/collecte.yml` de la branche principale. La branche `archive` reste en place.
- Les données déjà poussées restent publiques dans les clones et les copies du dépôt, même si la branche est supprimée ensuite.

## Coexistence avec le worker local

Les deux collecteurs sont indépendants. Tant que le worker local tourne, la source reçoit deux requêtes par quart d'heure, de deux adresses distinctes qui respectent chacune l'espacement de cinq minutes. Pour une seule requête par quart d'heure, mettre le poste en pause (`scripts/local_archive.ps1 pause-collection`) et importer périodiquement la branche `archive`. Les deux journaux restent séparés : `job_run` pour le worker local, `online_run` pour la collecte en ligne.

## Limites connues

- **Retards et exécutions sautées.** GitHub ne garantit pas l'heure des exécutions planifiées : elles peuvent être retardées, voire abandonnées, quand la charge est forte. Mesure du 7 décembre 2026 : un passage planifié sur 52 créneaux entre 10 h 15 et 23 h 13 UTC. D'où le déclenchement externe décrit plus haut. Même déclenchées par l'API, les exécutions attendent un exécuteur libre ; les intervalles manqués apparaissent dans `controle/ETAT.md` et dans `verify_archive.py` après l'import.
- **Désactivation après 60 jours.** Dans un dépôt public, GitHub désactive les workflows planifiés après 60 jours sans activité du dépôt. Les commits de collecte poussés toutes les 15 minutes devraient constituer cette activité ; ce point reste à confirmer en exploitation. En cas de désactivation, GitHub prévient par courriel ; réactiver avec `gh workflow enable collecte`.
- **Croissance du stockage.** Essai réel du 7 décembre 2026 : réponse de 71 274 octets, gzip de 13 061 octets, ligne de manifeste de 924 octets, contrat de 2 808 octets (écrit une fois par version du registre). La réponse change plus souvent que l'heure de lot : à 05 h 39 et 05 h 46 UTC, le même lot de 04 h 50 a donné deux empreintes différentes. Sur l'archive locale, une journée complète (4 décembre, heure de l'Est) a produit 46 gzip distincts ; 112 gzip occupent 1 394 225 octets. Estimation pour la branche : 46 à 96 gzip nouveaux par jour, soit 0,6 à 1,3 Mo par jour et 0,2 à 0,5 Go par an, plus le manifeste (environ 89 Ko par jour avant compression) et les arborescences Git de chaque commit, que Git compresse fortement. Ces valeurs sont à remesurer après quelques semaines (`git count-objects -vH` sur un clone). Les clones de l'exécution restent petits (arbres seulement). Si la branche devient trop lourde, une rotation annuelle (`archive-2027`, etc.) reste possible.
- **Données publiques.** La branche est publique. Les données MSSS sont publiées sous CC BY 4.0, avec l'attribution complète du registre (MSSS, Données Québec, Temps aux Urgences avec lien vers https://patient.quebec), le lien vers la licence, la mention des transformations (compression gzip seulement) et l'absence d'affiliation. Le JSON brut couvre les 120 permis et contient l'agrégation et la géolocalisation de Temps aux Urgences, dont la licence de redistribution autonome n'est pas explicitée dans le registre. Le titulaire a accepté cette publication le 7 décembre 2026 (ADR 0005) ; la licence de ces enrichissements reste à confirmer auprès de patient.quebec.
- **Accès depuis GitHub.** Les adresses des exécuteurs GitHub sont partagées : le fournisseur peut les limiter ou les bloquer. Un 401, 403, 410 ou 451 suspend la collecte en ligne jusqu'à décision humaine.
- **Horloge.** `requested_at` et `fetched_at` viennent de l'horloge de l'exécuteur GitHub, synchronisée par le système.
- **Statut affiché par l'API.** L'API lit `job_run` pour l'état de la source. Les exécutions en ligne importées sont dans `online_run` et n'y apparaissent pas encore ; leurs observations, elles, sont servies normalement.

## Vérifications

- Tests sans réseau : `tests/test_online_collect.py` (écriture, déduplication par empreinte, ligne de manifeste en cas de succès, d'échec et sans requête, espacement, suspension, branche orpheline, refus de poussée puis rejeu sur un dépôt Git local) et `tests/test_online_import.py` (idempotence, `known_at` issu du manifeste, simulation, captures hors ordre, contrôle par `verify_archive.verify` sur la base `fluxivance_synthetic`).
- Essai réel unique, le 7 décembre 2026 à 05 h 46 UTC, à sept minutes des appels du worker local, vers un répertoire temporaire supprimé ensuite (`--out-dir`, un seul essai) : HTTP 200, validation `ok` pour les trois sites, lot du fournisseur de 04 h 50 UTC, aucun en-tête `ETag` ni `Last-Modified`.
- Premier passage sur GitHub, le 7 décembre 2026 à 10 h 16 UTC (exécution manuelle 47798394410) : authentification par le jeton du workflow, création de la branche `archive` par un commit sans parent, HTTP 200 depuis les adresses de GitHub, validation `ok` pour les trois sites, lot du fournisseur de 09 h 50 UTC, réponse de 53 257 octets. Import dans la base réelle : une ligne `online_run` au statut `ok`, aucune révision nouvelle, second import sans doublon.
- Régularité du déclenchement planifié de GitHub, du 7 décembre 2026 à 10 h 15 UTC au même jour à 23 h 13 UTC : un passage (19 h 50 UTC) sur 52 créneaux, réussi. Le déclenchement externe reste à mettre en place par le titulaire, puis à mesurer sur plusieurs jours dans `controle/historique.jsonl`.
- Contrôle en ligne : tests sans réseau `tests/test_online_control.py` (résumé, historique en ajout seulement, reprise après refus de poussée). Essai local du 7 décembre 2026 à 23 h 19 UTC en lecture seule sur la base du poste, résultat écrit dans un répertoire temporaire.
- Actions GitHub : `actions/checkout@v7` et `actions/setup-python@v7` depuis le 7 décembre 2026, écrites pour Node 24. Le premier passage utilisait encore les versions v4 et v5, ce qui produisait un avertissement de dépréciation de Node 20.
