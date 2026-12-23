#!/usr/bin/env bash
# Recette de la plateforme Compose en service, sans appel aux sources :
# site et API derrière Caddy, migration attendue, dernier passage du service de prévision s'il est démarré,
# sauvegarde de la base et de l'archive brute.
# Lancé par la CI (images amd64 et arm64) et sur la VM après chaque déploiement, depuis la racine
# du dépôt. Le projet Compose vient de COMPOSE_PROJECT_NAME ; FLUXIVANCE_EXPECT_HEALTH fixe
# l'état attendu de /api/v1/health (no_data sur une base vide, ok sur la VM en collecte).
set -euo pipefail
cd "$(dirname "$0")/../.."
dc=(docker compose -f infra/compose.yaml)
site=${FLUXIVANCE_CHECK_URL:-http://127.0.0.1:8180}
expected=${FLUXIVANCE_EXPECT_HEALTH:-}
target=$(sed -n 's/^TARGET = "\(.*\)"$/\1/p' infra/entrypoint.py)
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT

for _ in $(seq 1 80); do
  curl -fsS -o "$scratch/health.json" "$site/api/v1/health" 2>/dev/null && break
  sleep 3
done
[[ -s $scratch/health.json ]] || { echo "L'API ne répond pas derrière le site." >&2; exit 1; }
status=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$scratch/health.json")
echo "Santé de l'archive : $status"
if [[ -n $expected && $status != "$expected" ]]; then
  echo "État attendu : $expected." >&2
  exit 1
fi

curl -fsS -o "$scratch/index.html" "$site/"
grep -q '<div id="root"></div>' "$scratch/index.html" || { echo "Page d'accueil inattendue." >&2; exit 1; }
curl -fsS -o "$scratch/route.html" "$site/verifier"
cmp -s "$scratch/index.html" "$scratch/route.html" || { echo "Route du site non servie par l'application." >&2; exit 1; }
script=$(grep -o '/assets/[^"]*\.js' "$scratch/index.html" | head -1)
curl -fsS -o /dev/null -D "$scratch/script.headers" -H 'Accept-Encoding: gzip' "$site$script"
grep -qi '^content-encoding: gzip' "$scratch/script.headers" || { echo "Site servi sans compression." >&2; exit 1; }
echo "Site servi, compressé."

version=$("${dc[@]}" exec -T --user postgres db psql -X -qtA -U fluxivance_admin -d fluxivance \
  -c 'SELECT version_num FROM alembic_version')
[[ $version == "$target" ]] || { echo "Migration $version, attendue $target." >&2; exit 1; }
echo "Migration : $version."

# Service de prévision, s'il est démarré : son dernier passage doit dater de moins de 30 minutes et avoir abouti.
# Un modèle en ombre indisponible est signalé sans faire échouer la recette : les modèles simples et la vérification
# n'en dépendent pas.
if [[ -n $("${dc[@]}" --profile prevision ps -q forecaster) ]]; then
  for _ in $(seq 1 40); do
    "${dc[@]}" --profile prevision logs --no-color --no-log-prefix --tail 50 forecaster >"$scratch/forecaster.log" 2>&1
    passage=0
    python3 - "$scratch/forecaster.log" <<'PY' || passage=$?
import json
import sys
from datetime import datetime, timedelta, timezone

# Les avertissements du planificateur sont du texte : seules les lignes JSON décrivent un passage.
lines = [line for line in open(sys.argv[1], encoding="utf-8") if line.startswith("{")]
report = json.loads(lines[-1]) if lines else None
if report is None or datetime.now(timezone.utc) - datetime.fromisoformat(report["at"]) > timedelta(minutes=30):
    sys.exit(2)
for family, shadow in (report.get("shadow") or {}).items():
    print(f"Modèle en ombre {family} : {shadow['status']} {shadow.get('version') or shadow.get('reason')}.")
print(f"Service de prévision : {report['status']}.")
sys.exit(report["status"] not in ("ok", "busy"))
PY
    [[ $passage -eq 2 ]] || break
    sleep 3
  done
  [[ $passage -eq 0 ]] || { echo "Service de prévision en échec ou sans passage récent." >&2; exit 1; }
fi

# Copie hors de la VM, si son lien est installé : la dernière doit dater de moins de 26 heures.
if [[ -f /etc/fluxivance/copie.url ]]; then
  python3 - /var/lib/fluxivance/copie.json <<'PY' || { echo "Copie hors de la VM absente, en échec ou trop ancienne." >&2; exit 1; }
import json
import sys
from datetime import datetime, timedelta, timezone

report = json.load(open(sys.argv[1], encoding="utf-8"))
print(f"Copie hors de la VM : {report['status']}, sauvegarde {report['backup']}, {report['captures']} captures.")
sys.exit(report["status"] != "ok"
         or datetime.now(timezone.utc) - datetime.fromisoformat(report["at"]) > timedelta(hours=26))
PY
fi

# Mêmes commandes que fluxivance-backup.service, vérifiées par relecture.
"${dc[@]}" exec -T --user postgres db pg_dump -U fluxivance_admin -Fc fluxivance >"$scratch/base.dump"
"${dc[@]}" exec -T --user postgres db pg_restore --list <"$scratch/base.dump" >"$scratch/base.list"
grep -q 'TABLE DATA public raw_snapshot' "$scratch/base.list" || { echo "Sauvegarde de la base illisible." >&2; exit 1; }
"${dc[@]}" --profile collecte run --rm --no-deps -T --entrypoint tar scheduler czf - -C /app/data archive \
  >"$scratch/archive.tgz"
tar tzf "$scratch/archive.tgz" >"$scratch/archive.list"
grep -q '^archive/' "$scratch/archive.list" || { echo "Sauvegarde de l'archive brute illisible." >&2; exit 1; }
echo "Sauvegarde relue : base $(wc -c <"$scratch/base.dump") octets, archive $(wc -c <"$scratch/archive.tgz") octets."
echo "Recette de la plateforme : PASS."
