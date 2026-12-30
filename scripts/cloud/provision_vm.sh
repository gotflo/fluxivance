#!/usr/bin/env bash
# Préparer une VM Ubuntu 24.04 neuve (Oracle Cloud Always Free ou équivalent) pour l'observatoire.
# À lancer une seule fois avec sudo, depuis la racine du dépôt cloné, par le compte d'exploitation.
# N'ouvre aucun port web : l'accès se fait par tunnel SSH tant que l'exposition publique n'est pas décidée.
set -euo pipefail
[[ ${EUID} -eq 0 ]] || { echo "Lancer avec sudo." >&2; exit 1; }
. /etc/os-release
[[ ${ID} == ubuntu ]] || { echo "Ubuntu 24.04 attendu." >&2; exit 1; }
operator=${SUDO_USER:?Lancer avec sudo depuis un compte ordinaire, pas depuis root.}
repo=$(pwd -P)
test -f "$repo/infra/compose.yaml" || { echo "Lancer depuis la racine du dépôt." >&2; exit 1; }

export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q --no-install-recommends docker.io docker-compose-v2 python3 git curl \
  unattended-upgrades ca-certificates
systemctl enable --now docker
usermod -aG docker "$operator"
# Correctifs de sécurité automatiques ; redémarrage éventuel à 4 h UTC, les conteneurs repartent seuls.
cat >/etc/apt/apt.conf.d/52fluxivance-upgrades <<'EOF'
Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-Time "04:00";
EOF
systemctl enable --now unattended-upgrades

# Swap de 2 Go : indispensable sur une forme à 1 Go de RAM, inoffensif ailleurs.
if ! swapon --show=NAME --noheadings | grep -qx /swapfile; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile >/dev/null
  swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >>/etc/fstab
fi
timedatectl set-timezone UTC

# Sauvegarde quotidienne de la base et des gzip bruts, conservée 14 jours sur le volume de la VM.
# install_copy.sh, plus bas, l'envoie ensuite hors de la VM : le fournisseur peut récupérer une VM gratuite.
backups=/var/backups/fluxivance
install -d -m 700 -o "$operator" -g "$operator" "$backups"
cat >/etc/systemd/system/fluxivance-backup.service <<EOF
[Unit]
Description=Sauvegarde Fluxivance (pg_dump + archive brute)
Requires=docker.service
After=docker.service
# Le fichier est écrit au démarrage du service (DEPLOIEMENT_GRATUIT.md) : rien ne tourne avant.
ConditionPathExists=/etc/default/fluxivance

[Service]
Type=oneshot
User=$operator
WorkingDirectory=$repo
# Nom du projet Compose en service (celui de la reprise après transfert), dans /etc/default/fluxivance.
Environment=COMPOSE_PROJECT_NAME=fluxivance-observatoire
EnvironmentFile=-/etc/default/fluxivance
ExecStart=/bin/bash -c 'set -euo pipefail; s=\$(date -u +%%Y%%m%%dT%%H%%MZ); \
  docker compose -f infra/compose.yaml exec -T --user postgres db pg_dump -U fluxivance_admin -Fc fluxivance >$backups/fluxivance-\$s.dump; \
  docker compose -f infra/compose.yaml --profile collecte run --rm --no-deps -T --entrypoint tar scheduler czf - -C /app/data archive >$backups/archive-\$s.tgz; \
  sha256sum $backups/*-\$s.* >$backups/SHA256SUMS-\$s; \
  find $backups -type f -mtime +14 -delete'
EOF
cat >/etc/systemd/system/fluxivance-backup.timer <<'EOF'
[Unit]
Description=Sauvegarde quotidienne Fluxivance

[Timer]
OnCalendar=*-*-* 03:17:00 UTC
Persistent=true

[Install]
WantedBy=timers.target
EOF

# Import horaire de la branche archive (collecte GitHub) et contrôle G1 de la base en service.
install -d -m 755 -o "$operator" -g "$operator" /var/lib/fluxivance
cat >/etc/systemd/system/fluxivance-archive.service <<EOF
[Unit]
Description=Import de la collecte en ligne et contrôle G1 Fluxivance
Requires=docker.service
After=docker.service network-online.target
Wants=network-online.target
ConditionPathExists=/etc/default/fluxivance

[Service]
Type=oneshot
User=$operator
WorkingDirectory=$repo
EnvironmentFile=/etc/default/fluxivance
ExecStart=/bin/bash $repo/scripts/cloud/archive_sync.sh
TimeoutStartSec=20min
EOF
cat >/etc/systemd/system/fluxivance-archive.timer <<'EOF'
[Unit]
Description=Import horaire de la collecte en ligne Fluxivance

[Timer]
OnCalendar=*-*-* *:57:00 UTC
Persistent=true

[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable --now fluxivance-backup.timer fluxivance-archive.timer
bash "$repo/scripts/cloud/install_copy.sh"
bash "$repo/scripts/cloud/harden_vm.sh"

echo "VM prête. Garder cette session, se reconnecter dans une autre (groupe docker), puis suivre infra/DEPLOIEMENT_GRATUIT.md à l'étape « Secrets »."
