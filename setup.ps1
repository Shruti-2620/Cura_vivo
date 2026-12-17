# One-time setup for CURA on Windows. Safe to run again.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Invoke-Step($Name, [scriptblock]$Work) {
    Write-Host "`n$Name" -ForegroundColor Green
    & $Work
    if ($LASTEXITCODE) { throw "$Name failed." }
}

if (-not (Test-Path "backend\.venv")) { Invoke-Step "Creating the Python environment" { python -m venv backend\.venv } }
$py = "backend\.venv\Scripts\python.exe"
Invoke-Step "Installing Python packages" { & $py -m pip install -q -r backend\requirements.txt }
Invoke-Step "Checking backend\.env" { & $py backend\setup_env.py }
Invoke-Step "Installing frontend packages" { npm install --prefix frontend --no-audit --no-fund --maxsockets 4 }
Invoke-Step "Building the frontend" { npm run build --prefix frontend }

Write-Host "`nAdding demo data" -ForegroundColor Green
& $py backend\seed.py
if ($LASTEXITCODE) { Write-Host "Existing data was kept." }

Write-Host "`nReady. Start CURA with: .\start.ps1" -ForegroundColor Green
exit 0
