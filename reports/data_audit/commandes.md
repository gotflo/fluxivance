# Journal de reproduction de S1

Les commandes s’exécutent à la racine du projet dans PowerShell 7. Les fichiers du 3 décembre 2026 restent la référence pour les chiffres du rapport. Refaire un téléchargement d’un flux vivant crée une nouvelle observation.

## Environnement et diagnostic initial

```powershell
Get-FileHash Fluxivance_Complet_V6.zip
Expand-Archive -LiteralPath 'D:/projets/Fluxivance/Fluxivance_Complet_V6.zip' -DestinationPath 'D:/projets/Fluxivance'
py -0p
Get-PSDrive -Name D
nvidia-smi --query-gpu=name,driver_version,memory.total,memory.free,compute_cap --format=csv
nvcc --version
python -m unittest discover -s tests -v
python -c "import scripts; print(scripts.__file__)"
python -m unittest discover -s tests -v
python scripts/audit_sources.py --config config/sources.yaml --out reports/data_audit
python -X utf8 scripts/audit_environment.py
.\.venv\Scripts\python.exe -X utf8 scripts/audit_cuda.py
```

L’empreinte SHA-256 du ZIP fourni est `b8c00893ea41faef4b4b20e248001b3e557b430360a206bafdbadb0688627c1f`. Le premier essai a échoué à la découverte des tests. Python chargeait un paquet système homonyme. L’ajout de `scripts/__init__.py` a fixé la résolution du paquet local. La seconde exécution a passé les sept tests, puis le diagnostic initial a abouti sur le registre d’origine. [Échec initial](tests_initial.txt) · [Sept tests du kit](tests_kit.txt) · [Manifeste du diagnostic](20261203T060351511184Z/audit.json) · [Inventaire système détaillé](environnement.json)

Les commandes par source, y compris les filtres territoriaux, les captures de conditions et le contrôle du changement d’heure, accompagnent les annexes. Les manifestes donnent les URL réellement appelées. Les réponses JSON, CSV, GeoJSON et HTML restent sur le poste. Les fichiers annuels de la SAAQ ont été lus intégralement en mémoire puis agrégés. [Commandes hospitalières](hopitaux/qualification.md) · [Commandes météo](meteo/commandes.ps1) · [Commandes routières](routes/commandes.ps1)

## Installation isolée pour la collecte

Le diagnostic s’est exécuté sur le Python système 3.10.11. Le code produit utilise CPython 3.12.16 et PostgreSQL 16.16. Les outils ont été installés dans le projet pour éviter de changer le Python du poste ou de créer un service système.

```powershell
python -m pip install --disable-pip-version-check --only-binary=:all: --target data/tooling/uv uv
$env:UV_PYTHON_INSTALL_DIR = Join-Path $PWD 'data/tooling/python'
$env:UV_CACHE_DIR = Join-Path $PWD 'data/tooling/cache'
& 'data/tooling/uv/bin/uv.exe' python install 3.12 --no-bin
& 'data/tooling/uv/bin/uv.exe' venv --python 3.12 .venv
& 'data/tooling/uv/bin/uv.exe' pip compile services/collectors/requirements.in --python .venv/Scripts/python.exe --no-emit-index-url -o services/collectors/requirements.txt
& 'data/tooling/uv/bin/uv.exe' pip install --python .venv/Scripts/python.exe -r services/collectors/requirements.txt
& 'data/tooling/uv/bin/uv.exe' pip compile tests/requirements.in --python .venv/Scripts/python.exe --no-emit-index-url -o tests/requirements.txt
& 'data/tooling/uv/bin/uv.exe' pip install --python .venv/Scripts/python.exe -r tests/requirements.txt
```

Pour reproduire la même installation des paquets, installer les deux fichiers `requirements.txt` livrés. La commande de compilation résout les versions disponibles au moment de son exécution. La version d’uv utilisée est 0.13.12. [Verrou du collecteur](../../services/collectors/requirements.txt) · [Verrou des tests](../../tests/requirements.txt)

La page PostgreSQL pour Windows renvoie vers les binaires EDB. L’archive x64 16.16-2 a été téléchargée avec contrôle TLS et comparée à l’empreinte publiée avant extraction des binaires, bibliothèques et fichiers de support dans `data/tooling/pgsql/`. Les commandes ci-dessous reproduisent ces contrôles. [Distribution Windows](https://www.postgresql.org/download/windows/) · [Catalogue EDB](https://www.enterprisedb.com/download-postgresql-binaries) · [Empreinte publiée](https://get.enterprisedb.com/postgresql/postgresql-16.16-2-windows-x64-binaries.zip.sha256)

```powershell
$pgZip = 'data/tooling/postgresql-16.16.zip'
curl.exe --fail --silent --show-error --location --proto '=https' --proto-redir '=https' --max-time 300 'https://sbp.enterprisedb.com/getfile.jsp?fileid=1260731' --output $pgZip
if ($LASTEXITCODE -ne 0) { throw 'Téléchargement PostgreSQL interrompu.' }
if ((Get-FileHash $pgZip).Hash -ne 'add1de261b150e6923266abee293f05050795e73f5356158aee4221a2170c073') { throw 'Empreinte PostgreSQL inattendue.' }
python -c "from zipfile import ZipFile; z=ZipFile('data/tooling/postgresql-16.16.zip'); z.extractall('data/tooling', [n for n in z.namelist() if n.startswith(('pgsql/bin/','pgsql/lib/','pgsql/share/','pgsql/doc/postgresql/COPYRIGHT'))])"
& 'data/tooling/pgsql/bin/postgres.exe' --version
.\scripts\local_archive.ps1 setup
.\scripts\local_archive.ps1 once
.\scripts\local_archive.ps1 start
.\scripts\local_archive.ps1 status
```

Le script crée un cluster dans `data/local/postgres`, avec authentification SCRAM et rôles d’administration et de collecte séparés. Les secrets sont générés localement dans un dossier privé NTFS. La première migration a créé le journal et les observations. Une seconde exécution de `setup` a appliqué `0002_contrat` et fixé le fuseau des nouvelles sessions de la base. Les six captures antérieures à cette migration gardent leur provenance d’origine dans le brut. Les suivantes enregistrent aussi l’empreinte de la décision du registre, conservée en PostgreSQL.

## Recette isolée et reprise

La base réservée aux fixtures a été créée avec les commandes suivantes. Le contrôle du nom de base et de l’adresse de boucle locale s’applique avant toute écriture de test.

```powershell
$env:PGHOST = '127.0.0.1'
$env:PGPORT = '55432'
$env:PGUSER = 'fluxivance_admin'
$env:PGDATABASE = 'fluxivance_synthetic'
$env:PGPASSFILE = (Resolve-Path 'data/local/pgpass-admin').Path
& 'data/tooling/pgsql/bin/createdb.exe' fluxivance_synthetic
& '.venv/Scripts/python.exe' -m alembic upgrade head
& '.venv/Scripts/python.exe' -m services.collectors.provision
& '.venv/Scripts/python.exe' -X utf8 -W always::ResourceWarning -m unittest discover -s tests -v
& '.venv/Scripts/python.exe' -X utf8 -m pytest tests -q
```

Les schémas de test sont temporaires. Les essais du collecteur interposent un transport HTTP synthétique. Les téléchargements mesurés dans le diagnostic et les passages du planificateur de production sont des requêtes HTTPS réelles. [Sortie unittest](tests_collecteur.txt) · [Sortie pytest](pytest.txt)

```powershell
.\scripts\local_archive.ps1 restart
.\scripts\local_archive.ps1 install-startup
Start-ScheduledTask -TaskName Fluxivance-Collecte-Saguenay
Get-ScheduledTaskInfo -TaskName Fluxivance-Collecte-Saguenay
.\scripts\local_archive.ps1 status
.\.venv\Scripts\python.exe -B -X utf8 -m scripts.verify_archive --out reports/data_audit
```

Après arrêt du seul processus de planification du projet, la tâche Windows a été déclenchée manuellement. Elle a démarré un nouveau processus identifié par son PID et sa ligne de commande et a retourné le code 0. Le déclencheur est l’ouverture de session du compte courant, avec droits limités, exécution sur batterie et sans limite de trois jours. Un redémarrage complet de Windows reste à tester. Les données acquises entre deux sessions et les périodes de veille sont évaluées à partir du journal effectif.
