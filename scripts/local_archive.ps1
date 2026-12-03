param([ValidateSet('setup','start','restart','once','status','stop','install-startup')][string]$Action = 'status')
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $root
$runtime = Join-Path $root 'data/local'
$pg = Join-Path $root 'data/tooling/pgsql/bin'
$cluster = Join-Path $runtime 'postgres'
$python = (Resolve-Path -LiteralPath (Join-Path $root '.venv/Scripts/python.exe')).Path
$configPath = (Resolve-Path -LiteralPath (Join-Path $root 'config/sources.yaml')).Path
$env:PGHOST = '127.0.0.1'
$env:PGPORT = '55432'
$env:PGDATABASE = 'fluxivance'
$env:PGUSER = 'fluxivance_worker'
$env:PGCONNECT_TIMEOUT = '5'
$env:PGPASSFILE = Join-Path $runtime 'pgpass'
$env:PGCLIENTENCODING = 'UTF8'
$env:PYTHONUTF8 = '1'
$workerFile = Join-Path $runtime 'worker.pid'

function Assert-Success([string]$operation) {
    if ($LASTEXITCODE -ne 0) { throw "$operation a échoué (code $LASTEXITCODE)." }
}
function Start-Database {
    & "$pg/pg_ctl.exe" status -D $cluster *> $null
    if ($LASTEXITCODE -ne 0) {
        & "$pg/pg_ctl.exe" start -D $cluster -l "$runtime/postgres.log" -w -t 30
        Assert-Success 'Démarrage PostgreSQL'
    }
}
function Get-Worker {
    if (Test-Path -LiteralPath $workerFile) {
        $workerId = [int](Get-Content -LiteralPath $workerFile -Raw)
        $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$workerId"
        if ($proc -and $proc.CommandLine -match 'services\.collectors\.worker' -and
            $proc.CommandLine.Contains($configPath)) { return $proc }
    }
}
if ($Action -eq 'install-startup') {
    $name = 'Fluxivance-Collecte-Saguenay'
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    $shell = (Get-Command pwsh.exe).Source
    $taskAction = New-ScheduledTaskAction -Execute $shell -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -File `"$PSCommandPath`" start" -WorkingDirectory $root
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero)
    $existing = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
    if ($existing) {
        if ($existing.Actions.Execute -ne $shell -or $existing.Actions.Arguments -ne $taskAction.Arguments) {
            throw 'Ce nom de tâche existe déjà avec une autre commande.'
        }
        Set-ScheduledTask -TaskName $name -Settings $settings | Out-Null
        return
    }
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $identity
    Register-ScheduledTask -TaskName $name -Action $taskAction -Trigger $trigger -Settings $settings -User $identity -RunLevel Limited | Select-Object TaskName,State
    return
}
if ($Action -eq 'setup') {
    if (-not (Test-Path "$pg/initdb.exe")) { throw "Binaires PostgreSQL 16 attendus dans $pg." }
    $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    foreach ($privateDir in @($runtime, (Join-Path $root 'data/archive/patient_quebec'))) {
        [IO.Directory]::CreateDirectory($privateDir) | Out-Null
        & icacls.exe $privateDir '/inheritance:r' '/grant:r' "*${sid}:(OI)(CI)F" '*S-1-5-18:(OI)(CI)F' | Out-Null
        Assert-Success 'Protection du stockage de collecte'
    }
    $adminFile = Join-Path $runtime 'pgpass-admin'
    if (-not (Test-Path -LiteralPath $adminFile)) {
        $adminKey = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
        [IO.File]::WriteAllText($adminFile, "127.0.0.1:55432:*:fluxivance_admin:$adminKey")
    }
    if (-not (Test-Path -LiteralPath $env:PGPASSFILE)) {
        $workerKey = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
        [IO.File]::WriteAllText($env:PGPASSFILE, "127.0.0.1:55432:fluxivance:fluxivance_worker:$workerKey")
    }
    $env:PGPASSFILE = $adminFile
    $env:PGUSER = 'fluxivance_admin'
    if (-not (Test-Path -LiteralPath "$cluster/PG_VERSION")) {
        $initFile = Join-Path $runtime 'init.password'
        try {
            [IO.File]::WriteAllText($initFile, (Get-Content $adminFile -Raw).Split(':')[-1])
            & "$pg/initdb.exe" -D $cluster --encoding=UTF8 --locale=C --auth=scram-sha-256 -U fluxivance_admin "--pwfile=$initFile"
            Assert-Success 'Initialisation PostgreSQL'
        } finally { if (Test-Path $initFile) { Remove-Item -LiteralPath $initFile } }
        Add-Content -LiteralPath "$cluster/postgresql.conf" -Encoding ascii -Value "listen_addresses = '127.0.0.1'`nport = 55432`ntimezone = 'UTC'"
    }
    Start-Database
    $exists = & "$pg/psql.exe" -XAt -d postgres -c "SELECT 1 FROM pg_database WHERE datname='fluxivance'"
    Assert-Success 'Contrôle du catalogue'
    if ($exists -ne '1') {
        & "$pg/createdb.exe" fluxivance
        Assert-Success 'Création de la base'
    }
    & "$pg/psql.exe" -X -v ON_ERROR_STOP=1 -c "ALTER DATABASE fluxivance SET timezone TO 'UTC'"
    Assert-Success 'Fuseau UTC de la base'
    & $python -m alembic upgrade head
    Assert-Success 'Migration'
    & $python -m services.collectors.provision
    Assert-Success 'Configuration du rôle et des sites'
    return
}
if ($Action -eq 'stop') {
    $worker = Get-Worker
    if ($worker) { Stop-Process -Id $worker.ProcessId }
    & "$pg/pg_ctl.exe" stop -D $cluster -m fast -w
    Assert-Success 'Arrêt PostgreSQL'
    return
}
if ($Action -eq 'status') {
    & "$pg/pg_ctl.exe" status -D $cluster
    Assert-Success 'État PostgreSQL'
    $worker = Get-Worker
    if ($worker) { "Planificateur PID $($worker.ProcessId)" } else { 'Planificateur arrêté' }
    & "$pg/psql.exe" -X -c "SELECT started_at AT TIME ZONE 'UTC' AS started_utc,status,rows,http_status,error_code,next_attempt_at AT TIME ZONE 'UTC' AS next_utc FROM job_run ORDER BY id DESC LIMIT 5"
    Assert-Success 'Lecture du journal'
    return
}
Start-Database
if ($Action -eq 'once') {
    & $python -m services.collectors.worker --once
    exit $LASTEXITCODE
}
if ($Action -eq 'restart') {
    $previous = Get-Worker
    if ($previous) {
        Stop-Process -Id $previous.ProcessId
        Wait-Process -Id $previous.ProcessId -Timeout 10 -ErrorAction SilentlyContinue
    }
}
if (Get-Worker) { 'Planificateur déjà en cours.'; return }
# Le processus Python inscrit son propre PID après la création du lanceur Windows.
$stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffffffZ')
$proc = Start-Process -FilePath $python -ArgumentList '-u','-m','services.collectors.worker','--config',("`"$configPath`"") -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput "$runtime/worker-$stamp.log" -RedirectStandardError "$runtime/worker-$stamp.err" -PassThru
Start-Sleep -Seconds 3
if (-not (Get-Worker)) { throw "Démarrage incomplet. Consulter data/local/worker-$stamp.err." }
"Planificateur actif. PID $((Get-Worker).ProcessId)"
