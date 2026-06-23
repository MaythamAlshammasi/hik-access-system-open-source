<#
.SYNOPSIS
    Hik Access System — Service Restart
.DESCRIPTION
    Stops all services safely, then starts them with health verification.
#>

#Requires -RunAsAdministrator

$Script:RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Script:LogFile = Join-Path (Join-Path $Script:RootDir "logs") "restart.log"
$Script:DcCmd   = "docker-compose"

function Get-AccessUrl {
    $envFile = Join-Path $Script:RootDir ".env"
    $hostVal = "localhost"
    $portVal = "8000"
    if (Test-Path $envFile) {
        $envVars = Get-Content $envFile | Where-Object { $_ -match '^ACCESS_(HOST|PORT)=' }
        $h = ($envVars | Where-Object { $_ -match '^ACCESS_HOST=' }) -replace '^ACCESS_HOST='
        $p = ($envVars | Where-Object { $_ -match '^ACCESS_PORT=' }) -replace '^ACCESS_PORT='
        if ($h) { $hostVal = $h }
        if ($p) { $portVal = $p }
    }
    return "http://${hostVal}:${portVal}"
}

function Write-Log   { param([string]$M,[string]$L="INFO") $ts=Get-Date -Format "yyyy-MM-dd HH:mm:ss"; $line="[$ts] [$L] $M"; Write-Host $line; Add-Content -Path $Script:LogFile -Value $line }
function Write-Info  { Write-Host $args[0] -ForegroundColor Cyan }

Clear-Host
Write-Host @"

╔══════════════════════════════════════════════════════╗
║              Hik Access System                      ║
║              Service Restart                         ║
╚══════════════════════════════════════════════════════╝

"@ -ForegroundColor Cyan

$startTime = Get-Date
Write-Log "Restart initiated"

# ── Stop ────────────────────────────────────────────────────────────────────
Write-Info "`n  [1/3] Stopping services..."
try {
    & $Script:DcCmd down --timeout 30 2>&1 | Out-Null
    Write-Log "Services stopped" "OK"
} catch {
    Write-Log "Error stopping services: $_" "WARN"
    # Fallback
    & docker ps --format "{{.Names}}" 2>$null | ForEach-Object {
        & docker stop $_ --time 10 2>$null
    }
    Write-Log "Services force-stopped" "WARN"
}

Start-Sleep -Seconds 3

# ── Start ───────────────────────────────────────────────────────────────────
Write-Info "  [2/3] Starting services..."
try {
    & $Script:DcCmd up -d 2>&1 | Out-Null
    Write-Log "Services started" "OK"
} catch {
    Write-Log "Error starting services: $_" "ERROR"
    Write-Error "  [FAIL] Could not start services"
    exit 1
}

# ── Verify Health ───────────────────────────────────────────────────────────
Write-Info "  [3/3] Verifying health..."
$waitUntil = (Get-Date).AddSeconds(60)
$allHealthy = $true

while ((Get-Date) -lt $waitUntil) {
    $ps = & docker ps --format "{{.Names}} {{.Status}}" 2>$null
    $appUp = $ps -match "app.*Up"
    $dbHealthy = $ps -match "db.*healthy"

    if ($appUp -and $dbHealthy) {
        # Test HTTP response
        try {
            $r = Invoke-WebRequest -Uri "http://localhost:8000/dashboard" -TimeoutSec 5 -UseBasicParsing -ErrorAction Stop
            if ($r.StatusCode -eq 200) {
                Write-Log "All services healthy, dashboard responding" "OK"
                $allHealthy = $true
                break
            }
        } catch {}
    }
    Start-Sleep -Seconds 5
}

$duration = [math]::Round(((Get-Date) - $startTime).TotalSeconds, 1)

if ($allHealthy) {
    Write-Host "`n  ── Restart Complete ──" -ForegroundColor Green
    Write-Host "  Duration: ${duration}s" -ForegroundColor Cyan
    Write-Host "  Dashboard: $(Get-AccessUrl)/dashboard" -ForegroundColor Cyan
    Write-Log "Restart completed successfully in ${duration}s" "OK"
} else {
    Write-Host "`n  ── Restart Complete (with issues) ──" -ForegroundColor Yellow
    Write-Host "  Not all services are healthy. Check logs." -ForegroundColor Yellow
    Write-Log "Restart completed with health warnings in ${duration}s" "WARN"
    exit 1
}
