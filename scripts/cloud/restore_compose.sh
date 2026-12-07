#!/usr/bin/env bash
# Depuis la racine du dépôt. Ne démarre ni scheduler, ni API, ni serveur web.
set -euo pipefail
transfer=$(realpath "${1:?Fournir le répertoire de transfert}")
repo=$(pwd -P)
test -f "$repo/infra/compose.yaml"
test -f "$transfer/bundle/fluxivance.dump"
test -f "$transfer/manifest.json"
test -f "$transfer/receipt.json"
suffix=$(python3 -c 'from uuid import uuid4; print(uuid4().hex)')
project="fluxivance-reprise-$suffix"
stage="fluxivance_stage_$suffix"
bootstrap="fluxivance_bootstrap_$suffix"
dc=(docker compose -p "$project" -f infra/compose.yaml -f scripts/cloud/reprise.compose.yaml)
printf 'Projet de reprise : %s\nBase candidate : %s\n' "$project" "$stage"
"${dc[@]}" config --quiet
existing=$(docker volume ls --format '{{.Name}}')
if grep -Fxq "${project}_postgres" <<<"$existing" || grep -Fxq "${project}_archives" <<<"$existing"; then
  echo "Des volumes portent déjà ce nom de projet." >&2
  exit 1
fi
# Le reçu doit être celui qui a été authentifié sur le poste source.
python3 -m scripts.cloud.verify_bundle --bundle "$transfer/bundle" --manifest "$transfer/manifest.json" --receipt "$transfer/receipt.json"
"${dc[@]}" build init
"${dc[@]}" up -d --wait db
app=("${dc[@]}" run --rm --no-deps -T -v "$repo/scripts:/app/scripts:ro" -v "$transfer:/restore:ro" --entrypoint python init -m)
db=("${dc[@]}" exec -T --user postgres db)
args=(--bundle /restore/bundle --manifest /restore/manifest.json --receipt /restore/receipt.json)
"${app[@]}" scripts.cloud.bootstrap "$bootstrap"
"${db[@]}" createdb --no-password -U fluxivance_admin --template template0 --encoding UTF8 "$stage"
"${db[@]}" pg_restore --no-password -U fluxivance_admin --single-transaction --exit-on-error --dbname "$stage" <"$transfer/bundle/fluxivance.dump"
"${app[@]}" scripts.cloud.verify_bundle "${args[@]}" --compose --database "$stage"
"${app[@]}" scripts.cloud.install_blobs "${args[@]}" --data /app/data
"${app[@]}" scripts.cloud.verify_bundle "${args[@]}" --compose --database "$stage" --installed-data /app/data
# RENAME échoue atomiquement si fluxivance existe, même vide. Aucune base en
# place n'est supprimée ou renommée. Le nom de candidate est généré ci-dessus.
"${db[@]}" psql -X --no-password -v ON_ERROR_STOP=1 -U fluxivance_admin -d postgres -c "ALTER DATABASE $stage RENAME TO fluxivance"
"${app[@]}" scripts.cloud.verify_bundle "${args[@]}" --compose --database fluxivance --installed-data /app/data
printf 'Reprise vérifiée. Projet conservé : %s. Le collecteur est arrêté.\n' "$project"
