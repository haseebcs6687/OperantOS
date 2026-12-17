$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RootDir

Write-Host "Stopping OperantOS Docker containers (PostgreSQL & Redis)..." -ForegroundColor Cyan
docker compose down
if ($LASTEXITCODE -ne 0) {
    Write-Warning "docker compose down returned a non-zero exit code."
} else {
    Write-Host "[OK] Docker containers stopped." -ForegroundColor Green
}

Write-Host "Please close the 'OperantOS Backend (8000)' and 'OperantOS Frontend (3000)' PowerShell windows (or press Ctrl+C in each)." -ForegroundColor Yellow
