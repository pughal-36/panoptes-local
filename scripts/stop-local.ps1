#requires -Version 5.1
<#
.SYNOPSIS
    Stops Panoptes Local processes without deleting PostgreSQL data.
#>
[CmdletBinding()]
param(
    [switch]$KeepDatabase
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ComposeFile = Join-Path $RepoRoot "docker-compose.local.yml"
$EnvFile = Join-Path $RepoRoot ".env.local"
$PidsFile = Join-Path $RepoRoot ".panoptes-pids.json"

function Stop-ProcessTree([int]$ProcessId, [string]$Label) {
    if ($ProcessId -le 0) { return }
    $proc = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
    if ($null -ne $proc) {
        Write-Host "Stopping $Label (PID $ProcessId)..." -ForegroundColor Cyan
        & taskkill /PID $ProcessId /T /F *> $null
    }
}

if (Test-Path $PidsFile) {
    try {
        $info = Get-Content $PidsFile -Raw | ConvertFrom-Json
        if ($info.frontend_pid) { Stop-ProcessTree ([int]$info.frontend_pid) "Next.js frontend" }
        if ($info.backend_pid) { Stop-ProcessTree ([int]$info.backend_pid) "FastAPI backend" }
    } catch {
        Write-Warning "Could not parse $PidsFile cleanly: $_"
    }
    Remove-Item $PidsFile -Force -ErrorAction SilentlyContinue
} else {
    Write-Host "No .panoptes-pids.json file found; checking local listeners on ports 3000 and 8000..." -ForegroundColor Yellow
    foreach ($port in @(3000, 8000)) {
        $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
        foreach ($c in $conns) {
            Stop-ProcessTree $c.OwningProcess "Port $port listener"
        }
    }
}

if (-not $KeepDatabase) {
    if (Test-Path $EnvFile) {
        Write-Host "Stopping PostgreSQL container (preserving volume 'panoptes_local_pgdata')..." -ForegroundColor Cyan
        & docker compose -f $ComposeFile --env-file $EnvFile stop postgres
    } else {
        & docker stop panoptes_local_postgres 2>$null | Out-Null
    }
}

Write-Host "Panoptes Local stopped. Persistent database volume and backend/data files are preserved." -ForegroundColor Green
