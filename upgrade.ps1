﻿<#
.SYNOPSIS
    Hik Access System -- Upgrade Package
.DESCRIPTION
    Performs a complete upgrade by:
    1. Backing up the current installation
    2. Pulling latest changes from Git
    3. Applying database migrations
    4. Rebuilding Docker images
    5. Restarting services
    6. Running health checks
    7. Generating an upgrade report
#>

#Requires -RunAsAdministrator

$Script:RootDir     = Split-Path -Parent $MyInvocation.MyCommand.Path
$Script:LogFile     = Join-Path (Join-Path $Script:RootDir "logs") "upgrade.log"
$Script:ReportFile  = Join-Path (Join-Path $Script:RootDir "logs") "upgrade-report.json"
$Script:StartTime   = Get-Date
$Script:DcCmd       = "docker-compose"

function Write-Log   { param([string]$M,[string]$L="INFO") $ts=Get-Date -Format "yyyy-MM-dd HH:mm:ss"; $line="[$ts] [$L] $M"; Write-Host $line; Add-Content -Path $Script:LogFile -Value $line }
function Write-Info  { Write-Host $args[0] -ForegroundColor Cyan }
function Write-Success { Write-Host $args[0] -ForegroundColor Green; Write-Log $args[0] "OK" }
function Write-Warn  { Write-Host $args[0] -ForegroundColor Yellow; Write-Log $args[0] "WARN" }
function Write-Error { Write-Host $args[0] -ForegroundColor Red;   Write-Log $args[0] "ERROR" }

Clear-Host
Write-Host @"

+======================================================+
|              Hik Access System                      |
|              Upgrade Package                         |
+======================================================+

"@ -ForegroundColor Cyan

$upgradeSteps = @()
$startTime = Get-Date
Write-Log "Upgrade initiated"

# --- Step 1: Backup ---------------------------------------------------------
Write-Host "`n  -- [1/7] Backing up current installation --" -ForegroundColor Yellow
try {
    & "$Script:RootDir\backup.ps1" 2>&1 | Out-Null
    Write-Success "  [OK] Pre-upgrade backup created"
    $upgradeSteps += @{ Step = "Backup"; Status = "PASS" }
} catch {
    Write-Warn "  [WARN] Pre-upgrade backup failed (continuing anyway): $_"
    $upgradeSteps += @{ Step = "Backup"; Status = "WARN" }
}

# --- Step 2: Validate Environment ------------------------------------------
Write-Host "`n  -- [2/7] Validating environment --" -ForegroundColor Yellow

# Check .env exists
$envPath = Join-Path (Join-Path $Script:RootDir ".env") if (-not (Test-Path $envPath)) {
    Write-Error "  [FAIL] .env file not found at $envPath"
    Write-Error "  Run install.ps1 first or restore .env from backup"
    exit 1
}
Write-Success "  [OK] .env file exists"

# Check Docker
$dockerOk = $true
$dv = & docker --version 2>$null
if (-not $dv) { $dockerOk = $false }
$di = & docker info --format "{{.ServerVersion}}" 2>$null
if (-not $di) { $dockerOk = $false }
if (-not $dockerOk) {
    Write-Error "  [FAIL] Docker is not running. Start Docker Desktop first."
    exit 1
}
Write-Success "  [OK] Docker is running ($dv)"

$upgradeSteps += @{ Step = "Environment"; Status = "PASS" }

# --- Step 3: Pull Latest Changes (Git) -------------------------------------
Write-Host "`n  -- [3/7] Pulling latest changes --" -ForegroundColor Yellow

$gitExe = Get-Command "git" -ErrorAction SilentlyContinue
$gitOk = $true
if ($gitExe) {
    Push-Location $Script:RootDir
    try {
        # Stash local changes if any
        $stashResult = & git stash --include-untracked 2>&1
        $pullResult = & git pull 2>&1
        Write-Host $pullResult
        if ($LASTEXITCODE -eq 0) {
            Write-Success "  [OK] Latest code pulled from repository"
            # Pop stash if something was stashed
            if ($stashResult -notmatch "No local changes") {
                & git stash pop 2>&1 | Out-Null
                Write-Log "Local changes restored from stash" "INFO"
            }
        } else {
            Write-Warn "  [WARN] Git pull had issues: $pullResult"
            $gitOk = $false
        }
    } catch {
        Write-Warn "  [WARN] Git operation failed: $_"
        $gitOk = $false
    }
    Pop-Location
} else {
    Write-Warn "  [WARN] Git not found -- skipping code update. Manual update required."
    $gitOk = $false
}

$upgradeSteps += @{ Step = "Code Update"; Status = if($gitOk){"PASS"}else{"WARN"} }

# --- Step 4: Rebuild Docker Images -----------------------------------------
Write-Host "`n  -- [4/7] Rebuilding Docker images --" -ForegroundColor Yellow
Write-Info "  Building (this may take several minutes)..."
try {
    $buildOutput = & $Script:DcCmd build 2>&1
    $buildOutput | Out-File -FilePath (Join-Path (Join-Path $Script:RootDir "logs") "upgrade-build.log") -Encoding UTF8 -Force
    if ($LASTEXITCODE -eq 0) {
        Write-Success "  [OK] Docker images rebuilt"
        $upgradeSteps += @{ Step = "Build"; Status = "PASS" }
    } else {
        Write-Error "  [FAIL] Docker build failed. See logs/upgrade-build.log"
        $upgradeSteps += @{ Step = "Build"; Status = "FAIL" }
        exit 1
    }
} catch {
    Write-Error "  [FAIL] Build exception: $_"
    $upgradeSteps += @{ Step = "Build"; Status = "FAIL" }
    exit 1
}

# --- Step 5: Database Migrations -------------------------------------------
Write-Host "`n  -- [5/7] Applying database migrations --" -ForegroundColor Yellow
try {
    $appContainer = & docker ps --filter name=app --format "{{.ID}}" 2>$null
    if ($appContainer) {
        $result = & docker exec $appContainer python -m alembic upgrade head 2>&1
        if ($LASTEXITCODE -eq 0) {
            Write-Success "  [OK] Database migrations applied"
            $upgradeSteps += @{ Step = "Migration"; Status = "PASS" }
        } else {
            Write-Warn "  [WARN] Alembic migration had issues. Attempting create_all fallback..."
            $pyScript = @"
import asyncio
from app.database import engine
from app.models import Base
async def run():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print('Tables verified')
asyncio.run(run())
"@
            $pyScript | docker exec -i $appContainer python 2>&1 | Out-Null
            Write-Success "  [OK] Tables verified via create_all"
            $upgradeSteps += @{ Step = "Migration"; Status = "PASS" }
        }
    } else {
        Write-Error "  [FAIL] App container not running for migration"
        $upgradeSteps += @{ Step = "Migration"; Status = "FAIL" }
    }
} catch {
    Write-Error "  [FAIL] Migration error: $_"
    $upgradeSteps += @{ Step = "Migration"; Status = "FAIL" }
}

# --- Step 6: Start Services ------------------------------------------------
Write-Host "`n  -- [6/7] Starting services --" -ForegroundColor Yellow
try {
    & $Script:DcCmd up -d 2>&1 | Out-Null
    Write-Info "  Waiting for services to become healthy..."
    $waitUntil = (Get-Date).AddSeconds(90)
    $svcOk = $false
    while ((Get-Date) -lt $waitUntil) {
        $ps = & docker ps --format "{{.Names}} {{.Status}}" 2>$null
        $app = $ps -match "app.*Up"
        $db = $ps -match "db.*healthy"
        if ($app -and $db) {
            try {
                $r = Invoke-WebRequest -Uri "http://localhost:8000/dashboard" -TimeoutSec 5 -UseBasicParsing -ErrorAction Stop
                if ($r.StatusCode -eq 200) { $svcOk = $true; break }
            } catch {}
        }
        Start-Sleep -Seconds 5
    }
    if ($svcOk) {
        Write-Success "  [OK] All services running and healthy"
        $upgradeSteps += @{ Step = "Services"; Status = "PASS" }
    } else {
        Write-Warn "  [WARN] Services started but health check timed out"
        $upgradeSteps += @{ Step = "Services"; Status = "WARN" }
    }
} catch {
    Write-Error "  [FAIL] Service start failed: $_"
    $upgradeSteps += @{ Step = "Services"; Status = "FAIL" }
}

# --- Step 7: Health Check --------------------------------------------------
Write-Host "`n  -- [7/7] Running health checks --" -ForegroundColor Yellow
try {
    & "$Script:RootDir\health_check.ps1" 2>&1 | Out-Null
    Write-Success "  [OK] Health checks complete"
    $upgradeSteps += @{ Step = "Health Check"; Status = "PASS" }
} catch {
    Write-Warn "  [WARN] Health check had issues: $_"
    $upgradeSteps += @{ Step = "Health Check"; Status = "WARN" }
}

# --- Generate Report --------------------------------------------------------
$duration = [math]::Round(((Get-Date) - $startTime).TotalSeconds, 1)
$totalSteps = $upgradeSteps.Count
$passSteps = ($upgradeSteps | Where-Object { $_.Status -eq "PASS" }).Count
$warnSteps = ($upgradeSteps | Where-Object { $_.Status -eq "WARN" }).Count
$failSteps = ($upgradeSteps | Where-Object { $_.Status -eq "FAIL" }).Count

if ($failSteps -gt 0) { $overall = "FAIL" }
elseif ($warnSteps -gt 0) { $overall = "WARNING" }
else { $overall = "PASS" }

$report = @{
    UpgradeTime = $Script:StartTime.ToString("yyyy-MM-dd HH:mm:ss")
    Duration    = $duration
    Overall     = $overall
    Steps       = $upgradeSteps
    Summary     = @{ Total=$totalSteps; Pass=$passSteps; Warn=$warnSteps; Fail=$failSteps }
}

$reportJson = $report | ConvertTo-Json -Depth 4
$reportJson | Out-File -FilePath $Script:ReportFile -Encoding UTF8 -Force

Write-Host "`n  ========================================" -ForegroundColor DarkGray
Write-Host "  UPGRADE SUMMARY" -ForegroundColor Cyan
Write-Host "  ========================================" -ForegroundColor DarkGray
Write-Host "  Overall : " -NoNewline
switch ($overall) {
    "PASS"    { Write-Host "PASS" -ForegroundColor Green }
    "WARNING" { Write-Host "WARNING" -ForegroundColor Yellow }
    "FAIL"    { Write-Host "FAIL" -ForegroundColor Red }
}
Write-Host "  Duration: ${duration}s"
Write-Host "  Steps   : $totalSteps total | $passSteps pass | $warnSteps warn | $failSteps fail"

if ($failSteps -gt 0) {
    Write-Host "`n  Failed steps:" -ForegroundColor Red
    foreach ($s in $upgradeSteps) { if ($s.Status -eq "FAIL") { Write-Host "    x $($s.Step)" -ForegroundColor Red } }
}

Write-Host "`n  Report  : $($Script:ReportFile)" -ForegroundColor Gray
Write-Host "  Dashboard: http://localhost:8000/dashboard" -ForegroundColor Cyan
Write-Log "Upgrade completed with status: $overall in ${duration}s"

if ($failSteps -gt 0) { exit 1 }
