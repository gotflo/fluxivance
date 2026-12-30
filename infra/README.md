# Observatoire Fluxivance avec Docker Compose

Cette configuration lance une base PostgreSQL 16 indépendante, l'API de lecture et le site statique. Depuis l'hôte, le site répond sur `http://127.0.0.1:8180` et l'API sur `http://127.0.0.1:8180/api/v1/health`. Caddy transmet les requêtes du navigateur à l'API sur la même origine. L'API n'a ni port publié ni accès à Internet. PostgreSQL écoute uniquement dans le réseau Compose privé. Les services ne montent aucun répertoire de la base Windows.

Collecte sans serveur : le workflow GitHub Actions `collecte` archive le flux hospitalier toutes les 15 minutes dans la branche `archive` du dépôt, sans base de données. Voir [Collecte en ligne](COLLECTE_EN_LIGNE.md) pour le format, l'import local et l'arrêt.

Hébergement permanent : [VM gratuite Oracle Cloud](DEPLOIEMENT_GRATUIT.md). Sur la VM, deux actions ponctuelles du conteneur applicatif s'ajoutent à `init`, `api`, `scheduler` et `forecaster`, toutes deux avec le rôle du collecteur : `import-archive` importe la branche `archive` montée en lecture seule sur `/archive`, et `controle` écrit la revue G1 de la base dans `data/local/controle/` sur le volume de données. `scripts/cloud/archive_sync.sh` les enchaîne chaque heure ; `scripts/cloud/check_stack.sh` est la recette de la plateforme en service, sans appel aux sources. Quand la capacité Ampere manque, `scripts/cloud/oracle_launch_retry.py` crée la VM en réessayant à intervalle régulier, sans jamais dépasser l'offre gratuite ni créer de doublon.

## Premier démarrage

Depuis la racine du projet, sur un hôte disposant de Python 3 et du moteur Docker avec Compose, exécuter les commandes suivantes. Sous Windows, remplacer `python3` par `python` ou le chemin du Python du projet.

```sh
python3 infra/generate_secrets.py
docker compose -f infra/compose.yaml config --quiet
docker compose -f infra/compose.yaml up -d --build
docker compose -f infra/compose.yaml ps -a
docker compose -f infra/compose.yaml logs init
```

Le générateur crée quatre secrets indépendants dans `data/compose-secrets/`. Il préserve les fichiers existants. Sur Linux, le répertoire privé est réservé au propriétaire. Chaque conteneur reçoit uniquement les fichiers nécessaires. Les secrets sont exclus de Git et du contexte de construction. Les identifiants libpq générés dans les conteneurs sont privés et résident dans un système de fichiers temporaire.

Le service `db` crée le volume de données. Le service ponctuel `init` vérifie PostgreSQL 16, applique la migration `0005_collecte_en_ligne` (même révision que la base du poste depuis l'ADR 0005), provisionne les droits et vérifie que les deux comptes peuvent se connecter. Un schéma d'une version ultérieure ou inconnue interrompt l'initialisation. Le lecteur `fluxivance_reader` sert l'API. Le collecteur dispose de `fluxivance_worker`. Le mot de passe de `fluxivance_admin` est accessible uniquement à PostgreSQL et à l'initialisation. L'API peut servir un observatoire vide avec l'état `no_data` avant la première collecte ou une restauration.

## Activer la collecte sur un hôte unique

Le profil `collecte` est facultatif. Les deux installations ont des verrous locaux indépendants. Avant une bascule, arrêter le producteur précédent, vérifier son dernier appel et respecter la cadence de quinze minutes. La mise en route du site seul laisse le collecteur natif en activité.

Sur le poste Windows, après vérification de l'hôte de destination, exécuter la pause depuis la racine et attendre le message de confirmation avant de prendre la copie finale.

```powershell
powershell -NoProfile -File scripts/local_archive.ps1 pause-collection
powershell -NoProfile -File scripts/local_archive.ps1 status
```

La pause crée `data/local/collection.paused`, attend la fin de la requête en cours et l'écriture du journal sous le verrou PostgreSQL du collecteur. Elle arrête ensuite le planificateur identifié et maintient la base disponible pour le transfert. En cas d'erreur, le marqueur persiste. Relancer la pause et vérifier son succès avant de copier. La tâche de connexion Windows appelle `start`. Tant que le marqueur existe, les actions `start`, `restart` et `once` du lanceur s'abstiennent de collecter. Employer le lanceur pour toute collecte native, y compris au redémarrage. Une invocation directe du module Python se trouve hors de ce mécanisme.

Restaurer sur la destination la base et les gzip de la même copie. Le journal restauré conserve `next_attempt_at`, y compris un `Retry-After` au-delà de quinze minutes ou une suspension indéfinie. Vérifier la dernière ligne du journal avant d'activer le profil. Garder le poste Windows en pause pendant la collecte distante.

```sh
docker compose -f infra/compose.yaml --profile collecte up -d scheduler
docker compose -f infra/compose.yaml logs --tail 20 scheduler
docker compose -f infra/compose.yaml --profile collecte ps
```

Les connexions sortantes du collecteur passent par son réseau dédié. Une fois démarrés, PostgreSQL, l'API, Caddy et le collecteur ont la politique `unless-stopped`. Sur un serveur Linux, le moteur Docker doit lui-même démarrer avec l'hôte. L'arrêt explicite du collecteur se fait avec `docker compose -f infra/compose.yaml --profile collecte stop scheduler`.

Pour reprendre sur Windows, confirmer l'arrêt du producteur distant. S'il a collecté depuis la bascule, reprendre son état d'archive et son dernier journal avant toute réactivation, en respectant la prochaine tentative ou la suspension qu'il a enregistrée. Si aucun autre producteur n'a pris le relais, la base Windows contient déjà cet état.

```powershell
powershell -NoProfile -File scripts/local_archive.ps1 resume-collection
powershell -NoProfile -File scripts/local_archive.ps1 status
```

La reprise enlève le marqueur et lance le planificateur. Le worker applique le `next_attempt_at` déjà inscrit dans sa base. La pause et la reprise ne modifient aucune observation ni aucune ligne de journal.

## Activer les prévisions

Le profil `prevision` lance `forecaster`, séparé du collecteur : il émet les prévisions au dernier relevé connu, vérifie les échéances, puis fait tourner LightGBM en ombre ([ADR 0009](../docs/decisions/0009-modeles-en-ombre.md)). Il refuse de démarrer un cycle sans la décision G1 du registre ([ADR 0008](../docs/decisions/0008-ouverture-g1.md)). Son image est la seule à contenir LightGBM ; il utilise le rôle du collecteur, sans accès à Internet.

Le paquet de modèles n'est ni dans Git ni dans l'image. Il s'apprend sur le poste ([ml/classical](../ml/classical/README.md)) et se copie dans `data/models/lightgbm/`, monté en lecture seule. Le service prend le plus récent à chaque passage, sans redémarrage. Sans paquet valide, les modèles simples et la vérification continuent et le journal donne la raison.

```sh
mkdir -p data/models/lightgbm
docker compose -f infra/compose.yaml --profile prevision up -d --build forecaster
docker compose -f infra/compose.yaml --profile prevision logs --tail 5 forecaster
```

Arrêt : `docker compose -f infra/compose.yaml --profile prevision stop forecaster`. Les prévisions déjà inscrites restent dans le registre.

## Réponses partagées

Les lectures publiques de l'API sont gardées 10 secondes en mémoire (`FLUXIVANCE_CACHE_SECONDS` dans `compose.yaml`, 0 pour désactiver). Des lecteurs simultanés de la même adresse attendent un seul calcul et reçoivent la même réponse. Passé ce délai, la réponse précédente reste servie pendant une minute au plus, le temps qu'une seule tâche la recalcule : une panne passagère de la base ne se voit donc pas. L'administration, l'assistant, les exports et l'état de santé n'y passent jamais ; une erreur n'est pas gardée. Dès qu'un nouveau relevé est connu, les réponses calculées avant lui ne servent plus. La mémoire est limitée à 16 Mo : quand elle est pleine, la réponse la plus ancienne laisse sa place.

## Limite de lectures par visiteur

Un visiteur peut faire 600 lectures d'un coup, puis garder ce rythme par minute (`FLUXIVANCE_RATE_LIMIT_PER_MIN`, 0 pour désactiver). Au-delà, l'API répond 429 avec le délai à attendre dans `Retry-After`. Les pages, scripts et polices ne comptent pas.

Caddy transmet l'adresse de chaque visiteur et remplace celle que le visiteur aurait inventée. L'API ne croit cette adresse que si la connexion vient d'un réseau de `FLUXIVANCE_TRUSTED_PROXIES`, soit les réseaux Docker dans `compose.yaml`. Avec un autre serveur web, indiquer son réseau, sinon tous les visiteurs partagent un seul compte. Un bloc IPv6 /64 compte pour un visiteur.

L'adresse reste en mémoire deux minutes environ, le temps de compter. L'API ne l'écrit pas dans ses journaux.

Toutes les lectures ne pèsent pas pareil. Une réponse déjà calculée compte pour une, une liste courte pour trois, un export pour vingt, une question à l'assistant pour vingt-cinq et le bilan de toutes les prévisions pour soixante (`cost` dans `apps/api/limits.py`). Les bilans et les exports passent aussi un par un, avec six places d'attente : au-delà, l'API répond 503 et invite à revenir. Une question à l'assistant est limitée à 16 Ko, et un visiteur en pose deux à la fois au plus. Un visiteur a au plus soixante demandes en cours, même s'il raccroche avant la réponse.

Chaque service garde 30 Mo de journaux au plus. Celui de l'API note le chemin, le résultat et la durée de chaque lecture, sans paramètre ni adresse.

## Accès et conservation

Sur un serveur distant, le tunnel `ssh -L 8180:127.0.0.1:8180 utilisateur@serveur` donne accès au site depuis la machine de travail, sans ouvrir de port web sur Internet. Le jeton opérateur de cette installation est conservé dans `data/compose-secrets/operator_token`.

| Contenu | Emplacement |
| --- | --- |
| PostgreSQL 16, base `fluxivance` | Volume `fluxivance-observatoire_postgres`, monté sur `/var/lib/postgresql/data` |
| Gzip hospitaliers | Volume `fluxivance-observatoire_archives`, sous `/app/data/archive/patient_quebec/` |
| Verrou et PID du planificateur | Même volume, sous `/app/data/local/` |
| Secrets de cette installation | Répertoire privé de l'hôte `data/compose-secrets/` |

Ces noms supposent le nom de projet fourni par `infra/compose.yaml`. Les volumes persistent après un arrêt normal. Pour une reprise complète, la sauvegarde doit couvrir la base, les fichiers bruts et les secrets correspondants. La commande `docker compose down -v` supprime les volumes. Le parcours de démarrage ci-dessus ne l'utilise pas.

## Contrôles exécutés

Le modèle Compose a été validé avec Docker Compose v5.8.1 en mode autonome. Les contrôles du modèle résolu ont vérifié les interfaces loopback, l'absence de port publié sur PostgreSQL, les volumes nommés, le profil explicite du collecteur, les redémarrages automatiques et les secrets attribués par service. Les images officielles Python, PostgreSQL, Node et Caddy sont épinglées par empreinte de manifeste. Le registre a retourné des variantes Linux AMD64 et ARM64 pour les quatre images. La résolution des dépendances Python a réussi pour les deux architectures.

L'intégration continue construit et démarre la pile complète sur x86 et ARM64. Sur la VM, en service depuis le 11 décembre, la persistance des volumes, le redémarrage forcé et la reprise sur une machine neuve ont été vérifiés ([recette](../reports/observatoire/recette.md)). Le test de charge archivé a utilisé l'API et PostgreSQL natifs sous Windows. [Mesure de 50 lectures](../reports/observatoire/api_charge.json)
