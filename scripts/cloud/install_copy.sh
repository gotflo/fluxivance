#!/usr/bin/env bash
# Installer la minuterie de copie hors de la VM. Avec sudo, depuis la racine du dépôt ; relançable sans risque.
# Rien ne part tant que /etc/fluxivance/copie.url (lien d'écriture) n'existe pas.
set -euo pipefail
[[ ${EUID} -eq 0 ]] || { echo "Lancer avec sudo." >&2; exit 1; }
operator=${SUDO_USER:?Lancer avec sudo depuis le compte de la VM, pas depuis root.}
repo=$(pwd -P)
test -f "$repo/scripts/cloud/offsite_copy.py" || { echo "Lancer depuis la racine du dépôt." >&2; exit 1; }
install -d -m 700 -o "$operator" -g "$operator" /etc/fluxivance
install -d -m 755 -o "$operator" -g "$operator" /var/lib/fluxivance
cat >/etc/systemd/system/fluxivance-copie.service <<UNIT
[Unit]
Description=Copie des sauvegardes Fluxivance hors de la VM
After=fluxivance-backup.service network-online.target
Wants=network-online.target
ConditionPathExists=/etc/fluxivance/copie.url

[Service]
Type=oneshot
User=$operator
WorkingDirectory=$repo
ExecStart=/usr/bin/python3 -m scripts.cloud.offsite_copy
TimeoutStartSec=1h
UNIT
cat >/etc/systemd/system/fluxivance-copie.timer <<'UNIT'
[Unit]
Description=Copie quotidienne des sauvegardes Fluxivance hors de la VM

[Timer]
OnCalendar=*-*-* 03:47:00 UTC
Persistent=true

[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now fluxivance-copie.timer
echo "Minuterie de copie installée."
