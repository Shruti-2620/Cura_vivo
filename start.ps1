# Starts CURA (API and website together) on http://localhost:8000
Set-Location $PSScriptRoot
Write-Host "CURA is starting on http://localhost:8000  (Ctrl+C to stop)" -ForegroundColor Green
& backend\.venv\Scripts\python.exe backend\main.py
