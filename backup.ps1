﻿﻿<#
.SYNOPSIS
    Hik Access System -- Full System Backup
.DESCRIPTION
    Creates a timestamped backup archive containing:
    - PostgreSQL database dump (via pg_dump in Docker)
    - Uploaded employee photos (uploads/ directory)
    - Configuration files (.env, docker-compose.yml)
    - Log files
    - Documentation (docs/ directory)
#>

#Requires -RunAsAdministrator

$Script:RootDir     = Split-Path -Parent $MyInvocation.MyCommand.Path
$Script:LogDir      = Join-Path $Script:RootDir "logs"
$Script:BackupDir   = Join-Path $Script:RootDir "backups"
$Script:LogFile     = Join-Path $Script:LogDir "backup.log"
$Script:Timestamp   = Get-Date -Format "yyyyMMdd-HHmmss"
$Script:BackupName  = "hik-access-backup-$($Script:Timestamp)"
$Script:BackupPath  = Join-Path $Script:BackupDir "$($Script:BackupName).zip"
$Script:TempDir     = Join-Path $env:TEMP $Script:BackupName

function Write-Log {
    param([string]$M, [string]$L = "INFO")
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$ts] [$L] $M"
    Write-Host $line
    Add-Content -Path $Script:LogFile -Value $line
}
function Write-Info    { Write-Host $args[0] -ForegroundColor Cyan }
function Write-Success { Write-Host $args[0] -ForegroundColor Green; Write-Log $args[0] "OK" }

Clear-Host
Write-Host @"

+======================================================+
|              Hik Access System                      |
|              Full System Backup                      |
+======================================================+

"@ -ForegroundColor Cyan

$startTime = Get-Date
Write-Log "Backup started: $($Script:BackupName)"

# Ensure backups directory
if (-not (Test-Path $Script:BackupDir)) { New-Item -ItemType Directory -Path $Script:BackupDir -Force | Out-Null }

# Clean temp if exists
if (Test-Path $Script:TempDir) { Remove-Item -Path $Script:TempDir -Recurse -Force }
New-Item -ItemType Directory -Path $Script:TempDir -Force | Out-Null

# --- 1. Database Dump ------------------------------------------------------
Write-Info "`n  [1/5] Backing up PostgreSQL database..."
$dbDir = Join-Path $Script:TempDir "database"
New-Item -ItemType Directory -Path $dbDir -Force | Out-Null

$dbDumped = $false
try {
    $containerId = & docker ps --filter name=db --format "{{.ID}}" 2>$null
    if ($containerId) {
        $dbDumpFile = Join-Path $dbDir "hikaccess.sql"
        & docker exec $containerId pg_dump -U hikaccess hikaccess | Out-File -FilePath $dbDumpFile -Encoding UTF8 -Force
        if ($LASTEXITCODE -eq 0 -and (Test-Path $dbDumpFile) -and ((Get-Item $dbDumpFile).Length -gt 0)) {
            $sizeKB = [math]::Round((Get-Item $dbDumpFile).Length / 1KB, 1)
            Write-Success "  [OK] PostgreSQL dump created ($sizeKB KB)"
            $dbDumped = $true
        } else {
            Write-Log "pg_dump succeeded but file may be empty" "WARN"
        }
    }
} catch {
    Write-Log "Docker pg_dump failed: $_" "WARN"
}

if (-not $dbDumped) {
    $sqlitePath = Join-Path $Script:RootDir "hikaccess.db"
    if (Test-Path $sqlitePath) {
        $dest = Join-Path $dbDir "hikaccess.db"
        Copy-Item -Path $sqlitePath -Destination $dest -Force
        $sizeKB = [math]::Round((Get-Item $sqlitePath).Length / 1KB, 1)
        Write-Success "  [OK] SQLite database backed up ($sizeKB KB)"
        $dbDumped = $true
    }
}

if (-not $dbDumped) {
    Write-Log "No database file found to backup" "WARN"
}

# --- 2. Uploaded Files -----------------------------------------------------
Write-Info "  [2/5] Backing up uploaded employee photos..."
$uploadsDir = Join-Path $Script:RootDir "uploads"
if (Test-Path $uploadsDir) {
    $dest = Join-Path $Script:TempDir "uploads"
    Copy-Item -Path $uploadsDir -Destination $dest -Recurse -Force
    $count = (Get-ChildItem -Path $dest -Recurse -File).Count
    Write-Success "  [OK] $count uploaded files backed up"
} else {
    Write-Log "No uploads directory found, skipping" "INFO"
}

# --- 3. Configuration Files -------------------------------------------------
Write-Info "  [3/5] Backing up configuration..."
$cfgDir = Join-Path $Script:TempDir "config"
New-Item -ItemType Directory -Path $cfgDir -Force | Out-Null

$configFiles = @(
    ".env", ".env.example", "docker-compose.yml", "Dockerfile",
    "alembic.ini", "requirements.txt"
)
$copiedCfg = 0
foreach ($file in $configFiles) {
    $src = Join-Path $Script:RootDir $file
    if (Test-Path $src) {
        $dest = Join-Path $cfgDir $file
        Copy-Item -Path $src -Destination $dest -Force
        $copiedCfg++
    }
}
Write-Success "  [OK] $copiedCfg configuration files backed up"

# --- 4. Log Files ----------------------------------------------------------
Write-Info "  [4/5] Backing up logs..."
if (Test-Path $Script:LogDir) {
    $dest = Join-Path $Script:TempDir "logs"
    Copy-Item -Path $Script:LogDir -Destination $dest -Recurse -Force
    $count = (Get-ChildItem -Path $dest -Recurse -File).Count
    Write-Success "  [OK] $count log files backed up"
} else {
    Write-Log "No logs directory found" "INFO"
}

# --- 5. Documentation ------------------------------------------------------
Write-Info "  [5/5] Backing up documentation..."
$docsDir = Join-Path $Script:RootDir "docs"
if (Test-Path $docsDir) {
    $dest = Join-Path $Script:TempDir "docs"
    Copy-Item -Path $docsDir -Destination $dest -Recurse -Force
    $count = (Get-ChildItem -Path $dest -Recurse -File).Count
    Write-Success "  [OK] $count documentation files backed up"
} else {
    Write-Log "No docs directory found" "INFO"
}

# --- Create Archive ---------------------------------------------------------
Write-Info "`n  Creating backup archive..."
try {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::CreateFromDirectory($Script:TempDir, $Script:BackupPath)
    $sizeMB = [math]::Round((Get-Item $Script:BackupPath).Length / 1MB, 2)
    Write-Success "  [OK] Backup archive created: $($Script:BackupName).zip ($sizeMB MB)"
} catch {
    Write-Log "Failed to create ZIP archive: $_" "ERROR"
    try {
        Compress-Archive -Path "$($Script:TempDir)\*" -DestinationPath $Script:BackupPath -Force
        $sizeMB = [math]::Round((Get-Item $Script:BackupPath).Length / 1MB, 2)
        Write-Success "  [OK] Backup archive created (PowerShell): $($Script:BackupName).zip ($sizeMB MB)"
    } catch {
        Write-Error "  [FAIL] Could not create backup archive: $_"
        exit 1
    }
}

# --- Cleanup ----------------------------------------------------------------
Remove-Item -Path $Script:TempDir -Recurse -Force -ErrorAction SilentlyContinue

# --- Summary ----------------------------------------------------------------
$duration = [math]::Round(((Get-Date) - $startTime).TotalSeconds, 1)
Write-Host "`n  -- Backup Complete --" -ForegroundColor Green
Write-Host "  Backup  : $($Script:BackupPath)" -ForegroundColor Cyan
Write-Host "  Size    : ${sizeMB} MB" -ForegroundColor Cyan
Write-Host "  Duration: ${duration}s" -ForegroundColor Cyan
Write-Host "  Log     : $($Script:LogFile)" -ForegroundColor Cyan

Write-Log "Backup completed successfully in ${duration}s -- $($Script:BackupPath)" "OK"

# Retain last 10 backups, remove older ones
$backups = Get-ChildItem -Path $Script:BackupDir -Filter "hik-access-backup-*.zip" | Sort-Object LastWriteTime -Descending
if ($backups.Count -gt 10) {
    $toRemove = $backups | Select-Object -Skip 10
    foreach ($old in $toRemove) {
        Remove-Item -Path $old.FullName -Force
        Write-Log "Removed old backup: $($old.Name)" "INFO"
    }
}
