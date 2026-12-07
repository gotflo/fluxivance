# Héberger le prototype et la collecte sur une VM gratuite

Ce guide met en ligne l’observatoire (PostgreSQL 16, API, site, collecteur) sur une VM **Oracle Cloud Always Free**, l’option retenue par l’[ADR 0003](../docs/decisions/0003-hebergement-prototype.md). Il réutilise sans modification le modèle Compose et la procédure de transfert vérifiée de l’archive.

> **Ce que seul le titulaire du compte peut faire.** Créer le compte, saisir la carte de vérification, choisir la région d’origine, créer la VM et la clé SSH. Aucun outil du dépôt ne le fait à sa place.

## 1. Créer le compte et la VM (console Oracle)

1. S’inscrire à Oracle Cloud Free Tier. **La région d’origine est définitive** et les ressources gratuites n’existent que dans celle-ci : choisir une région canadienne (Toronto `ca-toronto-1` ou Montréal `ca-montreal-1`) si elle est proposée.
2. Créer une instance : image **Ubuntu 24.04**, forme **VM.Standard.A1.Flex** (Ampere, ARM) avec 1 OCPU et 6 Go, ou 2 OCPU et 12 Go, disque de démarrage de 50 Go. En cas d’erreur « Out of host capacity », réessayer plus tard ou se replier sur **VM.Standard.E2.1.Micro** (1 Go de RAM : le swap de 2 Go créé à l’étape 2 devient indispensable).
3. Générer ou importer une clé SSH, puis noter l’adresse IP publique. Ne rien ouvrir d’autre que le port 22 pour l’instant.

Toutes les images du projet existent en `linux/arm64` et `linux/amd64` (vérifié sur le registre le 6 décembre 2026).

## 2. Préparer la VM

```sh
ssh ubuntu@<IP>
git clone <url-du-dépôt> fluxivance && cd fluxivance
sudo bash scripts/cloud/provision_vm.sh
exit   # se reconnecter pour appartenir au groupe docker
```

Le script installe Docker et Compose depuis Ubuntu, active les correctifs de sécurité automatiques, ajoute 2 Go de swap, règle l’horloge en UTC et programme une sauvegarde quotidienne (`pg_dump` + gzip bruts, 14 jours) dans `/var/backups/fluxivance`.

## 3. Secrets

```sh
cd fluxivance
python3 infra/generate_secrets.py
docker compose -f infra/compose.yaml config --quiet
```

Les secrets restent dans `data/compose-secrets/` sur la VM (hors Git). À ce stade, le collecteur Windows reste le seul producteur.

## 4. Transférer l’archive et basculer le collecteur

Un seul producteur à la fois (ADR 0001) : la bascule coupe la collecte du poste **avant** d’activer celle de la VM.

Sur le poste Windows, depuis la racine :

```powershell
powershell -NoProfile -File scripts/local_archive.ps1 pause-collection
.\.venv\Scripts\python.exe scripts/check_archive_restore.py --out reports/observatoire
```

Le second script produit `data/local/restore_checks/<horodatage>/` (dump + gzip) et son rapport `restauration_<horodatage>.json`. Créer le reçu, conservé à part, puis copier le lot :

```powershell
.\.venv\Scripts\python.exe -m scripts.cloud.verify_bundle --bundle data/local/restore_checks/<horodatage> --manifest reports/observatoire/restauration_<horodatage>.json --write-receipt data/local/recu.json
scp -r data/local/restore_checks/<horodatage> ubuntu@<IP>:transfert/bundle
scp reports/observatoire/restauration_<horodatage>.json ubuntu@<IP>:transfert/manifest.json
scp data/local/recu.json ubuntu@<IP>:transfert/receipt.json
```

Sur la VM : `bash scripts/cloud/restore_compose.sh ~/transfert` restaure dans un projet Compose neuf (`fluxivance-reprise-…`, nom affiché), compare le dump, les gzip et le reçu, puis renomme la base candidate. Tout le service tourne ensuite **sous ce nom de projet**, qui porte les volumes restaurés. Vérifier la dernière ligne du journal (`next_attempt_at`), puis démarrer le site et la collecte :

```sh
P=<projet-de-reprise>
docker compose -p "$P" -f infra/compose.yaml up -d --build
docker compose -p "$P" -f infra/compose.yaml --profile collecte up -d scheduler
docker compose -p "$P" -f infra/compose.yaml logs --tail 20 scheduler
```

Le site répond sur la VM en `127.0.0.1:8180`. Depuis le poste : `ssh -L 8180:127.0.0.1:8180 ubuntu@<IP>`, puis ouvrir `http://127.0.0.1:8180`. Garder le poste en pause tant que la VM collecte. Le premier lot distant, sa provenance et ses révisions sont à consigner dans `reports/observatoire/recette.md`. Indiquer ce projet à la sauvegarde quotidienne : `echo "COMPOSE_PROJECT_NAME=$P" | sudo tee /etc/default/fluxivance`, puis tester avec `sudo systemctl start fluxivance-backup && ls -l /var/backups/fluxivance`.

## 5. Exposer le prototype sur Internet (décision distincte)

Uniquement après accord explicite (ADR 0003, point 4). Le service `web` passe en HTTPS automatique ; l’API, l’administration et PostgreSQL ne sont jamais publiés.

1. Console Oracle : ajouter à la liste de sécurité du sous-réseau deux règles d’entrée TCP 80 et 443.
2. Sur la VM (les images Ubuntu d’Oracle filtrent aussi avec iptables) :

```sh
sudo iptables -I INPUT 5 -p tcp -m state --state NEW -m multiport --dports 80,443 -j ACCEPT
sudo netfilter-persistent save
FLUXIVANCE_PUBLIC_HOST=<IP-avec-tirets>.sslip.io docker compose -p "$P" -f infra/compose.yaml -f infra/compose.public.yaml up -d web
```

`sslip.io` fournit un nom DNS gratuit dérivé de l’adresse IP, sans inscription ; un domaine personnel peut le remplacer. Le site porte la mention « prototype expérimental », n’est pas indexé (`X-Robots-Tag`) et ne revendique aucune affiliation.

## Limites connues

- **Récupération des VM inactives.** Oracle peut récupérer une instance Always Free jugée inactive sur 7 jours (CPU au 95ᵉ centile < 20 %, réseau < 20 %, mémoire < 20 % pour A1). Le collecteur est léger : le risque est réel. Parade : sauvegardes quotidiennes copiées hors de la VM et procédure de reprise ci-dessus. Le passage du compte en paiement à l’usage est une décision de dépense, hors de ce guide.
- **Limitation de débit.** Derrière Caddy, l’API voit une seule adresse cliente : la limite de 600 lectures/minute devient globale. C’est suffisant pour un prototype.
- **Non exécuté ici.** Le poste de développement n’a pas de moteur Docker : construction des images, démarrage, sauvegarde et HTTPS restent à vérifier sur la VM (la CI construit les images à chaque poussée).
