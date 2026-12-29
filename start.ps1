$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"

Set-Location $RootDir

Write-Host "=== OperantOS 1-Command Launcher ===" -ForegroundColor Cyan

# 1. Ensure environment files exist
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "[OK] Created .env from .env.example" -ForegroundColor Green
} else {
    Write-Host "[OK] Found .env" -ForegroundColor DarkGray
}

$FrontendEnv = Join-Path $FrontendDir ".env.local"
$FrontendEnvExample = Join-Path $FrontendDir ".env.local.example"
if (-not (Test-Path $FrontendEnv)) {
    Copy-Item $FrontendEnvExample $FrontendEnv
    Write-Host "[OK] Created frontend/.env.local from frontend/.env.local.example" -ForegroundColor Green
} else {
    Write-Host "[OK] Found frontend/.env.local" -ForegroundColor DarkGray
}

# A private signing key per machine (the API rejects empty or published keys)
$EnvText = Get-Content ".env" -Raw
if ($EnvText -match '(?m)^SECRET_KEY=(change-me[^\r\n]*)?\r?$') {
    $Bytes = New-Object byte[] 48
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($Bytes)
    $Key = [Convert]::ToBase64String($Bytes).Replace('+', '-').Replace('/', '_')
    $EnvText = $EnvText -replace '(?m)^SECRET_KEY=[^\r\n]*', "SECRET_KEY=$Key"
    [System.IO.File]::WriteAllText((Join-Path $RootDir ".env"), $EnvText)
    Write-Host "[OK] Generated a random SECRET_KEY in .env" -ForegroundColor Green
}

# 2. Ensure backend venv & frontend dependencies exist
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "[INFO] Creating backend/.venv and installing requirements..." -ForegroundColor Yellow
    Push-Location $BackendDir
    python -m venv .venv
    & $VenvPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { Pop-Location; throw "Failed to install backend requirements." }
    Pop-Location
}

$NodeModules = Join-Path $FrontendDir "node_modules"
if (-not (Test-Path $NodeModules)) {
    Write-Host "[INFO] Installing frontend npm dependencies..." -ForegroundColor Yellow
    Push-Location $FrontendDir
    npm install
    if ($LASTEXITCODE -ne 0) { Pop-Location; throw "Failed to install frontend dependencies." }
    Pop-Location
}

# 3. Start Docker Compose services and wait for Postgres healthcheck
Write-Host "[INFO] Starting PostgreSQL 16 and Redis 7 via Docker Compose..." -ForegroundColor Cyan
docker compose up -d
if ($LASTEXITCODE -ne 0) {
    throw "docker compose up -d failed. Ensure Docker Desktop is running."
}

$MaxRetries = 30
$Healthy = $false
for ($i = 1; $i -le $MaxRetries; $i++) {
    $status = (docker inspect --format "{{.State.Health.Status}}" operantos_postgres 2>$null)
    if ($status -eq "healthy") {
        $Healthy = $true
        break
    }
    Write-Host "Waiting for operantos_postgres to become healthy ($i/$MaxRetries)..." -ForegroundColor DarkGray
    Start-Sleep -Seconds 2
}

if (-not $Healthy) {
    throw "operantos_postgres did not become healthy in time. Run 'docker compose logs postgres' to inspect."
}
Write-Host "[OK] operantos_postgres is healthy" -ForegroundColor Green

# 4. Run Alembic migrations and idempotent demo seed
Push-Location $BackendDir
try {
    Write-Host "[INFO] Running Alembic database migrations..." -ForegroundColor Cyan
    & $VenvPython -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw "alembic upgrade head failed." }

    Write-Host "[INFO] Running idempotent demo seed..." -ForegroundColor Cyan
    & $VenvPython -m app.scripts.seed_demo
    if ($LASTEXITCODE -ne 0) { throw "seed_demo failed." }
} finally {
    Pop-Location
}

# 5. Launch Backend and Frontend in separate titled PowerShell windows
$BackendCmd = "`$host.UI.RawUI.WindowTitle = 'OperantOS Backend (8000)'; Set-Location '$BackendDir'; & '.\.venv\Scripts\python.exe' -m uvicorn app.main:app --reload --port 8000"
$FrontendCmd = "`$host.UI.RawUI.WindowTitle = 'OperantOS Frontend (3000)'; Set-Location '$FrontendDir'; npm run dev"

Start-Process powershell -ArgumentList @("-NoExit", "-Command", $BackendCmd) | Out-Null
Start-Process powershell -ArgumentList @("-NoExit", "-Command", $FrontendCmd) | Out-Null

Write-Host ""
Write-Host "=================================================" -ForegroundColor Green
Write-Host "  OperantOS is launching!" -ForegroundColor Green
Write-Host "  Frontend UI      : http://localhost:3000" -ForegroundColor White
Write-Host "  Backend API Docs : http://localhost:8000/docs" -ForegroundColor White
Write-Host "  Demo Login       : admin@operantos.ai / OperantOS!2026" -ForegroundColor Yellow
Write-Host "  Stop Stack       : .\stop.ps1" -ForegroundColor DarkGray
Write-Host "=================================================" -ForegroundColor Green
