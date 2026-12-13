# install_hl_1m_archive_task.ps1
# Registers a current-user Task Scheduler job: daily Hyperliquid 1-minute archive
# for the desk pair whitelist.
#
# Default schedule: every day at 04:20 local time (after the other bot's 04:10 job).
# Install on BOT-HOUSE only. Do not install on CODE-HOUSE.
#
#   powershell -ExecutionPolicy Bypass -File scripts\install_hl_1m_archive_task.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\install_hl_1m_archive_task.ps1 -Time 04:20
#   powershell -ExecutionPolicy Bypass -File scripts\install_hl_1m_archive_task.ps1 -Uninstall

param(
    [string]$Time = "04:20",
    [string]$TaskName = "Desk_HL_1m_Archive",
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Launcher = Join-Path $ProjectRoot "scripts\hl_1m_archive.ps1"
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

$trLine = "$PowerShellExe -NoProfile -ExecutionPolicy Bypass -File `"$Launcher`""

Write-Host "Installing Task Scheduler job..."
Write-Host "  Name:   $TaskName"
Write-Host "  When:   every day at $Time (local time)"
Write-Host "  Action: scripts\hl_1m_archive.ps1"
Write-Host "  TR:     $trLine"
Write-Host ""

$psi = @(
    "/Create"
    "/TN", $TaskName
    "/SC", "DAILY"
    "/ST", $Time
    "/RL", "LIMITED"
    "/F"
    "/TR", $trLine
)
& schtasks.exe @psi
if ($LASTEXITCODE -ne 0) {
    Write-Host "schtasks failed (exit $LASTEXITCODE). Try an elevated prompt if access is denied."
    exit $LASTEXITCODE
}

$task = Get-ScheduledTask -TaskName $TaskName
$task.Settings.StartWhenAvailable = $true
$task.Settings.DisallowStartIfOnBatteries = $false
$task.Settings.StopIfGoingOnBatteries = $false
Set-ScheduledTask -InputObject $task | Out-Null

Write-Host ""
Write-Host "Installed."
Write-Host "  List:    schtasks /Query /TN $TaskName /V /FO LIST"
Write-Host "  Run now: schtasks /Run /TN $TaskName"
Write-Host "  Remove:  powershell -ExecutionPolicy Bypass -File scripts\install_hl_1m_archive_task.ps1 -Uninstall"
