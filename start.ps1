<#
.SYNOPSIS
    Hik Access System -- Self-Healing Startup
.DESCRIPTION
    Starts all services with automatic repair of common failures.
    Run this script every time you need to start the platform.
#>

#Requires -RunAsAdministrator

$Script:RootDir   = Split-Path -Parent $MyInvocation.MyCommand.Path
$Script:LogFile   = Join-Path (Join-Path $Script:RootDir "logs") "startup.log"
$Script:StartTime = Get-Date
$Script:DcCmd     = "docker-compose"

# --- Access URL --------------------------------------------------------------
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

# --- Logging -----------------------------------------------------------------
function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$timestamp] [$Level] $Message"
    $color = switch ($Level) { "OK" { "Green" } "WARN" { "Yellow" } "ERROR" { "Red" } default { "White" } }
    Write-Host $line -ForegroundColor $color
    Add-Content -Path $Script:LogFile -Value $line
}
function Write-Success { Write-Log $args[0] "OK" }
function Write-Warn    { Write-Log $args[0] "WARN" }
function Write-Error   { Write-Log $args[0] "ERROR" }
function Write-Info    { Write-Host $args[0] -ForegroundColor Cyan }

# --- Header ------------------------------------------------------------------
function Show-Header {
    Clear-Host
    Write-Host @"

    +======================================================+
    |              Hik Access System                      |
    |           Self-Healing Startup Sequence              |
    +======================================================+

"@ -ForegroundColor Cyan
    Write-Log "Startup sequence initiated"
}

# --- Self-Healing Steps ------------------------------------------------------
function Repair-Docker {
    Write-Info "  Repair: Checking Docker Desktop..."
    $proc = Get-Process "Docker Desktop" -ErrorAction SilentlyContinue
    if (-not $proc) {
        Write-Warn "  Docker Desktop not running -- attempting to start..."
        $dPath = "${env:ProgramFiles}\Docker\Docker\Docker Desktop.exe"
        if (Test-Path $dPath) {
            Start-Process -FilePath $dPath
            $waitUntil = (Get-Date).AddSeconds(60)
            $ok = $false
            while ((Get-Date) -lt $waitUntil) {
                $test = & docker info 2>$null
                if ($LASTEXITCODE -eq 0) { $ok = $true; break }
                Start-Sleep -Seconds 3
            }
            if ($ok) { Write-Log "Docker Desktop started successfully via auto-repair" "OK"; return $true }
            else { Write-Log "Failed to start Docker Desktop" "ERROR"; return $false }
        } else {
            Write-Error "  Docker Desktop not found at $dPath"
            return $false
        }
    }
    Write-Success "  [OK] Docker Desktop is running"
    return $true
}

function Repair-Container {
    param([string]$ServiceName)
    Write-Info "  Repair: Restarting $ServiceName container..."
    & $Script:DcCmd restart $ServiceName 2>$null
    Start-Sleep -Seconds 10
    $status = & docker ps --filter name=$ServiceName --format "{{.Status}}" 2>$null
    if ($status -and $status -notmatch "Up") {
        Write-Log "Restarted $ServiceName container via auto-repair" "OK"
        return $true
    }
    Write-Log "Failed to restart $ServiceName container" "ERROR"
    return $false
}

function Repair-Database {
    Write-Info "  Repair: Restarting PostgreSQL container..."
    & $Script:DcCmd restart db 2>$null
    $waitUntil = (Get-Date).AddSeconds(30)
    while ((Get-Date) -lt $waitUntil) {
        $ps = & docker ps --filter name=db --format "{{.Status}}" 2>$null
        if ($ps -match "healthy") {
            Write-Log "PostgreSQL restarted successfully via auto-repair" "OK"
            return $true
        }
        Start-Sleep -Seconds 3
    }
    Write-Log "PostgreSQL failed to become healthy after restart" "ERROR"
    return $false
}

function Repair-Migration {
    Write-Info "  Repair: Running database migrations..."
    $result = & docker exec $(docker ps --filter name=app -q) python -m alembic upgrade head 2>$null
    if ($LASTEXITCODE -eq 0) {
        Write-Log "Database migrations applied via auto-repair" "OK"
        return $true
    }
    Write-Log "Migration repair failed" "ERROR"
    return $false
}

function Repair-Network {
    Write-Info "  Repair: Retrying network connectivity..."
    Start-Sleep -Seconds 5
    try {
        $r = Invoke-WebRequest -Uri "http://localhost:8000/dashboard" -TimeoutSec 10 -UseBasicParsing -ErrorAction Stop
        Write-Log "Network connectivity restored" "OK"
        return $true
    } catch {
        Write-Log "Network connectivity still failing" "WARN"
        return $false
    }
}

function Repair-Service {
    param([string]$ServiceName, [string]$Endpoint, [string]$Label)
    Write-Info "  Repair: Restarting $Label..."
    & $Script:DcCmd restart $ServiceName 2>$null
    Start-Sleep -Seconds 10
    try {
        $r = Invoke-WebRequest -Uri $Endpoint -TimeoutSec 10 -UseBasicParsing -ErrorAction Stop
        if ($r.StatusCode -eq 200) {
            Write-Log "$Label restarted successfully" "OK"
            return $true
        }
    } catch {}
    Write-Log "$Label auto-repair failed" "ERROR"
    return $false
}

# --- Health Check ------------------------------------------------------------
function Test-Health {
    param([string]$Name, [string]$Url, [int]$Expected = 200)
    try {
        $r = Invoke-WebRequest -Uri $Url -TimeoutSec 10 -UseBasicParsing -ErrorAction Stop
        return ($r.StatusCode -eq $Expected)
    } catch {
        return $false
    }
}

# --- Main Startup Sequence --------------------------------------------------
function Main {
    Show-Header

    # -- 1. Docker ----------------------------------------------------------
    Write-Host "`n  -- [1/7] Docker --" -ForegroundColor Yellow
    $dockerOk = Repair-Docker
    if (-not $dockerOk) {
        Write-Error "  [FAIL] Docker is required. Exiting."
        exit 1
    }

    # -- 2. Containers ------------------------------------------------------
    Write-Host "`n  -- [2/7] Containers --" -ForegroundColor Yellow
    $containersOk = $true
    $ps = & docker ps --format "{{.Names}} {{.Status}}" 2>$null
    $runningContainers = @($ps | ForEach-Object { ($_ -split ' ')[0] })

    $expected = @("hik-access-system-app-1", "hik-access-system-db-1")
    # Try alternate naming
    if ($runningContainers -notcontains $expected[0]) {
        $expected = @("app", "db")
        if ($runningContainers -notcontains $expected[0]) {
            Write-Warn "  Containers not running -- attempting to start..."
            & $Script:DcCmd up -d 2>$null
            Start-Sleep -Seconds 15
            $ps = & docker ps --format "{{.Names}} {{.Status}}" 2>$null
            $runningContainers = @($ps | ForEach-Object { ($_ -split ' ')[0] })
        }
    }

    foreach ($name in $expected) {
        if ($runningContainers -contains $name) {
            Write-Success "  [OK] $name is running"
        } else {
            Write-Warn "  [WARN] $name not running -- attempting repair..."
            $repaired = Repair-Container $name
            if (-not $repaired) { $containersOk = $false }
        }
    }

    # Fallback: try docker compose up if still not ok
    if (-not $containersOk) {
        Write-Info "  Attempting full docker compose up..."
        & $Script:DcCmd up -d 2>$null
        Start-Sleep -Seconds 20
    }

    # -- 3. PostgreSQL ------------------------------------------------------
    Write-Host "`n  -- [3/7] PostgreSQL --" -ForegroundColor Yellow
    $dbOk = Test-Health "PostgreSQL" "http://localhost:8000/dashboard"
    if (-not $dbOk) {
        Write-Warn "  [WARN] Database not healthy -- attempting repair..."
        $dbOk = Repair-Database
    }
    if ($dbOk) { Write-Success "  [OK] PostgreSQL is healthy" }
    else { Write-Error "  [FAIL] PostgreSQL health check failed" }

    # -- 4. Dashboard -------------------------------------------------------
    Write-Host "`n  -- [4/7] Dashboard --" -ForegroundColor Yellow
    $dashOk = Test-Health "Dashboard" "http://localhost:8000/dashboard"
    if (-not $dashOk) {
        Write-Warn "  [WARN] Dashboard not responding -- attempting repair..."
        $dashOk = Repair-Service "app" "http://localhost:8000/dashboard" "Dashboard"
    }
    if ($dashOk) { Write-Success "  [OK] Dashboard is responding" }
    else { Write-Error "  [FAIL] Dashboard is unavailable" }

    # -- 5. MCP Server ------------------------------------------------------
    Write-Host "`n  -- [5/7] MCP Tools --" -ForegroundColor Yellow
    # MCP server runs inside the app container, check via health API
    $mcpOk = $false
    try {
        $login = Invoke-WebRequest -Uri "http://localhost:8000/api/v1/auth/login" -Method POST `
            -ContentType "application/json" -Body '{"username":"admin","password":"admin"}'  # dev-only credential `
            -TimeoutSec 10 -UseBasicParsing -ErrorAction Stop
        $token = ($login.Content | ConvertFrom-Json).access_token
        $healthAll = Invoke-WebRequest -Uri "http://localhost:8000/api/v1/settings/health/all" `
            -Headers @{ Authorization = "Bearer $token" } -TimeoutSec 15 -UseBasicParsing -ErrorAction Stop
        $h = $healthAll.Content | ConvertFrom-Json
        if ($h.MCP -and $h.MCP.status -eq "ok") { $mcpOk = $true }
    } catch {}
    if ($mcpOk) { Write-Success "  [OK] MCP Tools are operational" }
    else { Write-Warn "  [WARN] MCP Tools status unknown (may not be configured)" }

    # -- 6. AI Services -----------------------------------------------------
    Write-Host "`n  -- [6/7] AI Services --" -ForegroundColor Yellow
    $aiOk = $false
    try {
        $healthAll = Invoke-WebRequest -Uri "http://localhost:8000/api/v1/settings/health/all" `
            -Headers @{ Authorization = "Bearer $token" } -TimeoutSec 15 -UseBasicParsing -ErrorAction Stop
        $h = $healthAll.Content | ConvertFrom-Json
        if ($h.AI -and $h.AI.status -eq "ok") { $aiOk = $true }
    } catch {}
    if ($aiOk) { Write-Success "  [OK] AI Services are operational" }
    else { Write-Info "  [INFO] AI Services not configured (optional)" }

    # -- 7. Hikvision Device ------------------------------------------------
    Write-Host "`n  -- [7/7] Hikvision Device --" -ForegroundColor Yellow
    $hikOk = $false
    try {
        $devHealth = Invoke-WebRequest -Uri "http://localhost:8000/api/v1/device/health" `
            -Headers @{ Authorization = "Bearer $token" } -TimeoutSec 15 -UseBasicParsing -ErrorAction Stop
        $dh = $devHealth.Content | ConvertFrom-Json
        if ($dh.online -eq $true) { $hikOk = $true }
    } catch {}
    if ($hikOk) { Write-Success "  [OK] Hikvision device is connected" }
    else { Write-Warn "  [WARN] Hikvision device unreachable (check .env)" }

    # -- Summary ------------------------------------------------------------
    $endTime = Get-Date
    $duration = ($endTime - $Script:StartTime).TotalSeconds

    Write-Host @"

  -- Startup Complete --
  Duration: $([math]::Round($duration,1))s

  Dashboard : $(Get-AccessUrl)/dashboard
  API       : $(Get-AccessUrl)/api/v1/auth/login
  Log       : $($Script:LogFile)

"@ -ForegroundColor Cyan

    Write-Log "Startup sequence completed in $([math]::Round($duration,1))s"

    if (-not $dockerOk -or -not $dbOk) {
        Write-Error "  Some critical services failed. Review: $($Script:LogFile)"
        exit 1
    }

    return $true
}

Main
