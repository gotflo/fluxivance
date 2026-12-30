# Héberger toute la plateforme sur une VM gratuite

Ce guide met en ligne la plateforme sur une VM **Oracle Cloud Always Free**, l'option retenue le 7 décembre 2026 ([ADR 0003](../docs/decisions/0003-hebergement-prototype.md), [ADR 0007](../docs/decisions/0007-exploitation-sans-poste.md)). La VM fait tourner :

- PostgreSQL 16, l'API et le site, derrière Caddy ;
- le collecteur, toutes les 15 minutes, redémarré automatiquement par Docker ;
- le service de prévision, toutes les 5 minutes, quand le profil `prevision` est activé : émission, vérification, LightGBM en ombre ;
- chaque heure, l'import de la branche `archive` (collecte GitHub) puis la revue G1 de la base ;
- chaque nuit, une sauvegarde de la base et des captures brutes.

Une fois la bascule vérifiée, le poste Windows peut rester éteint.

**En service depuis le 11 décembre 2026** sur une VM Micro (`fluxivance-micro`, section « En attendant l'Ampere »), faute de capacité Ampere à Montréal. La boucle de création de la VM Ampere a tourné sur le poste jusqu'au 20 décembre, sans trouver de place (400 séries d'essais) ; elle est arrêtée. La relancer : `oracle_launch_task.ps1 install`. Recette : [reports/observatoire/recette.md](../reports/observatoire/recette.md).

> **Ce qui se fait à la main.** Créer le compte, saisir la carte de vérification, choisir la région d'origine, et autoriser l'accès à la VM : par la console, ou par une clé d'API de son profil si la capacité manque (section « Capacité Ampere épuisée »). Le reste se fait depuis le poste, par SSH.

## 1. Créer le compte et la VM (environ 20 minutes)

### Clé SSH, sur le poste

```powershell
ssh-keygen -t ed25519 -f "$HOME\.ssh\fluxivance_oracle" -C fluxivance-vm
Get-Content "$HOME\.ssh\fluxivance_oracle.pub" | Set-Clipboard
```

Appuyer deux fois sur Entrée à la question de la phrase de passe : le déploiement se fait par des commandes non interactives. La clé privée ne quitte pas le poste. La seconde commande copie la clé **publique** dans le presse-papiers.

### Compte Oracle Cloud

1. S'inscrire sur https://signup.cloud.oracle.com. **La région d'origine est définitive**, et les ressources gratuites n'existent que dans celle-ci : choisir Toronto (`ca-toronto-1`) ou Montréal (`ca-montreal-1`).
2. La carte sert à la vérification d'identité. Rester en offre gratuite : ne pas passer le compte en paiement à l'usage, qui est une décision de dépense.

### VM

Console Oracle, **Compute**, **Instances**, **Create instance** :

| Réglage | Valeur |
| --- | --- |
| Nom | `fluxivance` |
| Image | Canonical Ubuntu 24.04 (pas la variante Minimal) |
| Forme | Ampere `VM.Standard.A1.Flex`, 2 OCPU et 12 Go de mémoire |
| Réseau | « Select existing », réseau `fluxivance-vcn` et son sous-réseau public, adresse IPv4 publique attribuée |
| Clés SSH | « Paste public keys », puis coller le presse-papiers |
| Volume de démarrage | 50 Go |

Créer le réseau **avant** l'instance : Networking, Virtual cloud networks, Actions, « Start VCN Wizard », « Create VCN with Internet Connectivity », nom `fluxivance-vcn`. Créé depuis le formulaire de l'instance, le réseau ne permet pas d'attribuer l'adresse IPv4 publique (option grisée).

### Capacité Ampere épuisée : relance automatique

L'erreur « Out of capacity for shape VM.Standard.A1.Flex » signifie qu'Oracle n'a plus de machine Ampere gratuite dans la région d'origine à cet instant (Montréal n'a qu'un domaine de disponibilité). Changer de région n'y échappe pas : les ressources gratuites n'existent que dans la région d'origine, qui ne se change pas, et Oracle n'autorise qu'un compte gratuit par personne.

`scripts/cloud/oracle_launch_retry.py` retente alors la création :

- un essai toutes les 10 minutes environ (plus au plus une minute au hasard), en alternant 2 OCPU et 12 Go puis 1 OCPU et 6 Go ; chaque essai est un seul appel, sans relance interne du SDK, car Oracle refuse (429) deux créations à une minute d'écart ;
- jamais de doublon : avant chaque série, il vérifie qu'aucune instance active ne s'appelle `fluxivance` ;
- uniquement des tailles de l'offre gratuite, ramenée en 2026 à 2 OCPU et 12 Go Ampere pour tout le compte ([ADR 0003](../docs/decisions/0003-hebergement-prototype.md)) ; rythme triplé si Oracle limite le débit (erreur 429) ; une coupure du réseau du poste ou une panne passagère d'Oracle ne l'arrête pas ; toute autre erreur l'arrête ;
- une seule boucle à la fois (verrou `data/local/oracle_launch.lock`) ; une fois la VM enregistrée, le script ne fait plus rien ;
- journal dans `data/local/oracle_launch.log`, adresse IP et état final dans `data/local/oracle_vm.json` (non suivis).

Prérequis, une seule fois :

1. Une clé d'API dans le profil Oracle : « Tokens and keys », « Add API key », « Paste a public key », avec une clé RSA générée sur le poste. L'aperçu de configuration affiché ensuite donne `~/.oci/config` ; y pointer `key_file` vers la clé privée, lisible par le seul compte Windows.
2. Le SDK Oracle, dans un environnement séparé : ce n'est pas une dépendance du produit.

```powershell
python -m venv data\local\oci-venv
```

```powershell
data\local\oci-venv\Scripts\python.exe -m pip install oci
```

Essai à blanc (lecture seule) :

```powershell
data\local\oci-venv\Scripts\python.exe -m scripts.cloud.oracle_launch_retry --dry-run
```

Lancement par une tâche Windows, qui relance la boucle à l'ouverture de session et toutes les 15 minutes si elle s'est arrêtée (sans fenêtre, sans limite de durée) :

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\cloud\oracle_launch_task.ps1 install
```

Suivi (état de la tâche, processus, dernières lignes du journal) :

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\cloud\oracle_launch_task.ps1 status
```

Arrêt : retirer la tâche, puis arrêter la boucle en cours.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\cloud\oracle_launch_task.ps1 remove
```

```powershell
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | Where-Object CommandLine -like '*oracle_launch_retry*' | ForEach-Object { Stop-Process -Id $_.ProcessId }
```

Le poste doit rester allumé pendant l'attente ; après un redémarrage, la tâche reprend la boucle à l'ouverture de session. Une fois la VM créée, retirer la tâche ; la clé d'API peut être supprimée de la console, la garder permet de recréer la VM de la même façon si Oracle la récupère (supprimer alors `data/local/oracle_vm.json`).

### En attendant l'Ampere : VM Micro

`VM.Standard.E2.1.Micro` est elle aussi toujours gratuite (deux instances par compte), avec un processeur x86 et 1 Go de mémoire, prise sur un autre stock que l'Ampere. Le même script la crée avec `--micro` : nom `fluxivance-micro`, verrou, journal et état distincts (`data/local/oracle_launch_micro.*`, `data/local/oracle_vm_micro.json`), si bien que la boucle Ampere continue sans la voir.

```powershell
data\local\oci-venv\Scripts\python.exe -m scripts.cloud.oracle_launch_retry --micro
```

La plateforme s'y déploie comme ci-dessous ; le swap de 2 Go de `provision_vm.sh` y devient indispensable, et la construction des images y prend plusieurs minutes. Les images du projet sont construites et démarrées par la CI sur ARM64 comme sur x86. Les deux VM et leurs disques de 50 Go restent dans l'offre gratuite (200 Go de stockage par compte). Quand l'Ampere arrive, la plateforme devra y passer depuis la Micro : la section 4 décrit le transfert depuis le poste, son équivalent depuis une VM reste à écrire et à vérifier.

Ne rien ouvrir d'autre que le port 22 (réglage par défaut). Quand l'instance est en état **Running**, transmettre son **adresse IPv4 publique**. Rien d'autre n'est nécessaire.

## 2. Préparer la VM

Depuis le poste :

```powershell
ssh -i "$HOME\.ssh\fluxivance_oracle" ubuntu@<IP>
```

Sur la VM :

```sh
git clone https://github.com/gotflo/fluxivance.git fluxivance && cd fluxivance
sudo bash scripts/cloud/provision_vm.sh
exit   # se reconnecter pour appartenir au groupe docker
```

Le script installe Docker et Compose depuis Ubuntu, active les correctifs de sécurité automatiques (redémarrage éventuel à 4 h UTC), ajoute 2 Go de swap et règle l'horloge en UTC. Il installe trois minuteries systemd qui restent inactives tant que `/etc/default/fluxivance` n'existe pas (étape 4) :

- `fluxivance-backup.timer` : chaque nuit à 3 h 17 UTC, `pg_dump` et archive brute dans `/var/backups/fluxivance`, conservés 14 jours ;
- `fluxivance-archive.timer` : chaque heure à la minute 57, `scripts/cloud/archive_sync.sh` ;
- `fluxivance-copie.timer` : chaque nuit à 3 h 47 UTC, copie hors de la VM, une fois son lien installé (étape 5).

## 3. Secrets

```sh
cd fluxivance
python3 infra/generate_secrets.py
docker compose -f infra/compose.yaml config --quiet
```

Les secrets restent dans `data/compose-secrets/` sur la VM, hors Git.

## 4. Transférer l'archive du poste et basculer le collecteur

La base du poste porte tout l'historique de la collecte. Elle passe sur la VM par un lot vérifié : dump, captures gzip et reçu. La collecte du poste est mise en pause **avant** l'export, pour que le lot soit complet. La collecte GitHub continue pendant la bascule, et ses captures entreront ensuite par l'import horaire.

Sur le poste, depuis la racine :

```powershell
powershell -NoProfile -File scripts/local_archive.ps1 pause-collection
.\.venv\Scripts\python.exe -m scripts.check_archive_restore --out reports/observatoire
```

Le second script produit `data/local/restore_checks/<horodatage>/` (dump et gzip) et son rapport `restauration_<horodatage>.json`. Créer le reçu, conservé à part, puis copier le lot :

```powershell
.\.venv\Scripts\python.exe -m scripts.cloud.verify_bundle --bundle data/local/restore_checks/<horodatage> --manifest reports/observatoire/restauration_<horodatage>.json --write-receipt data/local/recu.json
tar -cf data/local/lot.tar -C data/local/restore_checks/<horodatage> .
scp -i "$HOME\.ssh\fluxivance_oracle" data/local/lot.tar ubuntu@<IP>:lot.tar
ssh -i "$HOME\.ssh\fluxivance_oracle" ubuntu@<IP> "mkdir -p transfert/bundle && tar -xf lot.tar -C transfert/bundle && rm lot.tar"
Remove-Item data/local/lot.tar
scp -i "$HOME\.ssh\fluxivance_oracle" reports/observatoire/restauration_<horodatage>.json ubuntu@<IP>:transfert/manifest.json
scp -i "$HOME\.ssh\fluxivance_oracle" data/local/recu.json ubuntu@<IP>:transfert/receipt.json
```

Sur la VM, `bash scripts/cloud/restore_compose.sh ~/transfert` restaure dans un projet Compose neuf (`fluxivance-reprise-...`, nom affiché). Le script compare le dump, les gzip et le reçu, puis renomme la base candidate. Toute la plateforme tourne ensuite **sous ce nom de projet**, qui porte les volumes restaurés :

```sh
P=<projet-de-reprise>
echo "COMPOSE_PROJECT_NAME=$P" | sudo tee /etc/default/fluxivance
export COMPOSE_PROJECT_NAME=$P
docker compose -f infra/compose.yaml up -d --build
docker compose -f infra/compose.yaml --profile collecte up -d scheduler
docker compose -f infra/compose.yaml logs --tail 20 scheduler
docker compose -f infra/compose.yaml --profile prevision up -d --build forecaster
sudo systemctl start fluxivance-archive.service
journalctl -u fluxivance-archive.service -n 30 --no-pager
bash scripts/cloud/check_stack.sh
sudo systemctl start fluxivance-backup.service && ls -l /var/backups/fluxivance
```

`fluxivance-archive.service` importe la branche `archive` : les captures déjà importées par le poste sont reconnues par leur empreinte et ignorées. `check_stack.sh` vérifie le site, l'API derrière Caddy, la migration et la relecture d'une sauvegarde. Le premier lot de la VM, sa provenance et ses révisions sont à consigner dans `reports/observatoire/recette.md`.

Le poste reste en pause : il peut être éteint. Sa tâche Windows respecte la pause, mais elle ouvre brièvement une fenêtre noire toutes les 15 minutes : la désactiver avec `Disable-ScheduledTask Fluxivance-Collecte-Saguenay`, et la réactiver avec `Enable-ScheduledTask` avant de reprendre la collecte sur le poste.

## 5. Suivre la VM

```sh
export COMPOSE_PROJECT_NAME=$(sed -n 's/^COMPOSE_PROJECT_NAME=//p' /etc/default/fluxivance)
systemctl list-timers 'fluxivance-*'
docker compose -f infra/compose.yaml ps
docker compose -f infra/compose.yaml logs --tail 20 scheduler
docker compose -f infra/compose.yaml --profile collecte run --rm --no-deps -T --entrypoint cat scheduler /app/data/local/controle/ETAT.md
```

La dernière commande affiche la revue G1 de la base en service, mise à jour chaque heure (historique dans `controle/historique.jsonl`, sur le même volume). Le site se consulte depuis le poste par un tunnel : `ssh -i "$HOME\.ssh\fluxivance_oracle" -L 8180:127.0.0.1:8180 ubuntu@<IP>`, puis http://127.0.0.1:8180.

### Copier les sauvegardes hors de la VM

Les sauvegardes de nuit restent sur la VM : si elle disparaît, elles disparaissent avec elle. Une prévision scellée ne se refait pas après coup. Deux copies les protègent.

**Chaque nuit, poste éteint.** `fluxivance-copie.timer` envoie à 3 h 47 UTC la dernière sauvegarde dans un espace de stockage privé d'Oracle (`fluxivance-sauvegardes`, dans les 20 Go toujours gratuits du compte). Les captures ne changent jamais : chacune part une seule fois. Rien ne peut être remplacé ni supprimé pendant 30 jours, même depuis la VM, qui n'a qu'un lien d'écriture. Mise en place, depuis le poste puis sur la VM :

```powershell
data\local\oci-venv\Scripts\python.exe -m scripts.cloud.oracle_bucket ecriture --out data/local/copie.url
scp -i "$HOME\.ssh\fluxivance_oracle" data/local/copie.url ubuntu@<IP>:copie.url
Remove-Item data/local/copie.url
```

```sh
sudo bash scripts/cloud/install_copy.sh   # déjà fait par provision_vm.sh sur une VM neuve
sudo install -m 600 -o "$USER" -g "$USER" ~/copie.url /etc/fluxivance/copie.url && rm ~/copie.url
sudo systemctl start fluxivance-copie.service && cat /var/lib/fluxivance/copie.json
```

Le lien vaut un mot de passe : il ne s'affiche jamais et ne va ni dans Git ni dans un message. Il expire au bout de deux ans. `check_stack.sh` échoue si la dernière copie a plus de 26 heures. La base grossit d'environ 0,45 Mo par jour et chaque nuit en garde une copie entière : à ce rythme, les 20 Go gratuits seraient atteints vers l'automne 2027. Supprimer d'ici là les plus anciennes depuis la console.

**À la demande, sur le poste.** PostgreSQL local démarré (`scripts/local_archive.ps1 start` le démarre sans relancer la collecte en pause) :

```powershell
.\.venv\Scripts\python.exe -m scripts.cloud.fetch_backup
```

Le script rapatrie la dernière sauvegarde complète, compare les empreintes calculées sur la VM, restaure la base dans une base jetable, relit chaque capture et écrit `data/local/copies_vm/<horodatage>/`. Il garde les 7 dernières copies (`--keep`) et ne refait pas une copie déjà présente. `--now` lance d'abord une sauvegarde sur la VM.

Si la VM a disparu, partir de l'espace de stockage, avec un lien de lecture d'un jour :

```powershell
data\local\oci-venv\Scripts\python.exe -m scripts.cloud.oracle_bucket lecture --out data/local/lecture.url
.\.venv\Scripts\python.exe -m scripts.cloud.fetch_backup --link data/local/lecture.url
Remove-Item data/local/lecture.url
```

Dans les deux cas, la copie est un lot de reprise complet. Pour remonter la plateforme sur une VM neuve, suivre les étapes 1 à 3, puis envoyer le lot et reprendre l'étape 4 à partir de `restore_compose.sh`. Le lot part en un seul fichier : 41 secondes, contre près de 14 minutes pour les mêmes 2 307 fichiers envoyés un par un.

```powershell
tar -cf data/local/lot.tar -C data/local/copies_vm/<horodatage> .
scp -i "$HOME\.ssh\fluxivance_oracle" data/local/lot.tar ubuntu@<IP>:lot.tar
ssh -i "$HOME\.ssh\fluxivance_oracle" ubuntu@<IP> "mkdir -p transfert && tar -xf lot.tar -C transfert && rm lot.tar"
Remove-Item data/local/lot.tar
```

Le paquet LightGBM n'est pas dans la sauvegarde : le recopier depuis le poste (étape 6). Refaire aussi le lien de la copie de nuit pour la nouvelle VM (plus haut dans cette étape).

**Durée mesurée le 23 décembre 2026 : 30 min 32 s** de la demande de VM à la recette réussie, dont près de 14 minutes d'envoi fichier par fichier, corrigé depuis ([détail](../reports/observatoire/recette.md)). Objectif : 4 heures.

## 6. Mettre à jour le code

```sh
cd ~/fluxivance && git pull --ff-only
docker compose -f infra/compose.yaml --profile collecte --profile prevision up -d --build
bash scripts/cloud/check_stack.sh
```

Si le site est ouvert au public, la deuxième commande devient `docker compose -f infra/compose.yaml -f infra/compose.public.yaml --profile collecte --profile prevision up -d --build` (étape 7).

Ne déployer qu'un commit dont la CI est au vert.

### Copier un paquet de modèles

Une fois par semaine environ, `scripts/reapprendre.ps1` apprend sur le poste et fait cette copie ([ml/classical](../ml/classical/README.md)). La première fois, créer `data/models/lightgbm` avant de démarrer `forecaster`, sinon Docker crée le dossier au nom de root. La copie passe par un nom provisoire, pour que le service ne lise jamais un paquet incomplet :

```powershell
scp -i "$HOME\.ssh\fluxivance_oracle" -r data/models/lightgbm/<version> ubuntu@<IP>:paquet
ssh -i "$HOME\.ssh\fluxivance_oracle" ubuntu@<IP> "mkdir -p fluxivance/data/models/lightgbm && mv paquet fluxivance/data/models/lightgbm/<version>"
```

Au passage suivant, `docker compose -f infra/compose.yaml --profile prevision logs --tail 1 forecaster` donne la version utilisée. Un fichier altéré pendant la copie est refusé par son empreinte.

## 7. Exposer le site sur Internet (décision distincte)

Uniquement après une décision explicite (ADR 0003, point 4). Le service `web` passe en HTTPS automatique. L'administration, la documentation interactive de l'API et PostgreSQL ne sont jamais publiés. L'opérateur garde son accès par le tunnel SSH, à la même adresse.

1. Choisir l'adresse. `<IP-avec-tirets>.sslip.io` est gratuit et sans inscription, mais montre l'adresse IP de la VM. Un nom de domaine se retient mieux : créer chez son vendeur un enregistrement `A` vers l'IP de la VM. Le choisir avant d'annoncer le site, car les liens déjà partagés ne suivent pas un changement d'adresse.
2. Console Oracle : ajouter à la liste de sécurité du sous-réseau deux règles d'entrée TCP, 80 et 443.
3. Sur la VM. Docker publie lui-même les deux ports ; `scripts/cloud/firewall.sh`, posé par `harden_vm.sh`, limite ensuite les connexions de chaque adresse :

```sh
sudo bash scripts/cloud/harden_vm.sh
echo 'FLUXIVANCE_PUBLIC_HOST=<adresse>' | sudo tee -a /etc/default/fluxivance
set -a; . /etc/default/fluxivance; set +a
docker compose -f infra/compose.yaml -f infra/compose.public.yaml up -d --build web
```

4. Depuis une autre machine, contrôler ce qui est ouvert et ce qui ne l'est pas :

```sh
bash scripts/cloud/check_public.sh https://<adresse>
```

Une fois le site ouvert, ajouter `-f infra/compose.public.yaml` à la commande `up` de l'étape 6, sinon la mise à jour referme le site. Pour le refermer exprès : `docker compose -f infra/compose.yaml up -d --build web`, puis retirer les deux règles d'entrée.

Le site porte ses avertissements dans le pied de page et la page « À propos ». Il demande aux moteurs de recherche de ne pas l'indexer (`X-Robots-Tag` et la balise `robots`) ; les liens partagés gardent leur image. Pour apparaître dans les recherches, retirer ces deux mentions.

### Ce que fait `harden_vm.sh`

| Protection | Réglage |
| --- | --- |
| SSH | Clé seulement, pour le seul compte d'exploitation. Trois essais par connexion, vingt nouvelles connexions par minute et par adresse. |
| Connexions au site | Cent ouvertes à la fois par adresse. Réserve de deux cents nouvelles, puis cent vingt par minute. |
| Conteneurs | Ils ne peuvent pas interroger l'adresse où la machine se décrit (169.254.169.254, port 80). |
| Services inutiles | Le partage de fichiers en réseau (`rpcbind`) est arrêté. |

Le script se relance sans risque et le pare-feu revient à chaque démarrage. Avant de fermer la session, ouvrir une deuxième connexion SSH pour vérifier que l'accès tient.

## Limites connues

- **Récupération des VM inactives.** Oracle peut récupérer une instance Always Free jugée inactive sur 7 jours (CPU au 95ᵉ centile sous 20 %, réseau sous 20 %, mémoire sous 20 % pour A1). La plateforme seule est légère : le risque est réel. Parades : la branche `archive`, copie publique indépendante des captures GitHub, à partir de laquelle le workflow `controle` reconstruit une base ; les sauvegardes quotidiennes ; la procédure de reprise ci-dessus. Les sauvegardes partent chaque nuit vers un espace de stockage privé et se copient aussi sur le poste (étape 5). Cet espace appartient au même compte Oracle : seule la copie du poste survivrait à la fermeture du compte. L'agent et les modèles, quand ils tourneront sur la VM, occuperont durablement de la mémoire.
- **Deux collecteurs.** La VM et GitHub collectent chacun de leur côté ; la base de la VM réunit les deux par l'import horaire. Plus la collecte GitHub est régulière (déclenchement externe, [guide](COLLECTE_EN_LIGNE.md#déclenchement-fiable)), plus la copie publique est complète.
- **Limite de lectures.** Chaque visiteur a droit à 600 lectures par minute ([détail](README.md#limite-de-lectures-par-visiteur)). Les personnes qui partagent une même connexion Internet partagent aussi ce compte. Les gros calculs passent un par un, quel que soit le nombre de visiteurs. Une attaque menée depuis beaucoup d'adresses pourrait quand même ralentir ou couper le site : la machine est petite et aucun service de protection n'est placé devant elle. La collecte de GitHub continuerait de son côté.
- **Vérifié et non vérifié.** La CI construit et démarre la plateforme sur x86 et ARM64 à chaque poussée : migrations, rôles, API derrière le site, redémarrage, sauvegarde, import de la branche et contrôle G1 sur une base vide (`scripts/cloud/check_stack.sh`). `provision_vm.sh`, `restore_compose.sh` et les minuteries systemd ont servi le 11 décembre puis lors de la reprise chronométrée du 23 décembre, sur deux VM Micro. Le profil public est essayé par la CI avec un certificat local (`scripts/cloud/check_public.sh`) ; le vrai certificat a été obtenu à l'ouverture, le 30 décembre.
