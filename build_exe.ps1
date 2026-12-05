$ErrorActionPreference = "Stop"

$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Error "No se encontro el entorno virtual en .venv. Cree el venv e instale requirements.txt primero."
}

Write-Host "Compilando RevisorEquipo.exe portable (Windows x64)..." -ForegroundColor Cyan

& $venvPython -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name RevisorEquipo `
    --paths src `
    run_app.py

if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

$exePath = Join-Path $PSScriptRoot "dist\RevisorEquipo.exe"
if (Test-Path $exePath) {
    $info = Get-Item $exePath
    $mb = [math]::Round($info.Length / 1MB, 2)
    Write-Host "Compilacion exitosa: $exePath ($mb MB)" -ForegroundColor Green
} else {
    Write-Error "No se genero dist\RevisorEquipo.exe"
}
