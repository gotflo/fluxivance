param([ValidateSet('start','status','stop')][string]$Action = 'start', [int]$Port = 8765)
# Observatoire local : l'API de lecture sert aussi le site compilé (même origine, comme Caddy en production).
# Node n'est requis que pour la construction (npm run build), jamais à l'exécution.
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$runtime = Join-Path $project 'data/local/observatoire'
$dist = Join-Path $project 'apps/web/dist'
$python = Join-Path $project '.venv/Scripts/python.exe'
$marker = 'apps.api.main:app'

function Get-Listener([int]$port) {
    Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue | Select-Object -First 1
}
function Test-Owned($listener) {
    if (-not $listener -or $listener.LocalAddress -ne '127.0.0.1') { return $false }
    $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
    return $p -and $p.CommandLine -and $p.CommandLine.Contains($project) -and $p.CommandLine.Contains($marker)
}

if ($Action -eq 'start') {
    if (-not (Test-Path -LiteralPath (Join-Path $dist 'index.html'))) { throw 'Compiler apps/web avec npm run build.' }
    if (-not (Test-Path -LiteralPath (Join-Path $project 'data/local/pgpass-reader'))) {
        & $python (Join-Path $PSScriptRoot 'provision_reader.py')
        if ($LASTEXITCODE) { throw 'Le rôle de lecture est indisponible.' }
    }
    [IO.Directory]::CreateDirectory($runtime) | Out-Null
    $listener = Get-Listener $Port
    if ($listener -and -not (Test-Owned $listener)) { throw "Le port $Port est déjà utilisé par un autre programme." }
    if (-not $listener) {
        $env:FLUXIVANCE_WEB_DIST = $dist
        $env:PYTHONUTF8 = '1'
        $stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssffffZ')
        Start-Process -FilePath $python -WorkingDirectory $project -WindowStyle Hidden `
            -ArgumentList '-m','uvicorn',$marker,'--app-dir',("`"$project`""),'--host','127.0.0.1','--port',"$Port" `
            -RedirectStandardOutput "$runtime/api-$stamp.log" -RedirectStandardError "$runtime/api-$stamp.err" | Out-Null
    }
    $url = "http://127.0.0.1:$Port"
    $end = [DateTime]::UtcNow.AddSeconds(30)
    do {
        try {
            if ((Invoke-WebRequest -Uri "$url/api/v1/health" -TimeoutSec 2 -UseBasicParsing).StatusCode -eq 200) {
                Write-Output "Observatoire local disponible sur $url/"
                return
            }
        } catch { Start-Sleep -Milliseconds 450 }
    } while ([DateTime]::UtcNow -lt $end)
    throw "L'observatoire ne répond pas sur $url. Consulter data/local/observatoire."
}
$listener = Get-Listener $Port
$owned = Test-Owned $listener
if ($Action -eq 'stop') {
    if ($owned) { Stop-Process -Id $listener.OwningProcess; 'Observatoire arrêté.' } else { 'Aucun observatoire actif sur ce port.' }
    return
}
[pscustomobject]@{ Port = $Port; Etat = $(if ($owned) { 'actif' } elseif ($listener) { 'occupé' } else { 'arrêté' }) }
