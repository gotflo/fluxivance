# Reproduction de la revue S1

Les commandes ci-dessous s’exécutent depuis la racine de Fluxivance dans PowerShell 7. Les répertoires de téléchargement et les preuves de vérification sont horodatés. Les identifiants indiqués dans les commandes hors ligne désignent les captures réellement utilisées pour la décision du 3 décembre.

## Tests et environnement

Les tests PostgreSQL utilisent une base isolée, un schéma temporaire par test et des réponses HTTP synthétiques.

```powershell
$env:PGHOST='127.0.0.1'
$env:PGPORT='55432'
$env:PGUSER='fluxivance_admin'
$env:PGDATABASE='fluxivance_synthetic'
$env:PGPASSFILE=(Resolve-Path data/local/pgpass-admin).Path
$rev='reports/data_audit/revue_s1_20261203'
./.venv/Scripts/python.exe -X utf8 -W always::ResourceWarning -m unittest discover -s tests -v
./.venv/Scripts/python.exe -X utf8 -m pytest -q
./data/tooling/uv/bin/uv.exe pip check --python .venv/Scripts/python.exe
./.venv/Scripts/python.exe -X utf8 scripts/audit_cuda.py
py -3.10 -X utf8 -c "from pathlib import Path; from scripts import audit_environment as audit; audit.OUTPUT=Path('reports/data_audit/revue_s1_20261203/environnement.json'); audit.main()"
```

## Diagnostics et relecture hors ligne

L’audit filtre les douze ressources désactivées pour conserver la cadence autorisée du miroir actif. Chaque commande réseau produit un nouveau manifeste.

```powershell
$reg=Get-Content -Raw config/sources.yaml | ConvertFrom-Json
$filters=@(foreach ($s in $reg.sources) { if (-not $s.enabled) { '--source'; $s.id } })
./.venv/Scripts/python.exe -X utf8 scripts/audit_sources.py --config config/sources.yaml --out "$rev/reseau" @filters
./.venv/Scripts/python.exe -X utf8 scripts/audit_sources.py --config config/sources.yaml --out "$rev/reseau" --source msss_people --source msss_stretchers
./.venv/Scripts/python.exe -X utf8 -m scripts.profile_hospitals "$rev/reseau/20261203T153554263791Z" --source msss_people --source msss_stretchers --out "$rev/msss"
./.venv/Scripts/python.exe -X utf8 -m scripts.compare_msss --audit "$rev/reseau/20261203T153554263791Z/audit.json" --verification "$rev/verification_archive_20261203T153554753059Z.json"
./.venv/Scripts/python.exe -X utf8 -m scripts.compare_msss --audit "$rev/reseau/20261203T203038126318Z/audit.json" --verification "$rev/verification_archive_20261203T203020823777Z.json"
./.venv/Scripts/python.exe -X utf8 -m reports.data_audit.revue_s1_20261203.couverture
```

La relecture SAAQ a utilisé `annual.read_year` sur les douze ressources CSV du catalogue, avec le répertoire de reçus dirigé vers `revue_s1_20261203/saaq`. La relecture météo a utilisé le programme existant sur une copie des octets du premier audit. Les annexes d’origine conservent les commandes d’acquisition et les unités propres à chaque source. [Analyse annuelle SAAQ](../routes/annual.py) · [Commandes routières](../routes/commandes.ps1) · [Commandes météo](../meteo/commandes.ps1)

## Exploitation et recette

La commande `setup` a appliqué la migration locale et les permissions du répertoire brut. La commande `restart` a rechargé le worker. Le contrôle strict et la restauration utilisent des connexions explicites à la base locale.

```powershell
./scripts/local_archive.ps1 setup
./scripts/local_archive.ps1 restart
./scripts/local_archive.ps1 status
./.venv/Scripts/python.exe -B -X utf8 -m scripts.check_archive_restore --out $rev
./.venv/Scripts/python.exe -B -X utf8 -m scripts.verify_archive --require-review-ready --out $rev
$LASTEXITCODE
```

Le contrôle strict a renvoyé 3. La relecture des bruts et la restauration ont réussi. Les preuves de recette indiquent le début, la fin, la version de migration, les empreintes et la couverture au pointage. [Recette G1](verification_archive_20261203T203319026251Z.json) · [Restauration locale](restauration_20261203T203019018937Z.json)
