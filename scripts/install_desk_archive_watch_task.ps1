# install_desk_archive_watch_task.ps1
# Registers a Task Scheduler job that polls closed desk trades every minute
# and refreshes that coin's 1-minute archive (again after the 30 minute
# forward horizon). Install on BOT-HOUSE only. Do not install on CODE-HOUSE.
#
#   powershell -ExecutionPolicy Bypass -File scripts\install_desk_archive_watch_task.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\install_desk_archive_watch_task.ps1 -RunAsSystem
#   powershell -ExecutionPolicy Bypass -File scripts\install_desk_archive_watch_task.ps1 -Uninstall

param(
    [int]$EveryMinutes = 1,
    [string]$TaskName = "Desk_Archive_Watch",
    [switch]$RunAsSystem,
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Launcher = Join-Path $ProjectRoot "scripts\run_desk_archive_watch.ps1"
$PowerShellExe = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"

if (-not (Test-Path $Launcher)) {
    Write-Error "Launcher not found: $Launcher"
}
if ($EveryMinutes -lt 1) {
    Write-Error "EveryMinutes must be at least 1"
}

if ($Uninstall) {
    $query = schtasks /Query /TN $TaskName 2>$null
    if ($LASTEXITCODE -eq 0) {
        schtasks /Delete /TN $TaskName /F | Out-Null
        Write-Host "Removed scheduled task: $TaskName"
    } else {
        Write-Host "Task not found: $TaskName"
    }
    exit 0
}

$launchArgs = "-NoProfile -ExecutionPolicy Bypass -File `"$Launcher`" -Once"
$trLine = "$PowerShellExe $launchArgs"

Write-Host "Installing Task Scheduler job..."
Write-Host "  Name:   $TaskName"
Write-Host "  When:   every $EveryMinutes minute(s)"
Write-Host "  Action: scripts\run_desk_archive_watch.ps1 -Once"
Write-Host "  User:   $(if ($RunAsSystem) { 'SYSTEM (no login needed)' } else { "$env:USERDOMAIN\$env:USERNAME (interactive)" })"
Write-Host ""

$psi = @(
    "/Create"
    "/TN", $TaskName
    "/SC", "MINUTE"
    "/MO", "$EveryMinutes"
    "/RL", "LIMITED"
    "/F"
    "/TR", $trLine
)
if ($RunAsSystem) {
    $psi += @("/RU", "SYSTEM")
}
& schtasks.exe @psi
if ($LASTEXITCODE -ne 0) {
    Write-Host "schtasks failed (exit $LASTEXITCODE). Try an elevated prompt if access is denied."
    exit $LASTEXITCODE
}

$task = Get-ScheduledTask -TaskName $TaskName
$task.Settings.StartWhenAvailable = $true
$task.Settings.DisallowStartIfOnBatteries = $false
$task.Settings.StopIfGoingOnBatteries = $false
$task.Settings.ExecutionTimeLimit = "PT10M"
$task.Settings.MultipleInstances = "IgnoreNew"
$task.Settings.Hidden = $true
Set-ScheduledTask -InputObject $task | Out-Null

Write-Host ""
Write-Host "Installed."
Write-Host "  Once:    .\venv\Scripts\python.exe -m desk archive-watch --once"
Write-Host "  List:    schtasks /Query /TN $TaskName /V /FO LIST"
Write-Host "  Run now: schtasks /Run /TN $TaskName"
Write-Host "  Remove:  powershell -ExecutionPolicy Bypass -File scripts\install_desk_archive_watch_task.ps1 -Uninstall"
