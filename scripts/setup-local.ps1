#requires -Version 5.1
<#
.SYNOPSIS
    Prepares the Panoptes Local Windows 11 environment.
.DESCRIPTION
    Checks prerequisites (Python 3.12+, Node.js/npm, Docker Desktop), generates
    .env.local with independent local secrets if missing, prepares backend/data/
    storage, installs Python and Node dependencies, starts PostgreSQL via Docker
    Compose, runs Alembic migrations, seeds PCR 2011 rules & demo accounts, and
    pre-warms EasyOCR CPU weights.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$BackendDir = Join-Path $RepoRoot "backend"
$WebDir = Join-Path $RepoRoot "web"
$DataDir = Join-Path $BackendDir "data"
$ComposeFile = Join-Path $RepoRoot "docker-compose.local.yml"
$EnvFile = Join-Path $RepoRoot ".env.local"
$EnvExample = Join-Path $RepoRoot ".env.local.example"

function Write-Step([string]$Message) {
    Write-Host "`n==> $Message" -ForegroundColor Cyan
}

function New-RandomHex([int]$ByteCount = 32) {
    $bytes = New-Object byte[] $ByteCount
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $rng.GetBytes($bytes)
    } finally {
        $rng.Dispose()
    }
    return ([System.BitConverter]::ToString($bytes) -replace "-", "").ToLowerInvariant()
}

function Import-DotEnv([string]$Path) {
    if (-not (Test-Path $Path)) { return }
    Get-Content $Path | ForEach-Object {
        $line = $_.Trim()
        if (-not $line -or $line.StartsWith("#")) { return }
        $idx = $line.IndexOf("=")
        if ($idx -lt 1) { return }
        $key = $line.Substring(0, $idx).Trim()
        $val = $line.Substring($idx + 1).Trim()
        [Environment]::SetEnvironmentVariable($key, $val, "Process")
    }
}

Write-Step "1/8 Checking Windows prerequisites"
foreach ($cmd in @("python", "node", "npm", "docker")) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        throw "Required tool '$cmd' was not found in PATH. Please install it before running setup."
    }
}

$pyVer = (& python --version) 2>&1
$nodeVer = (& node --version) 2>&1
$npmVer = (& npm --version) 2>&1
Write-Host "Python: $pyVer | Node: $nodeVer | npm: $npmVer"

try {
    $dockerVer = (& docker info --format "{{.ServerVersion}}") 2>&1
    if ($LASTEXITCODE -ne 0) { throw "Docker daemon not reachable" }
    Write-Host "Docker Engine: $dockerVer"
} catch {
    throw "Docker Desktop daemon is not running. Please open Docker Desktop, wait until it shows 'Engine running', and re-run .\scripts\setup-local.ps1."
}

Write-Step "2/8 Configuring local environment files"
if (-not (Test-Path $EnvFile)) {
    if (-not (Test-Path $EnvExample)) {
        throw "Missing .env.local.example at $EnvExample"
    }
    $pgPass = New-RandomHex 16
    $authSecret = New-RandomHex 32
    $demoCitizenPass = "PanoptesDemo#2026"
    $demoInspectorPass = "PanoptesInsp#2026"

    $content = Get-Content $EnvExample -Raw
    $content = $content.Replace("replace-with-local-postgres-password", $pgPass)
    $content = $content.Replace("replace-with-64-char-hex-secret", $authSecret)
    $content = $content.Replace("replace-with-demo-citizen-password", $demoCitizenPass)
    $content = $content.Replace("replace-with-demo-inspector-password", $demoInspectorPass)
    Set-Content -Path $EnvFile -Value $content -Encoding UTF8
    Write-Host "Generated $EnvFile with independent local secrets."
} else {
    Write-Host "Using existing $EnvFile."
}

Import-DotEnv $EnvFile

$WebEnvFile = Join-Path $WebDir ".env.local"
if (-not (Test-Path $WebEnvFile)) {
    $apiUrl = if ($env:NEXT_PUBLIC_API_URL) { $env:NEXT_PUBLIC_API_URL } else { "http://localhost:8000" }
    Set-Content -Path $WebEnvFile -Value "NEXT_PUBLIC_API_URL=$apiUrl`r`n" -Encoding UTF8
    Write-Host "Created $WebEnvFile."
}

Write-Step "3/8 Preparing local storage directories under backend/data"
foreach ($sub in @("models", "uploads", "reports", "tmp")) {
    New-Item -ItemType Directory -Force -Path (Join-Path $DataDir $sub) | Out-Null
}
New-Item -ItemType Directory -Force -Path (Join-Path $RepoRoot "backups") | Out-Null

Write-Step "4/8 Setting up Python virtual environment & installing backend dependencies"
$VenvDir = Join-Path $BackendDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    & python -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) { throw "Failed to create Python virtual environment." }
}

& $VenvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "Failed to upgrade pip." }

& $VenvPython -m pip install -r (Join-Path $BackendDir "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Failed to install backend/requirements.txt." }

$DevReqs = Join-Path $BackendDir "requirements-dev.txt"
if (Test-Path $DevReqs) {
    & $VenvPython -m pip install -r $DevReqs
    if ($LASTEXITCODE -ne 0) { throw "Failed to install backend/requirements-dev.txt." }
}

Write-Step "5/8 Installing Next.js frontend dependencies"
Push-Location $WebDir
try {
    if (Test-Path (Join-Path $WebDir "package-lock.json")) {
        & npm ci
    } else {
        & npm install
    }
    if ($LASTEXITCODE -ne 0) { throw "npm install failed." }
} finally {
    Pop-Location
}

Write-Step "6/8 Starting local PostgreSQL container and waiting for health check"
& docker compose -f $ComposeFile --env-file $EnvFile up -d postgres
if ($LASTEXITCODE -ne 0) { throw "Failed to start Docker PostgreSQL." }

$healthy = $false
for ($i = 0; $i -lt 30; $i++) {
    $status = (& docker inspect --format "{{.State.Health.Status}}" panoptes_local_postgres) 2>$null
    if ($status -eq "healthy") {
        $healthy = $true
        break
    }
    Start-Sleep -Seconds 2
}
if (-not $healthy) {
    throw "PostgreSQL container did not become healthy within 60 seconds."
}
Write-Host "PostgreSQL container 'panoptes_local_postgres' is healthy."

Write-Step "7/8 Running Alembic migrations and seeding database"
Push-Location $BackendDir
try {
    & $VenvPython -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw "Alembic migration failed." }

    & $VenvPython -m app.db.seed
    if ($LASTEXITCODE -ne 0) { throw "Database seeding failed." }
} finally {
    Pop-Location
}

Write-Step "8/8 Preparing EasyOCR CPU model weights in backend/data/models"
Push-Location $BackendDir
try {
    & $VenvPython -c "from app.services.ocr import init_ocr_engine, ocr_engine_name; r = init_ocr_engine(); assert r is not None, 'EasyOCR failed to initialize'; print('Verified:', ocr_engine_name)"
    if ($LASTEXITCODE -ne 0) { throw "EasyOCR CPU initialization check failed." }
} finally {
    Pop-Location
}

Write-Host "`nSetup complete! Run .\scripts\start-local.ps1 to launch Panoptes locally." -ForegroundColor Green
