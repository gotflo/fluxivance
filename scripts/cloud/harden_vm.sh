#!/usr/bin/env bash
# Durcir la VM : SSH par clé pour le seul compte d'exploitation, services inutiles arrêtés, pare-feu au démarrage.
# À lancer avec sudo depuis la racine du dépôt ; provision_vm.sh le lance sur une machine neuve. Peut être relancé.
# Garder une session SSH ouverte pendant l'essai d'une nouvelle connexion.
set -euo pipefail
[[ ${EUID} -eq 0 ]] || { echo "Lancer avec sudo." >&2; exit 1; }
operator=${SUDO_USER:?Lancer avec sudo depuis le compte ordinaire, pas depuis root.}
here=$(cd "$(dirname "$0")" && pwd -P)
[[ -s $(getent passwd "$operator" | cut -d: -f6)/.ssh/authorized_keys ]] || { echo "Aucune clé SSH pour $operator." >&2; exit 1; }

# Le tunnel de l'opérateur utilise les redirections locales, seules permises.
cat >/etc/ssh/sshd_config.d/10-fluxivance.conf <<CONF
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
AllowUsers $operator
MaxAuthTries 3
LoginGraceTime 20
X11Forwarding no
AllowAgentForwarding no
AllowTcpForwarding local
CONF
sshd -t
systemctl reload ssh

# Partage de fichiers en réseau : rien ici ne s'en sert.
systemctl disable --now rpcbind.socket rpcbind.service 2>/dev/null || true

install -m 755 -o root -g root "$here/firewall.sh" /usr/local/sbin/fluxivance-firewall
cat >/etc/systemd/system/fluxivance-firewall.service <<'UNIT'
[Unit]
Description=Pare-feu Fluxivance (SSH, conteneurs, site public)
After=docker.service
Requires=docker.service
PartOf=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/local/sbin/fluxivance-firewall

[Install]
WantedBy=multi-user.target docker.service
UNIT
systemctl daemon-reload
systemctl enable fluxivance-firewall.service
systemctl restart fluxivance-firewall.service
echo "VM durcie. Ouvrir une nouvelle connexion SSH avant de fermer celle-ci."
