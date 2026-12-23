# Deterministic 60s setup trigger -> user_data\desk\hotlist.json.
#
# DISABLED by default. It is built for the "more runs per day" experiment and
# should only run once the hourly-window experiment has been evaluated:
#
#   $env:DESK_TRIGGER_ENABLED = "1"      # the switch
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_desk_trigger.ps1 -Once
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_desk_trigger.ps1
#
# A desk cycle reads the hotlist first and reviews those pairs with the fade
# off (the trigger already picked the side).

param(
    [switch]$Once,
    [int]$Interval = 60
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectRoot "venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    Write-Error "venv python not found: $Python"
}

Set-Location $ProjectRoot
$argList = @("-m", "desk", "trigger", "--watchlist", "--interval", "$Interval")
if ($Once) { $argList += "--once" }
& $Python @argList
exit $LASTEXITCODE
