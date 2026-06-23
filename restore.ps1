﻿﻿<#
.SYNOPSIS
    Hik Access System — Full System Restore
.DESCRIPTION
    Restores the system from a previously created backup archive.
    Supports restoring from a specific backup file or the latest backup.
#>

#Requires -RunAsAdministrator

$Script:RootDir     = Split-Path -Parent $MyInvocation.MyCommand.Path
$Script:LogFile     = Join-Path (Join-Path $Script:RootDir "logs") "restore.log"
$Script:BackupDir   = Join-Path $Script:RootDir "backups"
$Script:DcCmd       = "docker-compose"

function Write-Log   { param([string]$M,[string]$L="INFO") $ts=Get-Date -Format "yyyy-MM-dd HH:mm:ss"; $line="[$ts] [$L] $M"; Write-Host $line; Add-Content -Path $Script:LogFile -Value $line }
function Write-Info  { Write-Host $args[0] -ForegroundColor Cyan }
function Write-Success { Write-Host $args[0] -ForegroundColor Green; Write-Log $args[0] "OK" }
function Write-Error { Write-Host $args[0] -ForegroundColor Red; Write-Log $args[0] "ERROR" }

Clear-Host
Write-Host @"

╔══════════════════════════════════════════════════════╗
║              Hik Access System                      ║
║              Full System Restore                     ║
╚══════════════════════════════════════════════════════╝

"@ -ForegroundColor Cyan

$startTime = Get-Date
Write-Log "Restore initiated"

# ─── Select Backup ──────────────────────────────────────────────────────────
Write-Host "`n  ── Available Backups ──" -ForegroundColor Yellow
$backups = Get-ChildItem -Path $Script:BackupDir -Filter "hik-access-backup-*.zip" | Sort-Object LastWriteTime -Descending

if ($backups.Count -eq 0) {
    Write-Error "  No backups found in $($Script:BackupDir)"
    Write-Error "  Ensure backup files exist before running restore."
    exit 1
}

Write-Host "`n  Found $($backups.Count) backup(s):`n" -ForegroundColor Cyan
for ($i = 0; $i -lt $backups.Count; $i++) {
    $sizeMB = [math]::Round($backups[$i].Length / 1MB, 2)
    $dateStr = $backups[$i].LastWriteTime.ToString("yyyy-MM-dd HH:mm")
    Write-Host "    [$($i+1)] $($backups[$i].Name) — ${dateStr} — ${sizeMB}MB"
}

$selection = Read-Host "`n  Select backup number (default: 1)"
if ($selection -eq "" -or $selection -eq "1") { $selectedBackup = $backups[0] }
else {
    $idx = [int]$selection - 1
    if ($idx -lt 0 -or $idx -ge $backups.Count) {
        Write-Error "  Invalid selection"; exit 1
    }
    $selectedBackup = $backups[$idx]
}

Write-Info "`n  Selected: $($selectedBackup.Name)"
Write-Log "Selected backup: $($selectedBackup.FullName)"

# Confirm
$confirm = Read-Host "  This will OVERWRITE current data. Continue? (y/N)"
if ($confirm -ne "y") { Write-Log "Restore cancelled by user"; exit 0 }

# ─── Extract Backup ─────────────────────────────────────────────────────────
Write-Info "`n  [1/5] Extracting backup archive..."
$extractDir = Join-Path (Join-Path $env:TEMP "hik-access-restore") if (Test-Path $extractDir) { Remove-Item -Path $extractDir -Recurse -Force }
New-Item -ItemType Directory -Path $extractDir -Force | Out-Null

try {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::ExtractToDirectory($selectedBackup.FullName, $extractDir)
    Write-Success "  [OK] Backup extracted to $extractDir"
} catch {
    try {
        Expand-Archive -Path $selectedBackup.FullName -DestinationPath $extractDir -Force
        Write-Success "  [OK] Backup extracted (PowerShell)"
    } catch {
        Write-Error "  [FAIL] Could not extract backup: $_"
        exit 1
    }
}

# ─── Stop Services ──────────────────────────────────────────────────────────
Write-Info "`n  [2/5] Stopping services before restore..."
try {
    & $Script:DcCmd down --timeout 15 2>&1 | Out-Null
    Write-Success "  [OK] Services stopped"
} catch {
    Write-Log "Could not stop Docker services (continuing anyway): $_" "WARN"
}
Start-Sleep -Seconds 3

# ─── Restore Database ──────────────────────────────────────────────────────
Write-Info "  [3/5] Restoring database..."
$dbDir = Join-Path (Join-Path $extractDir "database") $sqlDump = Join-Path (Join-Path $dbDir "hikaccess.sql") $sqliteFile = Join-Path (Join-Path $dbDir "hikaccess.db") if (Test-Path $sqlDump) {
    # Restore from SQL dump via Docker
    try {
        & $Script:DcCmd up -d db 2>&1 | Out-Null
        Write-Info "    Waiting for PostgreSQL to start..."
        Start-Sleep -Seconds 10
        $containerId = & docker ps --filter name=db --format "{{.ID}}" 2>$null
        if ($containerId) {
            # Drop and recreate
            Get-Content $sqlDump | & docker exec -i $containerId psql -U hikaccess -d hikaccess 2>$null
            if ($LASTEXITCODE -eq 0) {
                Write-Success "  [OK] PostgreSQL restored from SQL dump"
            } else {
                Write-Log "SQL restore may have had errors" "WARN"
            }
        }
    } catch {
        Write-Log "PostgreSQL restore failed: $_" "ERROR"
    }
} elseif (Test-Path $sqliteFile) {
    # Restore SQLite file
    $destDb = Join-Path (Join-Path $Script:RootDir "hikaccess.db") Copy-Item -Path $sqliteFile -Destination $destDb -Force
    Write-Success "  [OK] SQLite database restored"
} else {
    Write-Log "No database backup found in archive" "WARN"
}

# ─── Restore Uploads ────────────────────────────────────────────────────────
Write-Info "  [4/5] Restoring uploaded files..."
$uploadsSrc = Join-Path (Join-Path $extractDir "uploads") if (Test-Path $uploadsSrc) {
    $dest = Join-Path (Join-Path $Script:RootDir "uploads") if (Test-Path $dest) { Remove-Item -Path $dest -Recurse -Force }
    Copy-Item -Path $uploadsSrc -Destination $dest -Recurse -Force
    $count = (Get-ChildItem -Path $dest -Recurse -File).Count
    Write-Success "  [OK] $count uploaded files restored"
} else {
    Write-Log "No uploads in backup archive" "INFO"
}

# ─── Restore Configuration ─────────────────────────────────────────────────
Write-Info "  [5/5] Restoring configuration files..."
$cfgSrc = Join-Path (Join-Path $extractDir "config") if (Test-Path $cfgSrc) {
    $cfgFiles = Get-ChildItem -Path $cfgSrc -File
    foreach ($file in $cfgFiles) {
        $dest = Join-Path (Join-Path $Script:RootDir $file.Name) Copy-Item -Path $file.FullName -Destination $dest -Force
        Write-Log "Restored: $($file.Name)" "OK"
    }
    Write-Success "  [OK] $($cfgFiles.Count) configuration files restored"
} else {
    Write-Log "No configuration files in backup archive" "WARN"
}

# ─── Cleanup ────────────────────────────────────────────────────────────────
Remove-Item -Path $extractDir -Recurse -Force -ErrorAction SilentlyContinue

# ─── Start Services ─────────────────────────────────────────────────────────
Write-Info "`n  Starting services after restore..."
try {
    & $Script:DcCmd up -d 2>&1 | Out-Null
    Write-Success "  [OK] Services restarted"
} catch {
    Write-Error "  [FAIL] Could not start services: $_"
}

# ─── Verification ───────────────────────────────────────────────────────────
Write-Info "`n  Verifying restoration..."
Start-Sleep -Seconds 10
$verified = $false
try {
    $r = Invoke-WebRequest -Uri "http://localhost:8000/dashboard" -TimeoutSec 15 -UseBasicParsing -ErrorAction Stop
    if ($r.StatusCode -eq 200) {
        Write-Success "  [OK] Dashboard is responding after restore"
        $verified = $true
    }
} catch {
    Write-Error "  [FAIL] Dashboard not responding after restore"
}

# ─── Summary ────────────────────────────────────────────────────────────────
$duration = [math]::Round(((Get-Date) - $startTime).TotalSeconds, 1)
Write-Host "`n  ── Restore Complete ──" -ForegroundColor Green
Write-Host "  Backup  : $($selectedBackup.Name)" -ForegroundColor Cyan
Write-Host "  Duration: ${duration}s" -ForegroundColor Cyan
Write-Host "  Dashboard: http://localhost:8000/dashboard" -ForegroundColor Cyan
Write-Host "  Log     : $($Script:LogFile)" -ForegroundColor Cyan

Write-Log "Restore completed in ${duration}s from $($selectedBackup.Name)" "OK"

if (-not $verified) {
    Write-Host "`n  ⚠ Dashboard is not responding. Try: .\start.ps1" -ForegroundColor Yellow
    exit 1
}
