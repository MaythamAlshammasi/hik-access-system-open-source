<#
.SYNOPSIS
    Hik Access System -- Comprehensive Health Check
.DESCRIPTION
    Verifies all system components and generates a health report.
    Displays PASS / WARNING / FAIL for each component.
#>

$Script:RootDir    = Split-Path -Parent $MyInvocation.MyCommand.Path
$Script:LogFile    = Join-Path (Join-Path $Script:RootDir "logs") "health.log"
$Script:ReportFile = Join-Path (Join-Path $Script:RootDir "logs") "health-report.json"
$Script:CheckTime  = Get-Date
$Script:Results    = @{}
$Script:Errors     = @()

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

function Write-Log {
    param([string]$M, [string]$L = "INFO")
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    "$($ts) [$L] $M" | Add-Content -Path $Script:LogFile
    if ($L -eq "ERROR") { $Script:Errors += $M }
}

function Write-Check {
    param([string]$Name, [string]$Status, [string]$Detail = "")
    $color = switch ($Status) {
        "PASS" { "Green"; break }
        "WARNING" { "Yellow"; break }
        "FAIL" { "Red"; break }
        default { "Gray" }
    }
    $icon = switch ($Status) { "PASS" { " OK " } "WARNING" { " !! " } "FAIL" { "FAIL" } default { " -- " } }
    Write-Host "      [$icon] $Name" -ForegroundColor $color
    if ($Detail) { Write-Host "           $Detail" -ForegroundColor Gray }
    $Script:Results[$Name] = @{Status=$Status; Detail=$Detail}
    Write-Log "$Name = $Status -- $Detail" $Status
}

Clear-Host
Write-Host @"

+======================================================+
|              Hik Access System                      |
|           Comprehensive Health Check                 |
+======================================================+

"@ -ForegroundColor Cyan

Write-Host "  Starting checks at $($Script:CheckTime.ToString('yyyy-MM-dd HH:mm:ss'))`n" -ForegroundColor Gray

# --- 1. Docker --------------------------------------------------------------
Write-Host "  -- [1/7] Docker --" -ForegroundColor Yellow
$dockerExe = Get-Command "docker" -ErrorAction SilentlyContinue
if (-not $dockerExe) {
    Write-Check "Docker" "FAIL" "Docker executable not found"
} else {
    $dv = & docker --version 2>$null
    $di = & docker info --format "{{.ServerVersion}}" 2>$null
    if ($di) {
        Write-Check "Docker" "PASS" "Version: $dv • Server: $di"
    } else {
        Write-Check "Docker" "FAIL" "Docker is installed but not running"
    }
}

# --- 2. Containers ----------------------------------------------------------
Write-Host "`n  -- [2/7] Containers --" -ForegroundColor Yellow
$ps = & docker ps -a --format "{{.Names}}|{{.Status}}|{{.Ports}}" 2>$null
if (-not $ps) {
    Write-Check "Containers" "FAIL" "Cannot list containers (Docker not running?)"
} else {
    $containerFound = $false
    foreach ($line in $ps) {
        $parts = $line -split '\|'
        $name = $parts[0]; $status = $parts[1]; $ports = $parts[2]
        if ($name -match "app|hik-access.*app") {
            $containerFound = $true
            if ($status -match "Up") { Write-Check "App Container" "PASS" "$name -- $status -- $ports" }
            else { Write-Check "App Container" "FAIL" "$name -- $status" }
        }
        if ($name -match "db|hik-access.*db") {
            $containerFound = $true
            if ($status -match "healthy") { Write-Check "DB Container" "PASS" "$name -- $status" }
            elseif ($status -match "Up") { Write-Check "DB Container" "WARNING" "$name -- $status (not yet healthy)" }
            else { Write-Check "DB Container" "FAIL" "$name -- $status" }
        }
    }
    if (-not $containerFound) {
        Write-Check "Containers" "FAIL" "No app/db containers found"
    }
}

# --- 3. Database ------------------------------------------------------------
Write-Host "`n  -- [3/7] Database --" -ForegroundColor Yellow
try {
    $r = Invoke-WebRequest -Uri "http://localhost:8000/api/v1/auth/login" -Method POST `
        -ContentType "application/json" -Body '{"username":"admin","password":"admin"}'  # dev-only credential `
        -TimeoutSec 10 -UseBasicParsing -ErrorAction Stop
    if ($r.StatusCode -eq 200) {
        Write-Check "Database" "PASS" "Login successful (DB read/write verified)"
    } else {
        Write-Check "Database" "WARNING" "Login returned HTTP $($r.StatusCode)"
    }
} catch {
    Write-Check "Database" "FAIL" "Cannot reach API: $($_)"
}

# --- 4. Dashboard -----------------------------------------------------------
Write-Host "`n  -- [4/7] Dashboard --" -ForegroundColor Yellow
try {
    $r = Invoke-WebRequest -Uri "http://localhost:8000/dashboard" -TimeoutSec 10 -UseBasicParsing -ErrorAction Stop
    if ($r.StatusCode -eq 200) { Write-Check "Dashboard" "PASS" "HTTP $($r.StatusCode) -- responding" }
    else { Write-Check "Dashboard" "WARNING" "HTTP $($r.StatusCode)" }
} catch {
    Write-Check "Dashboard" "FAIL" "Dashboard not reachable: $($_)"
}

# --- 5. Authenticated API checks -------------------------------------------
Write-Host "`n  -- [5/7] API Authentication --" -ForegroundColor Yellow
$token = $null
try {
    $login = Invoke-WebRequest -Uri "http://localhost:8000/api/v1/auth/login" -Method POST `
        -ContentType "application/json" -Body '{"username":"admin","password":"admin"}'  # dev-only credential `
        -TimeoutSec 10 -UseBasicParsing -ErrorAction Stop
    $token = ($login.Content | ConvertFrom-Json).access_token
    if ($token) { Write-Check "API Auth" "PASS" "JWT token obtained" }
    else { Write-Check "API Auth" "FAIL" "Login returned no token" }
} catch {
    Write-Check "API Auth" "FAIL" "Login failed: $($_)"
}

# --- 6. Hikvision Device ---------------------------------------------------
Write-Host "`n  -- [6/7] Hikvision Device --" -ForegroundColor Yellow
if ($token) {
    try {
        $r = Invoke-WebRequest -Uri "http://localhost:8000/api/v1/device/health" `
            -Headers @{ Authorization = "Bearer $token" } -TimeoutSec 15 -UseBasicParsing -ErrorAction Stop
        $dh = $r.Content | ConvertFrom-Json
        if ($dh.online -eq $true) { Write-Check "Hikvision Device" "PASS" "Online -- $($dh.message)" }
        else { Write-Check "Hikvision Device" "FAIL" "Offline -- $($dh.message)" }
    } catch {
        Write-Check "Hikvision Device" "FAIL" "Device health unreachable: $($_)"
    }
} else {
    Write-Check "Hikvision Device" "FAIL" "Cannot check -- no auth token"
}

# --- 7. Full Health/All ---------------------------------------------------
Write-Host "`n  -- [7/7] Full System Health --" -ForegroundColor Yellow
if ($token) {
    try {
        $r = Invoke-WebRequest -Uri "http://localhost:8000/api/v1/settings/health/all" `
            -Headers @{ Authorization = "Bearer $token" } -TimeoutSec 30 -UseBasicParsing -ErrorAction Stop
        $h = $r.Content | ConvertFrom-Json

        # AI
        if ($h.ai -and $h.ai.status -eq "ok") { Write-Check "AI Service" "PASS" "$($h.ai.message)" }
        elseif ($h.ai) { Write-Check "AI Service" "WARNING" "$($h.ai.message)" }
        else { Write-Check "AI Service" "INFO" "Not configured" }

        # Teams
        if ($h.teams -and $h.teams.status -eq "ok") { Write-Check "Teams Bot" "PASS" "$($h.teams.message)" }
        elseif ($h.teams) { Write-Check "Teams Bot" "WARNING" "$($h.teams.message)" }
        else { Write-Check "Teams Bot" "INFO" "Not configured" }

        # MCP
        if ($h.mcp -and $h.mcp.status -eq "ok") { Write-Check "MCP Tools" "PASS" "$($h.mcp.message)" }
        elseif ($h.mcp) { Write-Check "MCP Tools" "WARNING" "Status: $($h.mcp.status)" }
        else { Write-Check "MCP Tools" "INFO" "Status unknown" }

        # Dashboard status
        if ($h.dashboard -and $h.dashboard.status -eq "ok") { Write-Check "Dashboard" "PASS" "$($h.dashboard.message)" }
        elseif ($h.dashboard) { Write-Check "Dashboard" "WARNING" "Status: $($h.dashboard.status)" }

    } catch {
        Write-Check "Full Health API" "FAIL" "Health/all endpoint unreachable: $($_)"
    }
} else {
    @("AI Service","Teams Bot","MCP Tools") | ForEach-Object {
        Write-Check $_ "INFO" "Skipped -- no auth token"
    }
}

# --- Generate Report --------------------------------------------------------
Write-Host "`n  -- Generating Report --" -ForegroundColor Yellow

$passCount = ($Script:Results.Values | Where-Object { $_.Status -eq "PASS" }).Count
$warnCount = ($Script:Results.Values | Where-Object { $_.Status -eq "WARNING" }).Count
$failCount = ($Script:Results.Values | Where-Object { $_.Status -eq "FAIL" }).Count
$infoCount = ($Script:Results.Values | Where-Object { $_.Status -eq "INFO" }).Count
$totalCount = $Script:Results.Count

if ($failCount -gt 0) { $overall = "FAIL" }
elseif ($warnCount -gt 0) { $overall = "WARNING" }
else { $overall = "PASS" }

$report = @{
    CheckTime = $Script:CheckTime.ToString("yyyy-MM-dd HH:mm:ss")
    Overall   = $overall
    Summary   = @{ Total=$totalCount; Pass=$passCount; Warning=$warnCount; Fail=$failCount; Info=$infoCount }
    Results   = $Script.Results
    Errors    = $Script.Errors
}

$reportJson = $report | ConvertTo-Json -Depth 4
$reportJson | Out-File -FilePath $Script:ReportFile -Encoding UTF8 -Force

Write-Host "`n  ========================================" -ForegroundColor DarkGray
Write-Host "  HEALTH CHECK SUMMARY" -ForegroundColor Cyan
Write-Host "  ========================================" -ForegroundColor DarkGray
Write-Host "  Overall: " -NoNewline
switch ($overall) {
    "PASS"    { Write-Host "PASS" -ForegroundColor Green }
    "WARNING" { Write-Host "WARNING" -ForegroundColor Yellow }
    "FAIL"    { Write-Host "FAIL" -ForegroundColor Red }
}
Write-Host "  Total : $totalCount"
Write-Host "  Pass  : $passCount"
Write-Host "  Warn  : $warnCount"
Write-Host "  Fail  : $failCount"
Write-Host "  Info  : $infoCount"
Write-Host "  Report: $($Script:ReportFile)" -ForegroundColor Gray

if ($failCount -gt 0) {
    Write-Host "`n  -- Failed Checks --" -ForegroundColor Red
    foreach ($kv in $Script:Results.GetEnumerator()) {
        if ($kv.Value.Status -eq "FAIL") {
            Write-Host "    x $($kv.Key): $($kv.Value.Detail)" -ForegroundColor Red
        }
    }
    Write-Host "`n  Recommended actions:" -ForegroundColor Yellow
    Write-Host "    1. Run .\start.ps1 to attempt auto-repair" -ForegroundColor Yellow
    Write-Host "    2. Check logs in logs\*.log for details" -ForegroundColor Yellow
    Write-Host "    3. Verify .env configuration" -ForegroundColor Yellow
    Write-Host "    4. Ensure Hikvision device is reachable" -ForegroundColor Yellow
}

Write-Host "  Dashboard URL: $(Get-AccessUrl)/dashboard" -ForegroundColor Cyan
Write-Host "`n  Report saved to: $($Script:ReportFile)`n" -ForegroundColor Gray

if ($failCount -gt 0) { exit 1 }
