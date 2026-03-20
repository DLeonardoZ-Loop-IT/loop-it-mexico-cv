$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvPython = Join-Path $scriptDir ".venv\Scripts\python.exe"

if (-not (Test-Path $venvPython)) {
    Write-Host "No existe la venv en $scriptDir\.venv" -ForegroundColor Yellow
    Write-Host "Creala primero con: py -3 -m venv .venv" -ForegroundColor Yellow
    exit 1
}

& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -r (Join-Path $scriptDir "requirements.txt")
& $venvPython -m playwright install chromium

Write-Host "Librerias instaladas correctamente en la venv." -ForegroundColor Green
