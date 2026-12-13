# install_desk_cycle_task.ps1
# Registers a Task Scheduler job that checks the market-anchored scan schedule
# every N minutes and runs a desk cycle when a scan window matches.
#
# Windows (Pacific): US open -1h, US open +1h on weekdays; Tokyo open +1h on
# Tokyo weekdays; Tokyo Monday open -1h on Sunday. DST is handled in code.
#
# Default: every 15 minutes, current user. Add -RunAsSystem (elevated) to run
# with no user logged on. Install on BOT-HOUSE only.
#
#   powershell -ExecutionPolicy Bypass -File scripts\install_desk_cycle_task.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\install_desk_cycle_task.ps1 -RunAsSystem
#   powershell -ExecutionPolicy Bypass -File scripts\install_desk_cycle_task.ps1 -RunAsSystem -Submit
#   powershell -ExecutionPolicy Bypass -File scripts\install_desk_cycle_task.ps1 -Uninstall

param(
    [int]$EveryMinutes = 15,
    [string]$TaskName = "Desk_Cycle",
    [switch]$Submit,
    [switch]$RunAsSystem,
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Launcher = Join-Path $ProjectRoot "scripts\run_desk_schedule.ps1"
$PowerShellExe = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"

if (-not (Test-Path $Launcher)) {
    Write-Error "Launcher not found: $Launcher"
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

$launchArgs = "-NoProfile -ExecutionPolicy Bypass -File `"$Launcher`""
if ($Submit) { $launchArgs += " -Submit" }
$trLine = "$PowerShellExe $launchArgs"

Write-Host "Installing Task Scheduler job..."
Write-Host "  Name:   $TaskName"
Write-Host "  When:   every $EveryMinutes minutes (runs only inside a scan window)"
Write-Host "  Action: scripts\run_desk_schedule.ps1$(if ($Submit) { ' -Submit' })"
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
$task.Settings.ExecutionTimeLimit = "PT3H"
$task.Settings.MultipleInstances = "IgnoreNew"
Set-ScheduledTask -InputObject $task | Out-Null

Write-Host ""
Write-Host "Installed."
Write-Host "  Upcoming windows: .\venv\Scripts\python.exe -m desk schedule --list"
Write-Host "  List task:        schtasks /Query /TN $TaskName /V /FO LIST"
Write-Host "  Run now:          schtasks /Run /TN $TaskName"
Write-Host "  Remove:           powershell -ExecutionPolicy Bypass -File scripts\install_desk_cycle_task.ps1 -Uninstall"
