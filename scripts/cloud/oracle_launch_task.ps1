param([ValidateSet('install','remove','status')][string]$Action = 'status')
# Tâche Windows qui relance la création de la VM Oracle à l'ouverture de session et toutes les
# 15 minutes. La boucle (oracle_launch_retry.py) tient un verrou : une copie déjà en cours n'est
# jamais doublée, et une fois la VM enregistrée dans data/local/oracle_vm.json elle ne fait plus rien.
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$name = 'Fluxivance-VM-Oracle'
# pythonw : aucune fenêtre de console ; les erreurs imprévues vont dans le journal de la boucle.
$python = Join-Path $root 'data\local\oci-venv\Scripts\pythonw.exe'
$log = Join-Path $root 'data\local\oracle_launch.log'

if ($Action -eq 'install') {
    if (-not (Test-Path -LiteralPath $python)) {
        throw "Environnement Oracle absent : $python (voir infra/DEPLOIEMENT_GRATUIT.md)."
    }
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    $taskAction = New-ScheduledTaskAction -Execute $python -Argument '-m scripts.cloud.oracle_launch_retry' -WorkingDirectory $root
    # Durée illimitée : la boucle peut attendre la capacité pendant des jours.
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
        -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero)
    $triggers = @((New-ScheduledTaskTrigger -AtLogOn -User $identity),
                  (New-ScheduledTaskTrigger -Once -At ([DateTime]::Now.AddMinutes(1)) -RepetitionInterval (New-TimeSpan -Minutes 15)))
    $existing = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
    if ($existing) {
        if (($existing.Actions | Select-Object -First 1).Arguments -notmatch 'oracle_launch_retry') {
            throw 'Ce nom de tâche existe déjà pour un autre programme.'
        }
        Set-ScheduledTask -TaskName $name -Action $taskAction -Trigger $triggers -Settings $settings | Out-Null
        "Tâche $name mise à jour."
        return
    }
    Register-ScheduledTask -TaskName $name -Action $taskAction -Trigger $triggers -Settings $settings -User $identity -RunLevel Limited | Out-Null
    "Tâche $name installée."
    return
}
if ($Action -eq 'remove') {
    if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $name -Confirm:$false
        "Tâche $name retirée. Une boucle en cours continue jusqu'à son arrêt."
    } else { "Aucune tâche $name." }
    return
}
$task = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
if ($task) {
    $info = Get-ScheduledTaskInfo -TaskName $name
    "Tâche $name : $($task.State), dernier lancement $($info.LastRunTime), code $($info.LastTaskResult)."
} else { "Aucune tâche $name." }
$loops = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
    Where-Object CommandLine -like '*oracle_launch_retry*')
"Processus de la boucle : $($loops.Count)."
if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log -Tail 3 -Encoding utf8 }
