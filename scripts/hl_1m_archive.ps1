# Daily Hyperliquid 1-minute candle archive for the desk pair whitelist.
# Analysis files only. Does not start or stop the trading bot.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\hl_1m_archive.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\hl_1m_archive.ps1 -DryRun

param(
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectRoot "venv\Scripts\python.exe"
$Script = Join-Path $ProjectRoot "scripts\hl_1m_archive.py"

if (-not (Test-Path $Python)) {
    Write-Error "venv python not found: $Python"
}
if (-not (Test-Path $Script)) {
    Write-Error "archive script not found: $Script"
}

Set-Location $ProjectRoot
$argList = @($Script)
if ($DryRun) {
    $argList += "--dry-run"
}
& $Python @argList
exit $LASTEXITCODE
