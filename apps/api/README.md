# API de consultation Fluxivance

L'application ASGI `apps.api.main:app` expose l'archive hospitalière sur `/api/v1`. Depuis la racine, l'environnement Python 3.12 du projet peut lancer un serveur local au premier plan.

```powershell
& ./.venv/Scripts/python.exe -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

Le schéma est accessible à `/api/openapi.json` et sa documentation interactive à `/api/docs`. La connexion PostgreSQL utilise le rôle dédié `fluxivance_reader`, une transaction de lecture à instantané stable et un délai maximal de cinq secondes par requête SQL.

| Variable | Valeur par défaut |
| --- | --- |
| FLUXIVANCE_DB_HOST | 127.0.0.1 |
| FLUXIVANCE_DB_PORT | 55432 |
| FLUXIVANCE_DB_NAME | fluxivance |
| FLUXIVANCE_DB_PASSFILE | data/local/pgpass-reader, depuis la racine du dépôt |
| FLUXIVANCE_REGISTRY | config/sources.yaml, depuis la racine du dépôt |
| FLUXIVANCE_RATE_LIMIT_PER_MIN | 600 lectures par minute et par visiteur, 0 pour désactiver |
| FLUXIVANCE_TRUSTED_PROXIES | vide ; réseaux du serveur web placé devant l'API ([guide](../../infra/README.md#limite-de-lectures-par-visiteur)) |

Le fichier de mot de passe suit le format libpq et correspond à l'hôte, au port, à la base et au rôle utilisés. Dans un conteneur, indiquer le nom du service PostgreSQL, son port interne et le chemin du fichier de mot de passe monté en lecture seule. L'API des sources lit le registre qualifié sur disque.

Les bornes `from` et `to` acceptent des dates ISO 8601 avec décalage. Le début est inclus et la fin exclue. L'historique rend les points dans l'ordre chronologique, un point par instant de lot, à la dernière révision disponible à l'ouverture de la pagination. Réutiliser `next_cursor` avec le même site et le même indicateur. La limite maximale est de 10 000 points par page. L'export CSV transmet son curseur éventuel dans `X-Next-Cursor`. Une valeur absente est vide en CSV et `null` en JSON.

L'âge du relevé est calculé depuis l'heure déclarée par le miroir. `known_at` date la première réception de la révision. La fraîcheur prend également en compte le dernier statut du fournisseur et les échecs de collecte. L'attribution d'un relevé provient du contrat conservé avec sa capture, avec repli sur la fiche de la source pour les premières captures antérieures à ce mécanisme.

Tant que la porte du registre est fermée (`forecasting.enabled` dans `config/sources.yaml`), la liste de prévisions et les métriques indiquent l'attente de la décision G1. La porte compte comme ouverte si le fichier de la décision est présent, comme pour le service de prévision. Porte ouverte, un modèle en ombre n'apparaît dans la liste que demandé par le paramètre `model` (nom de la famille ou version exacte) et une fois l'échéance passée ; le champ `role` vaut alors `shadow`, dans la liste comme dans la fiche de preuve. Ses scores figurent dans les métriques avec `role` à `shadow`, toutes ses versions réunies sous le nom de sa famille (`versions` en donne le nombre). Une prévision inconnue renvoie HTTP 404. Une panne de lecture renvoie HTTP 503 et un code d'état explicite.

Les versions de production sont consignées dans `requirements.txt`, y compris les dépendances du routeur de contexte et de l'assistant intégré. Les tests de `tests/test_api_archive.py` utilisent le client HTTP de FastAPI et un schéma synthétique isolé lorsque `PGDATABASE=fluxivance_synthetic` et `PGHOST` est une adresse locale. Ils couvrent les révisions, les limites de page, la fraîcheur, les pannes de lecture et les exports.
