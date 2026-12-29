# Réapprentissage hebdomadaire de LightGBM : importe la collecte en ligne, contrôle l'archive, apprend, copie sur la VM.
# .\scripts\reapprendre.ps1           apprend et met en service, le modèle reste en ombre
# .\scripts\reapprendre.ps1 -Essai    fait tout sauf la copie, dans un dossier temporaire supprimé à la fin
param([switch]$Essai, [string]$Cle = "$HOME\.ssh\fluxivance_oracle")
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $root
$python = Join-Path $root '.venv/Scripts/python.exe'
$pg = Join-Path $root 'data/tooling/pgsql/bin/pg_ctl.exe'
$cluster = Join-Path $root 'data/local/postgres'
$collecte = Join-Path (Split-Path $root -Parent) 'fluxivance-archive'
$quarantaine = Join-Path $root 'reports/data_audit/20261203T060351511184Z/quarantine'
$archives = @("boussole=$quarantaine/boussole_archive_e63d96a438fb7eb1.csv",
              "github=$quarantaine/github_archive_ef1d703a332a4277.csv")
$env:PGHOST = '127.0.0.1'
$env:PGPORT = '55432'
$env:PGDATABASE = 'fluxivance'
$env:PGUSER = 'fluxivance_worker'
$env:PGPASSFILE = Join-Path $root 'data/local/pgpass'
$env:PYTHONUTF8 = '1'
[Console]::OutputEncoding = [Text.Encoding]::UTF8

function Assert-Success([string]$operation) {
    if ($LASTEXITCODE -ne 0) { throw "$operation a échoué (code $LASTEXITCODE)." }
}

if (-not $Essai -and (git status --porcelain)) { throw 'Des fichiers sont modifiés : les valider dans Git, ou lancer avec -Essai.' }
$dossier = Join-Path ([IO.Path]::GetTempPath()) ('fluxivance-' + [Guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $dossier
& $pg status -D $cluster | Out-Null
$dejaDemarre = $LASTEXITCODE -eq 0
try {
    if (-not $dejaDemarre) {
        & $pg start -D $cluster -l (Join-Path $root 'data/local/postgres.log') -w -t 30 | Out-Null
        Assert-Success 'Le démarrage de PostgreSQL'
    }
    Write-Host '1. Collecte en ligne'
    git fetch --quiet origin archive
    Assert-Success 'La lecture de la branche archive'
    git -C $collecte checkout --quiet --detach origin/archive
    Assert-Success 'La mise à jour de la copie'
    & $python -m scripts.import_online_archive --archive-dir $collecte --dry-run | Out-Null
    Assert-Success "La simulation de l'import"
    $import = & $python -m scripts.import_online_archive --archive-dir $collecte | Out-String | ConvertFrom-Json
    Assert-Success "L'import"
    Write-Host "   $([int]$import.counts.ok) nouvelles captures"

    Write-Host '2. Contrôle de l''archive'
    $rapport = & $python -m scripts.verify_archive --out $dossier | Select-Object -Last 1
    Assert-Success "Le contrôle de l'archive"
    $controle = Get-Content -LiteralPath $rapport -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($controle.integrity.status -ne 'PASS') { throw 'Archive incohérente : aucun modèle appris.' }

    Write-Host '3. Apprentissage'
    $options = if ($Essai) { @('--allow-modified-code', '--out', (Join-Path $dossier 'paquet')) } else { @() }
    $modele = & $python -m ml.classical.train --archives $archives --database --allow-real-data @options | Out-String | ConvertFrom-Json
    Assert-Success "L'apprentissage"
    $conflits = ($modele.series | Measure-Object -Property conflicts -Sum).Sum
    if ($conflits -gt 0) { throw "$conflits heures se contredisent entre les archives et la base : paquet à ne pas copier." }
    if ($modele.sans_modele) { throw "Modèles manquants : $($modele.sans_modele -join ', ')." }
    Write-Host "   $($modele.version), $($modele.models) modèles, données jusqu'au $($modele.series[0].end)"
    if ($Essai) { Write-Host 'Essai réussi. Rien n''a été copié.'; return }

    Write-Host '4. Copie sur la VM'
    $ip = (Get-Content -LiteralPath (Join-Path $root 'data/local/oracle_vm_micro.json') -Raw | ConvertFrom-Json).public_ip
    # Nom provisoire : le service ne doit jamais lire un paquet incomplet.
    ssh -i $Cle -o ConnectTimeout=15 "ubuntu@$ip" 'rm -rf paquet'
    Assert-Success 'La connexion à la VM'
    scp -q -i $Cle -r $modele.path "ubuntu@${ip}:paquet"
    Assert-Success 'La copie'
    ssh -i $Cle "ubuntu@$ip" "chmod -R a+rX paquet && mv paquet fluxivance/data/models/lightgbm/$($modele.version)"
    Assert-Success 'La mise en place'
    Write-Host 'Copié. Le service le prend à son prochain passage, dans 5 minutes au plus, et refuse un fichier altéré.'
} finally {
    if (-not $dejaDemarre) { & $pg stop -D $cluster -m fast | Out-Null }
    Remove-Item -LiteralPath $dossier -Recurse -Force
}
