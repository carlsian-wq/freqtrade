# Automated desk cycle: refresh candles, scan the watchlist, review candidates.
# Install the schedule with scripts\install_desk_cycle_task.ps1.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_desk_cycle.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_desk_cycle.ps1 -Submit

param(
    [switch]$Submit,
    [switch]$Json
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectRoot "venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    Write-Error "venv python not found: $Python"
}

Set-Location $ProjectRoot
# Journal the cycle as scheduled so it is distinguishable from a manual run.
$env:DESK_RUN_SOURCE = "scheduled"
$argList = @("-m", "desk", "cycle", "--watchlist", "--refresh")
if ($Submit) { $argList += "--submit" }
if ($Json) { $argList += "--json" }
& $Python @argList
exit $LASTEXITCODE
