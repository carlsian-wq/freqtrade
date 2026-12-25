# Refresh the 1-minute archive when a desk trade closes, then again after the
# forward-path horizon. Polls the running bot. Does not start or stop it.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_desk_archive_watch.ps1 -Once
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_desk_archive_watch.ps1

param(
    [switch]$Once,
    [int]$Interval = 60,
    [int]$Horizon = 0,
    [int]$Settle = 0
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectRoot "venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    Write-Error "venv python not found: $Python"
}

Set-Location $ProjectRoot
$argList = @("-m", "desk", "archive-watch", "--interval", "$Interval")
if ($Once) { $argList += "--once" }
if ($Horizon -gt 0) { $argList += @("--horizon", "$Horizon") }
if ($Settle -gt 0) { $argList += @("--settle", "$Settle") }
& $Python @argList
exit $LASTEXITCODE
