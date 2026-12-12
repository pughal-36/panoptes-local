#requires -Version 5.1
<#
.SYNOPSIS
    Creates a timestamped PostgreSQL backup of panoptes_local.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$EnvFile = Join-Path $RepoRoot ".env.local"
$BackupDir = Join-Path $RepoRoot "backups"

if (-not (Test-Path $EnvFile)) {
    throw "Missing .env.local. Run .\scripts\setup-local.ps1 first."
}

Get-Content $EnvFile | ForEach-Object {
    $line = $_.Trim()
    if (-not $line -or $line.StartsWith("#")) { return }
    $idx = $line.IndexOf("=")
    if ($idx -lt 1) { return }
    $key = $line.Substring(0, $idx).Trim()
    $val = $line.Substring($idx + 1).Trim()
    [Environment]::SetEnvironmentVariable($key, $val, "Process")
}

$running = (& docker inspect --format "{{.State.Running}}" panoptes_local_postgres) 2>$null
if ($running -ne "true") {
    throw "Container 'panoptes_local_postgres' is not running. Start it with: docker compose -f docker-compose.local.yml --env-file .env.local up -d postgres"
}

New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$pgDb = if ($env:POSTGRES_DB) { $env:POSTGRES_DB } else { "panoptes_local" }
$pgUser = if ($env:POSTGRES_USER) { $env:POSTGRES_USER } else { "panoptes" }
$outFile = Join-Path $BackupDir "${pgDb}_${stamp}.sql"

Write-Host "==> Backing up database '$pgDb' to $outFile ..." -ForegroundColor Cyan
& docker exec panoptes_local_postgres pg_dump -U $pgUser -d $pgDb --clean --if-exists | Out-File -FilePath $outFile -Encoding utf8
if ($LASTEXITCODE -ne 0) {
    throw "pg_dump failed with exit code $LASTEXITCODE."
}

$fileInfo = Get-Item $outFile
if ($fileInfo.Length -eq 0) {
    throw "Backup file $outFile is empty."
}

Write-Host "Backup created successfully ($($fileInfo.Length) bytes): $outFile" -ForegroundColor Green
Write-Host "To restore later:"
Write-Host "  Get-Content `"$outFile`" | docker exec -i panoptes_local_postgres psql -U $pgUser -d $pgDb"
