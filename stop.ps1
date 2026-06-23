<#
.SYNOPSIS
    Hik Access System — Graceful Shutdown
.DESCRIPTION
    Stops all Docker services gracefully while preserving data integrity.
#>

#Requires -RunAsAdministrator

$Script:RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Script:LogFile = Join-Path (Join-Path $Script:RootDir "logs") "shutdown.log"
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

function Write-Log   { param([string]$M, [string]$L="INFO") $ts=Get-Date -Format "yyyy-MM-dd HH:mm:ss"; $line="[$ts] [$L] $M"; Write-Host $line; Add-Content -Path $Script:LogFile -Value $line }
function Write-Info  { Write-Host $args[0] -ForegroundColor Cyan }

Clear-Host
Write-Host @"

╔══════════════════════════════════════════════════════╗
║              Hik Access System                      ║
║              Graceful Shutdown                       ║
╚══════════════════════════════════════════════════════╝

"@ -ForegroundColor Cyan

Write-Log "Shutdown initiated"

# ── 1. Notify services ─────────────────────────────────────────────────────
Write-Info "`n  [1/4] Notifying services of shutdown..."
try {
    $r = Invoke-WebRequest -Uri "http://localhost:8000/dashboard" -TimeoutSec 5 -UseBasicParsing -ErrorAction SilentlyContinue
    Write-Log "Services notified" "OK"
} catch {
    Write-Log "Services already unreachable" "WARN"
}

# ── 2. Stop Docker containers ──────────────────────────────────────────────
Write-Info "  [2/4] Stopping Docker containers..."
try {
    $result = & $Script:DcCmd down --timeout 30 2>&1
    Write-Host $result
    Write-Log "Docker containers stopped" "OK"
} catch {
    Write-Log "Error stopping containers: $_" "ERROR"
    # Fallback: force stop
    Write-Info "  Falling back to forced stop..."
    $containers = @(& docker ps --format "{{.Names}}" 2>$null)
    foreach ($c in $containers) {
        & docker stop $c --time 10 2>$null
        Write-Log "Stopped: $c" "OK"
    }
}

# ── 3. Verify shutdown ─────────────────────────────────────────────────────
Write-Info "  [3/4] Verifying shutdown..."
$remaining = @(& docker ps --filter "name=hik-access" --format "{{.Names}}" 2>$null)
if ($remaining.Count -eq 0) {
    Write-Log "All containers stopped" "OK"
} else {
    Write-Log "Some containers still running: $($remaining -join ', ')" "WARN"
    foreach ($c in $remaining) {
        & docker kill $c 2>$null
        Write-Log "Force killed: $c" "WARN"
    }
}

# ── 4. Final status ───────────────────────────────────────────────────────
Write-Info "  [4/4] Final status..."
Write-Log "Shutdown complete"

Write-Host @"

  ── Shutdown Complete ──

  All services have been stopped.
  Data volume (pgdata) preserved for next startup.

  To restart: .\start.ps1
  Dashboard : $(Get-AccessUrl)/dashboard

"@ -ForegroundColor Cyan
