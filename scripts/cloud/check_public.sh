#!/usr/bin/env bash
# Contrôle du site publié en HTTPS : ce qui doit répondre, et surtout ce qui ne doit pas.
#   bash scripts/cloud/check_public.sh https://exemple.sslip.io
# Lancé par la CI sur https://localhost, avec un certificat local (FLUXIVANCE_CHECK_INSECURE=1), et depuis une autre
# machine que la VM après l'ouverture : c'est de l'extérieur que les ports fermés se vérifient.
set -euo pipefail
site=${1:?Donner une adresse, https://...}
host=${site#https://}
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
ask=(curl -sS --max-time 20 --path-as-is)
[[ -z ${FLUXIVANCE_CHECK_INSECURE:-} ]] || ask+=(--insecure)
fail() { echo "$1" >&2; exit 1; }
code() { "${ask[@]}" -o /dev/null -w '%{http_code}' "$@"; }

for _ in $(seq 1 30); do
  [[ $(code "$site/" 2>/dev/null || true) == 200 ]] && break
  sleep 2
done
"${ask[@]}" -D "$scratch/headers" -o "$scratch/index.html" "$site/" || fail "Le site ne répond pas en HTTPS."
grep -q '<div id="root"></div>' "$scratch/index.html" || fail "Page d'accueil inattendue."
for header in strict-transport-security content-security-policy x-content-type-options x-frame-options 'x-robots-tag: noindex'; do
  grep -qi "^$header" "$scratch/headers" || fail "En-tête absent : $header."
done
! grep -qiE '^(server|via):' "$scratch/headers" || fail "Le serveur annonce son logiciel."
grep -q "content=\"$site/partage.png\"" "$scratch/index.html" || fail "L'image de partage n'a pas l'adresse du site."
[[ $(code "$site/partage.png") == 200 ]] || fail "Image de partage absente."
echo "Site publié en HTTPS, avec ses en-têtes et son image de partage."

[[ $(code "http://$host/") == 308 ]] || fail "L'adresse en http ne renvoie pas vers https."
[[ $(code "$site/api/v1/sites") == 200 ]] || fail "L'API ne répond pas."
echo "Lecture ouverte, http redirigé vers https."

for path in /api/v1/admin /api/v1/admin/jobs /api/v1/ADMIN/overview /api/v1/%61dmin/overview \
  //api/v1/admin/overview /api/v1//admin/overview /api/v1/./admin/overview /api/v1/sites/../admin/overview \
  /api/docs /api/docs/oauth2-redirect /api/openapi.json; do
  answer=$(code "$site$path")
  [[ $answer == 404 ]] || fail "$path répond $answer au lieu de 404."
done
echo "Administration et documentation interactive non publiées."

for method in POST PUT PATCH DELETE OPTIONS TRACE; do
  for path in / /api/v1/sites; do
    answer=$(code -X "$method" "$site$path")
    [[ $answer == 405 ]] || fail "$method $path répond $answer au lieu de 405."
  done
done
head -c 20000 /dev/zero | tr '\0' x >"$scratch/long"
for extra in "Content-Type: application/json" "Transfer-Encoding: chunked"; do
  answer=$(code -H "$extra" --data-binary "@$scratch/long" "$site/api/v1/assistant/query")
  [[ $answer == 413 ]] || fail "Un envoi de 20 Ko répond $answer au lieu de 413."
done
answer=$(code -H 'Content-Type: application/json' -d '{"question":"Combien de personnes attendent ?"}' "$site/api/v1/assistant/query")
[[ $answer == 200 ]] || fail "L'assistant répond $answer."
# curl et les navigateurs retirent le « # » d'une adresse, un attaquant non. Ces lectures ne doivent rien changer pour
# les autres, et un saut de ligne en fin d'adresse ne doit ouvrir ni l'administration ni la documentation.
python3 - "$host" "${FLUXIVANCE_CHECK_INSECURE:-}" <<'PY'
import http.client
import json
import ssl
import sys

context = ssl._create_unverified_context() if sys.argv[2] else ssl.create_default_context()


def read(path):
    site = http.client.HTTPSConnection(sys.argv[1], timeout=20, context=context)
    site.request("GET", path)
    answer = site.getresponse()
    return answer.status, answer.read()


# La réponse répète la durée demandée. Chaque piège passe avant la lecture normale : après elle, la bonne réponse serait
# déjà gardée et cacherait la faute.
page = "/api/v1/health/collections"
for hours, crafted in ((61, "?hours=61#&hours=61&hours=3"), (62, "%0A?hours=62"), (63, "?hours=63%23&hours=3")):
    read(page + crafted)
    status, body = read(f"{page}?hours={hours}")
    if status != 200 or json.loads(body)["hours"] != hours:
        sys.exit(f"{page + crafted} change la réponse donnée aux autres visiteurs.")
for path in ("/api/docs%0A", "/api/openapi.json%0A", "/api/v1/admin/jobs%0A", "/api/v1/validation/metrics%0A"):
    if read(path)[0] != 404:
        sys.exit(f"{path} répond {read(path)[0]} au lieu de 404.")
PY
echo "Adresses piégées sans effet sur les autres visiteurs."
echo "Lecture seule : aucun envoi accepté, sauf une question courte à l'assistant."

if [[ $host != localhost ]]; then
  for port in 5432 8000 8180 8181; do
    ! timeout 4 bash -c "exec 3<>/dev/tcp/$host/$port" 2>/dev/null || fail "Le port $port est ouvert sur Internet."
  done
  echo "Base, API et accès de l'opérateur fermés de l'extérieur."
fi
echo "Contrôle du site public : PASS."
