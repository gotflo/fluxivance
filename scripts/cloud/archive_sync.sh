#!/usr/bin/env bash
# Synchronisation horaire de la VM avec la branche archive (collecte GitHub), puis contrôle G1.
#
# 1. Met à jour une copie en lecture seule de la branche archive du dépôt public (aucun jeton).
# 2. L'importe dans la base en service avec le rôle du collecteur (scripts/import_online_archive.py) :
#    chaque ligne du manifeste n'entre qu'une fois, avec les mêmes contrôles que le worker.
# 3. Écrit la revue G1 de la base dans le volume de données : data/local/controle/ETAT.md.
#
# Lancé par fluxivance-archive.timer (scripts/cloud/provision_vm.sh), depuis la racine du dépôt.
# Le projet Compose en service vient de COMPOSE_PROJECT_NAME (/etc/default/fluxivance).
# FLUXIVANCE_ARCHIVE_CLONE peut désigner un répertoire ordinaire sans Git : il est alors lu tel quel.
set -uo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd -P)
clone=${FLUXIVANCE_ARCHIVE_CLONE:-/var/lib/fluxivance/archive}
cd "$repo"

if [[ -d $clone/.git ]]; then
  if ! git -C "$clone" fetch --quiet --depth 1 origin archive \
      || ! git -C "$clone" reset --quiet --hard FETCH_HEAD; then
    # Copie précédente conservée : l'import ne reprend que ce qu'il n'a pas encore vu.
    echo "Branche archive injoignable : import de la copie précédente." >&2
  fi
elif [[ ! -e $clone ]]; then
  git clone --quiet --depth 1 --single-branch --branch archive "$(git remote get-url origin)" "$clone" || {
    echo "Clonage de la branche archive impossible." >&2
    exit 2
  }
fi
[[ -d $clone/manifest ]] || { echo "Aucun manifeste dans $clone." >&2; exit 2; }

dc=(docker compose -f infra/compose.yaml --profile collecte)
"${dc[@]}" run --rm --no-deps -T -v "$clone:/archive:ro" scheduler import-archive
code=$?
version=$(git rev-parse HEAD 2>/dev/null || true)
"${dc[@]}" run --rm --no-deps -T -e "FLUXIVANCE_IMPORT_CODE=$code" -e "FLUXIVANCE_CODE_VERSION=$version" \
  scheduler controle
control=$?
# 0 : tout est intégré ; 1 : lignes reprises au prochain passage. Au-delà, l'échec est signalé.
if (( code > 1 || control != 0 )); then
  exit 1
fi
