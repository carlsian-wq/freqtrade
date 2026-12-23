# Gate + cycle runner for the market-anchored schedule.
# Runs a desk cycle only when the current time matches a scan window
# (US pre/post open, Tokyo post open, Tokyo Monday pre open), in Pacific time.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_desk_schedule.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_desk_schedule.ps1 -Submit

param(
    [switch]$Submit
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectRoot "venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    Write-Error "venv python not found: $Python"
}

Set-Location $ProjectRoot
# Scheduled runs stay out of the app's session lists; manual runs are visible.
$env:DESK_ARCHIVE_SESSIONS = "1"
# Journal the cycle as scheduled so it is distinguishable from a manual run.
$env:DESK_RUN_SOURCE = "scheduled"
$argList = @("-m", "desk", "schedule", "--run", "--refresh", "--ensure-agents", "--hourly")
if ($Submit) { $argList += "--submit" }
& $Python @argList
exit $LASTEXITCODE
