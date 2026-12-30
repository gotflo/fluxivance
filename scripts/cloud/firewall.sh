#!/usr/bin/env bash
# Règles de la VM qui complètent la liste de sécurité du fournisseur. Installé par harden_vm.sh et relancé à chaque
# démarrage, après Docker. Peut être relancé sans risque : les deux chaînes sont vidées puis remplies.
set -euo pipefail
public=$(ip route show default | awk '{print $5; exit}')
[[ -n $public ]] || { echo "Interface publique introuvable." >&2; exit 1; }
rule() { iptables -w 10 "$@"; }

# SSH : la clé est seule acceptée. Au-delà de 20 nouvelles connexions par minute, une adresse attend.
rule -N FLUXIVANCE-SSH 2>/dev/null || rule -F FLUXIVANCE-SSH
rule -A FLUXIVANCE-SSH -m hashlimit --hashlimit-name fluxivance-ssh --hashlimit-mode srcip \
  --hashlimit-above 20/minute --hashlimit-burst 20 -j DROP
rule -A FLUXIVANCE-SSH -j RETURN
rule -C INPUT -p tcp --dport 22 -m conntrack --ctstate NEW -j FLUXIVANCE-SSH 2>/dev/null ||
  rule -I INPUT 1 -p tcp --dport 22 -m conntrack --ctstate NEW -j FLUXIVANCE-SSH

# Conteneurs : Docker consulte DOCKER-USER avant ses propres règles.
rule -N FLUXIVANCE-WEB 2>/dev/null || rule -F FLUXIVANCE-WEB
# La machine se décrit à qui l'interroge sur cette adresse. Un conteneur n'en a pas besoin ; le port 53 y reste ouvert,
# c'est aussi le serveur de noms.
rule -A FLUXIVANCE-WEB ! -i "$public" -d 169.254.169.254 -p tcp --dport 80 -j REJECT --reject-with tcp-reset
# Site public : par adresse, 100 connexions ouvertes et 120 nouvelles par minute, après une réserve de 200.
rule -A FLUXIVANCE-WEB -i "$public" -p tcp --syn -m connlimit --connlimit-above 100 --connlimit-mask 32 \
  -j REJECT --reject-with tcp-reset
rule -A FLUXIVANCE-WEB -i "$public" -p tcp --syn -m hashlimit --hashlimit-name fluxivance-web --hashlimit-mode srcip \
  --hashlimit-above 120/minute --hashlimit-burst 200 -j DROP
rule -A FLUXIVANCE-WEB -j RETURN
rule -N DOCKER-USER 2>/dev/null || true
rule -C DOCKER-USER -j FLUXIVANCE-WEB 2>/dev/null || rule -I DOCKER-USER 1 -j FLUXIVANCE-WEB
echo "Pare-feu en place sur $public."
