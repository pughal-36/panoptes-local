#requires -Version 5.1
<#
.SYNOPSIS
    Starts Panoptes Local (PostgreSQL, FastAPI backend, and Next.js frontend).
#>
[CmdletBinding()]
param(
    [switch]$ProdFrontend
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$BackendDir = Join-Path $RepoRoot "backend"
$WebDir = Join-Path $RepoRoot "web"
$TmpDir = Join-Path $BackendDir "data\tmp"
$ComposeFile = Join-Path $RepoRoot "docker-compose.local.yml"
$EnvFile = Join-Path $RepoRoot ".env.local"
$PidsFile = Join-Path $RepoRoot ".panoptes-pids.json"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not (Test-Path $EnvFile)) {
    throw "Missing .env.local. Run .\scripts\setup-local.ps1 first."
}
if (-not (Test-Path $VenvPython)) {
    throw "Missing Python virtualenv at $VenvPython. Run .\scripts\setup-local.ps1 first."
}

function Import-DotEnv([string]$Path) {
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

Import-DotEnv $EnvFile
New-Item -ItemType Directory -Force -Path $TmpDir | Out-Null

# Check Docker daemon
& docker info --format "{{.ServerVersion}}" *> $null
if ($LASTEXITCODE -ne 0) {
    throw "Docker Desktop daemon is not running. Start Docker Desktop and retry."
}

Write-Host "==> Starting PostgreSQL (panoptes_local)..." -ForegroundColor Cyan
& docker compose -f $ComposeFile --env-file $EnvFile up -d postgres
if ($LASTEXITCODE -ne 0) { throw "Failed to start PostgreSQL container." }

$healthy = $false
for ($i = 0; $i -lt 30; $i++) {
    $status = (& docker inspect --format "{{.State.Health.Status}}" panoptes_local_postgres) 2>$null
    if ($status -eq "healthy") { $healthy = $true; break }
    Start-Sleep -Seconds 2
}
if (-not $healthy) { throw "PostgreSQL container failed health check." }

# Ensure migrations are current
Push-Location $BackendDir
try {
    & $VenvPython -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw "Alembic upgrade failed." }
} finally {
    Pop-Location
}

$backendOut = Join-Path $TmpDir "backend.stdout.log"
$backendErr = Join-Path $TmpDir "backend.stderr.log"
$frontendOut = Join-Path $TmpDir "frontend.stdout.log"
$frontendErr = Join-Path $TmpDir "frontend.stderr.log"

Write-Host "==> Starting FastAPI backend on http://localhost:8000 ..." -ForegroundColor Cyan
$backendProc = Start-Process -FilePath $VenvPython `
    -ArgumentList "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $BackendDir `
    -RedirectStandardOutput $backendOut `
    -RedirectStandardError $backendErr `
    -WindowStyle Hidden `
    -PassThru

$apiReady = $false
for ($i = 0; $i -lt 60; $i++) {
    if ($backendProc.HasExited) {
        Get-Content $backendErr -Tail 30 -ErrorAction SilentlyContinue
        throw "FastAPI backend exited unexpectedly (code $($backendProc.ExitCode))."
    }
    try {
        $resp = Invoke-RestMethod -Uri "http://localhost:8000/api/health" -TimeoutSec 3
        if ($resp.status -eq "ONLINE") {
            $apiReady = $true
            break
        }
    } catch {
        Start-Sleep -Seconds 2
    }
}
if (-not $apiReady) {
    throw "FastAPI backend did not respond on http://localhost:8000/api/health. Check $backendErr"
}

Write-Host "==> Starting Next.js frontend on http://localhost:3000 ..." -ForegroundColor Cyan
$npmArgs = if ($ProdFrontend) {
    @("run", "start", "--", "--hostname", "127.0.0.1", "--port", "3000")
} else {
    @("run", "dev", "--", "--hostname", "127.0.0.1", "--port", "3000")
}

$frontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList $npmArgs `
    -WorkingDirectory $WebDir `
    -RedirectStandardOutput $frontendOut `
    -RedirectStandardError $frontendErr `
    -WindowStyle Hidden `
    -PassThru

$webReady = $false
for ($i = 0; $i -lt 45; $i++) {
    if ($frontendProc.HasExited) {
        Get-Content $frontendErr -Tail 30 -ErrorAction SilentlyContinue
        throw "Next.js frontend exited unexpectedly (code $($frontendProc.ExitCode))."
    }
    try {
        $res = Invoke-WebRequest -Uri "http://localhost:3000" -UseBasicParsing -TimeoutSec 3
        if ($res.StatusCode -ge 200 -and $res.StatusCode -lt 400) {
            $webReady = $true
            break
        }
    } catch {
        Start-Sleep -Seconds 2
    }
}
if (-not $webReady) {
    throw "Next.js frontend did not respond on http://localhost:3000. Check $frontendErr"
}

@{
    backend_pid = $backendProc.Id
    frontend_pid = $frontendProc.Id
    started_at = (Get-Date).ToString("o")
} | ConvertTo-Json | Set-Content -Path $PidsFile -Encoding UTF8

Write-Host "`nPanoptes Local is running:" -ForegroundColor Green
Write-Host "  Frontend UI : http://localhost:3000"
Write-Host "  Backend API : http://localhost:8000"
Write-Host "  API Docs    : http://localhost:8000/docs"
Write-Host "  Health      : http://localhost:8000/api/health"
Write-Host "  Logs        : $TmpDir"
Write-Host "`nStop cleanly with: .\scripts\stop-local.ps1" -ForegroundColor Yellow
