param([ValidateSet('setup','start','restart','once','status','stop','install-startup','pause-collection','resume-collection')][string]$Action = 'status')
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
$pauseFile = Join-Path $runtime 'collection.paused'

function Assert-Success([string]$operation) {
    if ($LASTEXITCODE -ne 0) { throw "$operation a échoué (code $LASTEXITCODE)." }
}
function New-HexKey {
    # Compatible Windows PowerShell 5.1 ([Convert]::ToHexString n'existe qu'à partir de .NET 5).
    $bytes = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return -join ($bytes | ForEach-Object { $_.ToString('x2') })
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

function Lock-Controller {
    $deadline = [DateTime]::UtcNow.AddSeconds(65)
    $path = Join-Path $runtime 'controller.lock'
    while ($true) {
        try {
            return [IO.File]::Open($path, [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
        } catch [IO.IOException] {
            if ([DateTime]::UtcNow -ge $deadline) { throw 'Une autre commande de collecte occupe le lanceur.' }
            Start-Sleep -Milliseconds 150
        }
    }
}

function Stop-WorkerWhenIdle {
    # Le worker conserve ce même verrou de session pendant le GET, la mise en
    # quarantaine et le commit du journal, y compris une éventuelle suspension.
    $startInfo = [Diagnostics.ProcessStartInfo]::new()
    $startInfo.FileName = Join-Path $pg 'psql.exe'
    $startInfo.Arguments = '-X -qAt -v ON_ERROR_STOP=1'
    $startInfo.UseShellExecute = $false
    $startInfo.CreateNoWindow = $true
    $startInfo.RedirectStandardInput = $true
    $startInfo.RedirectStandardOutput = $true
    $session = [Diagnostics.Process]::Start($startInfo)
    try {
        $session.StandardInput.WriteLine("SET lock_timeout='35s';")
        $session.StandardInput.WriteLine("SELECT pg_advisory_lock(hashtext('patient_quebec'));")
        $session.StandardInput.WriteLine('\echo fluxivance_locked')
        $session.StandardInput.Flush()
        do {
            $read = $session.StandardOutput.ReadLineAsync()
            if (-not $read.Wait(45000) -or $null -eq $read.Result) {
                throw "La fin de la collecte en cours n’a pas pu être confirmée."
            }
        } until ($read.Result -eq 'fluxivance_locked')
        $worker = Get-Worker
        if ($worker) {
            $process = Get-Process -Id $worker.ProcessId -ErrorAction SilentlyContinue
            if ($process) {
                try {
                    Stop-Process -InputObject $process -ErrorAction Stop
                    if (-not $process.WaitForExit(10000)) { throw 'Le planificateur est encore actif.' }
                } finally { $process.Dispose() }
            }
        }
        $scheduleLock = Join-Path $runtime 'scheduler.lock'
        if (Test-Path -LiteralPath $scheduleLock) {
            # Un lanceur manuel non identifié doit empêcher une fausse confirmation.
            $probe = [IO.File]::Open($scheduleLock, [IO.FileMode]::Open, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
            $probe.Dispose()
        }
    } finally {
        try {
            $session.StandardInput.Close()
            if (-not $session.WaitForExit(3000)) { $session.Kill() }
        } finally { $session.Dispose() }
    }
}
if ($Action -eq 'install-startup') {
    $name = 'Fluxivance-Collecte-Saguenay'
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    # Windows PowerShell est livré avec le système : la tâche ne dépend d'aucun runtime d'application tiers
    # (un pwsh embarqué par un outil peut disparaître lors d'une mise à jour et arrêter la collecte).
    $shell = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $arguments = "-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PSCommandPath`" start"
    $taskAction = New-ScheduledTaskAction -Execute $shell -Argument $arguments -WorkingDirectory $root
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
        -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 5)
    # `start` est idempotent : la relance périodique redémarre le planificateur après un arrêt ou une veille.
    $triggers = @((New-ScheduledTaskTrigger -AtLogOn -User $identity),
                  (New-ScheduledTaskTrigger -Once -At ([DateTime]::Now.AddMinutes(1)) -RepetitionInterval (New-TimeSpan -Minutes 15)))
    $existing = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
    if ($existing) {
        $previous = $existing.Actions | Select-Object -First 1
        if ($previous.Arguments -notmatch [regex]::Escape($PSCommandPath)) {
            throw 'Ce nom de tâche existe déjà pour un autre script.'
        }
        Set-ScheduledTask -TaskName $name -Action $taskAction -Trigger $triggers -Settings $settings | Out-Null
        "Tâche $name réparée : $shell (ancienne commande : $($previous.Execute))."
        return
    }
    Register-ScheduledTask -TaskName $name -Action $taskAction -Trigger $triggers -Settings $settings -User $identity -RunLevel Limited | Select-Object TaskName,State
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
        $adminKey = New-HexKey
        [IO.File]::WriteAllText($adminFile, "127.0.0.1:55432:*:fluxivance_admin:$adminKey")
    }
    if (-not (Test-Path -LiteralPath $env:PGPASSFILE)) {
        $workerKey = New-HexKey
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
    # Révision 0005 : import de la collecte en ligne (ADR 0005). Le registre de prévision créé
    # par 0004 reste vide tant que la porte G1 de config/sources.yaml est fermée.
    & $python -m alembic upgrade 0005_collecte_en_ligne
    Assert-Success 'Migration'
    & $python -m services.collectors.provision
    Assert-Success 'Configuration du rôle et des sites'
    return
}
if ($Action -eq 'status') {
    & "$pg/pg_ctl.exe" status -D $cluster
    Assert-Success 'État PostgreSQL'
    $worker = Get-Worker
    if (Test-Path -LiteralPath $pauseFile) { 'Pause de collecte enregistrée sur ce poste.' }
    if ($worker) { "Planificateur PID $($worker.ProcessId)" } else { 'Planificateur arrêté' }
    & "$pg/psql.exe" -X -c "SELECT started_at AT TIME ZONE 'UTC' AS started_utc,status,rows,http_status,error_code,next_attempt_at AT TIME ZONE 'UTC' AS next_utc FROM job_run ORDER BY id DESC LIMIT 5"
    Assert-Success 'Lecture du journal'
    return
}
if (-not (Test-Path -LiteralPath $runtime)) { throw 'Initialiser le stockage local avec setup.' }
$controller = Lock-Controller
try {
    if ($Action -eq 'stop') {
        $worker = Get-Worker
        if ($worker) { Stop-WorkerWhenIdle }
        & "$pg/pg_ctl.exe" stop -D $cluster -m fast -w
        Assert-Success 'Arrêt PostgreSQL'
        return
    }
    if ($Action -eq 'pause-collection') {
        if (-not (Test-Path -LiteralPath $pauseFile)) {
            [IO.File]::WriteAllText($pauseFile, [DateTime]::UtcNow.ToString('O'))
        }
        Start-Database
        Stop-WorkerWhenIdle
        'Collecte en pause. PostgreSQL reste disponible pour la copie finale.'
        return
    }
    if (Test-Path -LiteralPath $pauseFile) {
        if ($Action -ne 'resume-collection') {
            'Collecte en pause. Utiliser resume-collection pour la reprendre.'
            return
        }
        Start-Database
        Remove-Item -LiteralPath $pauseFile
    } else {
        Start-Database
    }
    if ($Action -eq 'once') {
        & $python -m services.collectors.worker --once
        exit $LASTEXITCODE
    }
    if ($Action -eq 'restart' -and (Get-Worker)) { Stop-WorkerWhenIdle }
    if (Get-Worker) { 'Planificateur déjà en cours.'; return }
    # Le processus Python inscrit son propre PID après la création du lanceur Windows.
    $stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffffffZ')
    $proc = Start-Process -FilePath $python -ArgumentList '-u','-m','services.collectors.worker','--config',("`"$configPath`"") -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput "$runtime/worker-$stamp.log" -RedirectStandardError "$runtime/worker-$stamp.err" -PassThru
    Start-Sleep -Seconds 3
    if (-not (Get-Worker)) { throw "Démarrage incomplet. Consulter data/local/worker-$stamp.err." }
    "Planificateur actif. PID $((Get-Worker).ProcessId)"
} finally { $controller.Dispose() }
