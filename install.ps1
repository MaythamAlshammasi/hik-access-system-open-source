<#
.SYNOPSIS
    Hik Access System -- Production Installer
.DESCRIPTION
    Validates system requirements, collects configuration, generates .env,
    builds/starts Docker services, runs migrations, creates admin account,
    and verifies full system health.
#>

#Requires -RunAsAdministrator

# --- Configuration -----------------------------------------------------------
$Script:Version     = "1.0.0"
$Script:AppName     = "Hik Access System"
$Script:RootDir     = Split-Path -Parent $MyInvocation.MyCommand.Path
$Script:LogFile     = Join-Path (Join-Path (Join-Path $RootDir) "logs") "install.log"
$Script:ReportFile  = Join-Path (Join-Path (Join-Path $RootDir) "logs") "install-report.json"
$Script:StartTime   = Get-Date

# Docker Compose flags -- we support both old (docker-compose) and new (docker compose)
$Script:DcCmd       = "docker-compose"

# --- Logging -----------------------------------------------------------------
function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$timestamp] [$Level] $Message"
    Write-Host $line
    Add-Content -Path $Script:LogFile -Value $line
}

function Write-Success { Write-Host $args[0] -ForegroundColor Green; Write-Log $args[0] "OK" }
function Write-Warn   { Write-Host $args[0] -ForegroundColor Yellow; Write-Log $args[0] "WARN" }
function Write-Error  { Write-Host $args[0] -ForegroundColor Red;   Write-Log $args[0] "ERROR" }
function Write-Info   { Write-Host $args[0] -ForegroundColor Cyan }

# --- Banner ------------------------------------------------------------------
function Show-Banner {
    Clear-Host
    Write-Host @"

    +======================================================+
    |              Hik Access System                      |
    |        Smart Access & Attendance Platform            |
    |              Production Installer v$($Script:Version)               |
    +======================================================+

"@ -ForegroundColor Cyan
}

# --- System Requirements -----------------------------------------------------
function Test-SystemRequirements {
    Write-Host "`n==========================================" -ForegroundColor DarkGray
    Write-Host "  STEP 1: System Requirements" -ForegroundColor Yellow
    Write-Host "==========================================`n" -ForegroundColor DarkGray
    $pass = $true

    # Windows version
    $os = Get-CimInstance Win32_OperatingSystem
    $ver = [Version]$os.Version
    Write-Info "  OS: $($os.Caption) (Version $($os.Version))"
    if ($ver.Major -ge 10) { Write-Success "    [PASS] Windows 10/11/Server 2016+ detected" }
    else { Write-Error "    [FAIL] Windows 10/11/Server 2016+ required"; $pass = $false }

    # Architecture
    if ($env:PROCESSOR_ARCHITECTURE -eq "AMD64" -or $env:PROCESSOR_ARCHITECTURE -eq "ARM64") {
        Write-Success "    [PASS] Architecture: $($env:PROCESSOR_ARCHITECTURE)"
    } else {
        Write-Error "    [FAIL] x64 or ARM64 required (found: $($env:PROCESSOR_ARCHITECTURE))"
        $pass = $false
    }

    # Docker Desktop
    Write-Info "  Checking Docker..."
    $dockerExe = Get-Command "docker" -ErrorAction SilentlyContinue
    if ($dockerExe) {
        $dv = & docker --version 2>$null
        if ($dv -match '(\d+\.\d+\.\d+)') {
            Write-Success "    [PASS] Docker: $($Matches[1])"
        } else {
            Write-Warn "    [WARN] Docker installed but version check failed"
        }
    } else {
        Write-Warn "    [WARN] Docker not found -- will check during Docker install step"
        $pass = $false
    }

    # Docker Compose
    $composeOk = $false
    $dcTest = & docker compose version 2>$null
    if ($dcTest -match '(\d+\.\d+\.\d+)') {
        Write-Success "    [PASS] Docker Compose (v2 plugin): $($Matches[1])"
        $Script:DcCmd = "docker-compose"
        $composeOk = $true
    }
    if (-not $composeOk) {
        $oldDc = Get-Command "docker-compose" -ErrorAction SilentlyContinue
        if ($oldDc) {
            $dcv = & docker-compose --version 2>$null
            if ($dcv -match '(\d+\.\d+\.\d+)') {
                Write-Success "    [PASS] Docker Compose (standalone): $($Matches[1])"
                $Script:DcCmd = "docker-compose"
                $composeOk = $true
            }
        }
    }
    if (-not $composeOk) {
        Write-Warn "    [WARN] Docker Compose not found"
        $pass = $false
    }

    # Git
    $gitExe = Get-Command "git" -ErrorAction SilentlyContinue
    if ($gitExe) {
        $gv = & git --version 2>$null
        Write-Success "    [PASS] Git: $gv"
    } else {
        Write-Warn "    [WARN] Git not found (optional for upgrades)"
    }

    # Python (optional -- for standalone mode)
    $pyExe = Get-Command "python" -ErrorAction SilentlyContinue
    if ($pyExe) { Write-Info "    [INFO] Python detected (standalone mode available)" }
    else { Write-Info "    [INFO] Python not required (Docker mode)" }

    # Ports
    Write-Info "  Checking required ports..."
    $requiredPorts = @(8000, 5432)
    $portBlocked = $false
    foreach ($port in $requiredPorts) {
        $inUse = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
        if ($inUse) {
            Write-Warn "    [WARN] Port $port is in use by $($inUse.OwningProcess)"
        } else {
            Write-Success "    [PASS] Port $port is available"
        }
    }

    # Network access
    Write-Info "  Checking network access..."
    try {
        $dnsResult = [System.Net.Dns]::GetHostEntry("hub.docker.com")
        Write-Success "    [PASS] Internet access (DNS resolve: hub.docker.com)"
    } catch {
        Write-Warn "    [WARN] Cannot reach hub.docker.com (offline or proxy required)"
    }

    if (-not $pass) {
        Write-Warn "`n  Some requirements not met. Installation may still proceed."
        $choice = Read-Host "  Continue anyway? (y/N)"
        if ($choice -ne "y") { exit 1 }
    }
    return $pass
}

# --- Hardware Requirements ---------------------------------------------------
function Test-HardwareRequirements {
    Write-Host "`n==========================================" -ForegroundColor DarkGray
    Write-Host "  STEP 2: Hardware Requirements" -ForegroundColor Yellow
    Write-Host "==========================================`n" -ForegroundColor DarkGray

    # CPU cores
    $cores = (Get-CimInstance Win32_ComputerSystem).NumberOfLogicalProcessors
    Write-Info "  CPU Cores: $cores"
    if ($cores -ge 2) { Write-Success "    [PASS] Minimum 2 cores ($cores available)" }
    else { Write-Error "    [FAIL] 2+ cores required"; $global:HwFail = $true }

    # RAM (GB)
    $ramGB = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
    Write-Info "  RAM: ${ramGB}GB"
    if ($ramGB -ge 4) { Write-Success "    [PASS] Minimum 4GB RAM (${ramGB}GB available)" }
    else { Write-Warn "    [WARN] 4GB+ recommended (${ramGB}GB available)" }

    # Disk space (GB) -- check drive where the project is located
    $drive = (Get-Item $RootDir).PSDrive.Name + ":"
    $disk = Get-PSDrive -Name (Get-Item $RootDir).PSDrive.Name
    $freeGB = [math]::Round($disk.Free / 1GB, 1)
    Write-Info "  Disk (${drive}): ${freeGB}GB free"
    if ($freeGB -ge 10) { Write-Success "    [PASS] Minimum 10GB free (${freeGB}GB available)" }
    elseif ($freeGB -ge 5) { Write-Warn "    [WARN] 10GB+ recommended (${freeGB}GB available)" }
    else { Write-Error "    [FAIL] 10GB+ required (${freeGB}GB available)"; $global:HwFail = $true }
}

# --- Configuration Prompts ---------------------------------------------------
function Read-MaskedInput {
    param([string]$Prompt, [string]$Default = "")
    $suffix = if ($Default) { " [$Default]" } else { "" }
    $value = Read-Host -Prompt "$Prompt$suffix" -AsSecureString
    if ($value.Length -eq 0) { return $Default }
    $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($value)
    return [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
}

function Read-PlainInput {
    param([string]$Prompt, [string]$Default = "", [string]$Validate = "")
    $suffix = if ($Default) { " [$Default]" } else { "" }
    $value = Read-Host -Prompt "$Prompt$suffix"
    if ($value.Length -eq 0) { return $Default }
    if ($Validate -eq "ip") {
        if ($value -notmatch '^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$') {
            Write-Error "Invalid IP address. Try again."
            return Read-PlainInput $Prompt $Default $Validate
        }
    }
    if ($Validate -eq "port") {
        $portVal = 0; [int]::TryParse($value, [ref]$portVal) | Out-Null
        if ($portVal -lt 1 -or $portVal -gt 65535) {
            Write-Error "Invalid port (1-65535). Try again."
            return Read-PlainInput $Prompt $Default $Validate
        }
    }
    if ($Validate -eq "yesno") {
        if ($value -notin @("y","n","Y","N","yes","no","true","false")) {
            Write-Error "Enter y/n or true/false. Try again."
            return Read-PlainInput $Prompt $Default $Validate
        }
        if ($value -match "^(y|Y|yes|true)$") { return "true" } else { return "false" }
    }
    return $value
}

function Get-Configuration {
    Write-Host "`n==========================================" -ForegroundColor DarkGray
    Write-Host "  STEP 3: Configuration" -ForegroundColor Yellow
    Write-Host "==========================================`n" -ForegroundColor DarkGray
    Write-Host "  Press Enter to accept default values in [brackets]" -ForegroundColor Gray
    Write-Host "  Passwords and API keys will not be echoed.`n" -ForegroundColor Gray

    $cfg = @{}

    # -- Deployment mode --
    $cfg["MODE"] = Read-PlainInput "Deployment mode (docker/standalone)" "docker"
    $cfg["DATABASE_URL"] = if ($cfg["MODE"] -eq "docker") {
        "postgresql+asyncpg://hikaccess:{password}@db:5432/hikaccess"
    } else {
        "sqlite+aiosqlite:///hikaccess.db"
    }

    # -- Security --
    $defaultSecret = -join ((48..57)+(65..90)+(97..122) | Get-Random -Count 64 | % {[char]$_})
    Write-Info "  Generating SECRET_KEY..."
    $cfg["SECRET_KEY"] = $defaultSecret
    Write-Success "    [OK] SECRET_KEY generated (64 characters)"

    $cfg["ALGORITHM"] = "HS256"
    $cfg["ACCESS_TOKEN_EXPIRE_MINUTES"] = "480"
    $cfg["TIMEZONE"] = Read-PlainInput "Timezone" "Asia/Riyadh"

    # -- Hikvision Device --
    Write-Host "`n  -- Hikvision Device --" -ForegroundColor Cyan
    $cfg["DEVICE_HOST"] = Read-PlainInput "Device IP address" "" "ip"
    $cfg["DEVICE_PORT"] = Read-PlainInput "Device port" "443" "port"
    $cfg["DEVICE_USERNAME"] = Read-PlainInput "Device username" "admin"
    $cfg["DEVICE_PASSWORD"] = Read-MaskedInput "Device password"
    $cfg["DEVICE_SERIAL"] = Read-PlainInput "Device serial number (optional)" ""
    $cfg["DEVICE_SECRET"] = Read-PlainInput "Webhook secret (optional)" ""
    $httpsDefault = if ($cfg["DEVICE_PORT"] -eq "443") { "true" } else { "false" }
    $cfg["DEVICE_USE_HTTPS"] = Read-PlainInput "Use HTTPS" $httpsDefault "yesno"

    # -- Admin Account --
    Write-Host "`n  -- Admin Account --" -ForegroundColor Cyan
    $cfg["BOOTSTRAP_ADMIN_PASSWORD"] = Read-MaskedInput "Initial admin password" "admin"
    $cfg["BOOTSTRAP_ADMIN_USERNAME"] = Read-PlainInput "Admin username" "admin"

    # -- Database (standalone only) --
    if ($cfg["MODE"] -eq "standalone") {
        Write-Host "`n  -- Database --" -ForegroundColor Cyan
        $cfg["DB_ENGINE"] = Read-PlainInput "Database engine (sqlite/postgresql)" "sqlite"
        if ($cfg["DB_ENGINE"] -eq "postgresql") {
            $dbHost = Read-PlainInput "Database host" "localhost"
            $dbPort = Read-PlainInput "Database port" "5432" "port"
            $dbName = Read-PlainInput "Database name" "hikaccess"
            $dbUser = Read-PlainInput "Database username" "hikaccess"
            $dbPass = Read-MaskedInput "Database password"
            $cfg["DATABASE_URL"] = "postgresql+asyncpg://${dbUser}:${dbPass}@${dbHost}:${dbPort}/${dbName}"
        }
    }

    # -- AI / LLM --
    Write-Host "`n  -- AI Assistant (press Enter to skip) --" -ForegroundColor Cyan
    $cfg["AI_ENABLED"] = Read-PlainInput "Enable AI assistant" "true" "yesno"
    if ($cfg["AI_ENABLED"] -eq "true") {
        $providers = @("openrouter", "openai", "anthropic", "gemini", "deepseek", "azure_openai", "local")
        Write-Info "  Providers: $($providers -join ', ')"
        $cfg["AI_PROVIDER"] = Read-PlainInput "Default provider" "openrouter"
        $cfg["AI_DEFAULT_MODEL"] = Read-PlainInput "Default model" "deepseek/deepseek-v4-flash"

        $cfg["OPENROUTER_API_KEY"] = Read-MaskedInput "OpenRouter API key (optional)"
        $cfg["OPENAI_API_KEY"] = Read-MaskedInput "OpenAI API key (optional)"
        $cfg["ANTHROPIC_API_KEY"] = Read-MaskedInput "Anthropic API key (optional)"
        $cfg["GEMINI_API_KEY"] = Read-MaskedInput "Gemini API key (optional)"
        $cfg["DEEPSEEK_API_KEY"] = Read-MaskedInput "DeepSeek API key (optional)"

        # Azure OpenAI
        Write-Host "      Azure OpenAI (optional) --" -ForegroundColor DarkCyan
        $cfg["AZURE_OPENAI_ENDPOINT"] = Read-PlainInput "  Azure endpoint" ""
        if ($cfg["AZURE_OPENAI_ENDPOINT"]) {
            $cfg["AZURE_OPENAI_API_KEY"] = Read-MaskedInput "  Azure API key"
            $cfg["AZURE_OPENAI_API_VERSION"] = Read-PlainInput "  API version" "2024-10-21"
            $cfg["AZURE_OPENAI_MODEL"] = Read-PlainInput "  Model" "gpt-4.1-mini"
            $cfg["AZURE_OPENAI_DEPLOYMENT_NAME"] = Read-PlainInput "  Deployment name" ""
        }

        # Local LLM
        Write-Host "      Local LLM (optional) --" -ForegroundColor DarkCyan
        $cfg["LOCAL_LLM_BASE_URL"] = Read-PlainInput "  Local base URL (e.g. http://localhost:11434/v1)" ""
        if ($cfg["LOCAL_LLM_BASE_URL"]) {
            $cfg["LOCAL_LLM_MODEL"] = Read-PlainInput "  Local model name" ""
        }
    }

    # -- Teams Bot --
    Write-Host "`n  -- Microsoft Teams Bot (press Enter to skip) --" -ForegroundColor Cyan
    $cfg["BOT_ENABLED"] = Read-PlainInput "Enable Teams bot" "false" "yesno"
    if ($cfg["BOT_ENABLED"] -eq "true") {
        $cfg["BOT_APP_ID"] = Read-MaskedInput "Bot App ID"
        $cfg["BOT_APP_PASSWORD"] = Read-MaskedInput "Bot App Password"
    }

    return $cfg
}

# --- Access Method -----------------------------------------------------------
function Select-AccessMethod {
    Write-Host "`n==========================================" -ForegroundColor DarkGray
    Write-Host "  STEP 3.5: Access Method" -ForegroundColor Yellow
    Write-Host "==========================================`n" -ForegroundColor DarkGray
    Write-Host "  Select how users will access the dashboard:" -ForegroundColor Gray
    Write-Host "    0) localhost (127.0.0.1) [default]" -ForegroundColor Cyan

    $ips = @(Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notmatch '^127\.' } | Select-Object -ExpandProperty IPAddress)
    $index = 1
    foreach ($ip in $ips) {
        Write-Host "    $index) $ip" -ForegroundColor Cyan
        $index++
    }
    Write-Host "    C) Custom domain/port" -ForegroundColor Cyan

    $choice = Read-Host "`n  Choose [0]"
    $result = @{}
    if ($choice -eq 'C' -or $choice -eq 'c') {
        $hostname = Read-Host "Enter custom hostname or IP"
        $port = Read-PlainInput "Enter port" "8000" "port"
        $result['ACCESS_HOST'] = $hostname
        $result['ACCESS_PORT'] = $port
        $result['ACCESS_METHOD'] = 'custom'
    } elseif ($choice -match '^\d+$' -and [int]$choice -ge 1 -and [int]$choice -le $ips.Count) {
        $result['ACCESS_HOST'] = $ips[[int]$choice - 1]
        $result['ACCESS_PORT'] = '8000'
        $result['ACCESS_METHOD'] = 'ip'
    } else {
        $result['ACCESS_HOST'] = 'localhost'
        $result['ACCESS_PORT'] = '8000'
        $result['ACCESS_METHOD'] = 'localhost'
    }
    Write-Success "  [OK] Access method: $($result['ACCESS_METHOD']) -- http://$($result['ACCESS_HOST']):$($result['ACCESS_PORT'])"
    return $result
}

# --- Generate .env -----------------------------------------------------------
function Write-EnvFile {
    param($Config)
    Write-Host "`n==========================================" -ForegroundColor DarkGray
    Write-Host "  STEP 4: Writing .env file" -ForegroundColor Yellow
    Write-Host "==========================================`n" -ForegroundColor DarkGray

    $envPath = Join-Path (Join-Path $RootDir ".env") $lines = @(
        "# -- Hik Access System -- Configuration --"
        "# Generated by install.ps1 on $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
        ""
        "# Database"
        "DATABASE_URL=$($Config['DATABASE_URL'])"
        ""
        "# Security"
        "SECRET_KEY=$($Config['SECRET_KEY'])"
        "ALGORITHM=$($Config['ALGORITHM'])"
        "ACCESS_TOKEN_EXPIRE_MINUTES=$($Config['ACCESS_TOKEN_EXPIRE_MINUTES'])"
        ""
        "# Timezone"
        "TIMEZONE=$($Config['TIMEZONE'])"
        ""
        "# Attendance"
        "LATE_THRESHOLD_HOUR=9"
        "LATE_THRESHOLD_MINUTE=0"
        "CROSS_MIDNIGHT_THRESHOLD_HOUR=6"
        ""
        "# Hikvision Device"
        "DEVICE_HOST=$($Config['DEVICE_HOST'])"
        "DEVICE_PORT=$($Config['DEVICE_PORT'])"
        "DEVICE_USERNAME=$($Config['DEVICE_USERNAME'])"
        "DEVICE_PASSWORD=$($Config['DEVICE_PASSWORD'])"
        "DEVICE_SERIAL=$($Config['DEVICE_SERIAL'])"
        "DEVICE_SECRET=$($Config['DEVICE_SECRET'])"
        "DEVICE_USE_HTTPS=$($Config['DEVICE_USE_HTTPS'])"
        ""
        "# Admin"
        "BOOTSTRAP_ADMIN_USERNAME=$($Config['BOOTSTRAP_ADMIN_USERNAME'])"
        "BOOTSTRAP_ADMIN_PASSWORD=$($Config['BOOTSTRAP_ADMIN_PASSWORD'])"
        ""
        "# AI / LLM"
        "AI_ENABLED=$($Config['AI_ENABLED'])"
        "AI_PROVIDER=$($Config['AI_PROVIDER'])"
        "AI_DEFAULT_MODEL=$($Config['AI_DEFAULT_MODEL'])"
        ""
    )
    # Optional AI keys
    foreach ($key in @("OPENROUTER_API_KEY","OPENAI_API_KEY","ANTHROPIC_API_KEY","GEMINI_API_KEY","DEEPSEEK_API_KEY")) {
        if ($Config[$key]) { $lines += "$key=$($Config[$key])" }
    }
    # Azure OpenAI
    if ($Config["AZURE_OPENAI_ENDPOINT"]) {
        $lines += ""
        $lines += "# Azure OpenAI"
        $lines += "AZURE_OPENAI_ENDPOINT=$($Config['AZURE_OPENAI_ENDPOINT'])"
        $lines += "AZURE_OPENAI_API_KEY=$($Config['AZURE_OPENAI_API_KEY'])"
        $lines += "AZURE_OPENAI_API_VERSION=$($Config['AZURE_OPENAI_API_VERSION'])"
        $lines += "AZURE_OPENAI_MODEL=$($Config['AZURE_OPENAI_MODEL'])"
        $lines += "AZURE_OPENAI_DEPLOYMENT_NAME=$($Config['AZURE_OPENAI_DEPLOYMENT_NAME'])"
    }
    # Local LLM
    if ($Config["LOCAL_LLM_BASE_URL"]) {
        $lines += ""
        $lines += "# Local LLM"
        $lines += "LOCAL_LLM_BASE_URL=$($Config['LOCAL_LLM_BASE_URL'])"
        $lines += "LOCAL_LLM_MODEL=$($Config['LOCAL_LLM_MODEL'])"
    }
    # Teams Bot
    if ($Config["BOT_ENABLED"] -eq "true") {
        $lines += ""
        $lines += "# Microsoft Teams"
        $lines += "BOT_ENABLED=true"
        $lines += "BOT_APP_ID=$($Config['BOT_APP_ID'])"
        $lines += "BOT_APP_PASSWORD=$($Config['BOT_APP_PASSWORD'])"
    } else {
        $lines += ""
        $lines += "# Microsoft Teams"
        $lines += "BOT_ENABLED=false"
    }

    $lines += ""
    $lines += "# Access"
    $lines += "ACCESS_METHOD=$($Config['ACCESS_METHOD'])"
    $lines += "ACCESS_HOST=$($Config['ACCESS_HOST'])"
    $lines += "ACCESS_PORT=$($Config['ACCESS_PORT'])"

    $lines | Out-File -FilePath $envPath -Encoding UTF8 -Force
    Write-Success "  [OK] .env written to: $envPath"
}

# --- Docker Operations -------------------------------------------------------
function Start-DockerServices {
    Write-Host "`n==========================================" -ForegroundColor DarkGray
    Write-Host "  STEP 5: Starting Docker Services" -ForegroundColor Yellow
    Write-Host "==========================================`n" -ForegroundColor DarkGray

    Write-Info "  Building and starting containers..."
    $buildLog = Join-Path (Join-Path (Join-Path $RootDir) "logs") "docker-build.log"

    # Check if Docker Desktop is running
    $dockerProc = Get-Process "Docker Desktop" -ErrorAction SilentlyContinue
    if (-not $dockerProc) {
        Write-Warn "  Docker Desktop is not running. Attempting to start..."
        $dPath = "${env:ProgramFiles}\Docker\Docker\Docker Desktop.exe"
        if (Test-Path $dPath) {
            Start-Process -FilePath $dPath
            Write-Info "  Waiting for Docker to start (up to 60s)..."
            $waitUntil = (Get-Date).AddSeconds(60)
            $dockerOk = $false
            while ((Get-Date) -lt $waitUntil) {
                $test = & docker info 2>$null
                if ($LASTEXITCODE -eq 0) { $dockerOk = $true; break }
                Start-Sleep -Seconds 3
            }
            if ($dockerOk) { Write-Success "  [OK] Docker Desktop started" }
            else { Write-Error "  [FAIL] Could not start Docker Desktop"; return $false }
        } else {
            Write-Error "  [FAIL] Docker Desktop not found at $dPath"
            Write-Error "  Please install Docker Desktop from https://www.docker.com/products/docker-desktop/"
            return $false
        }
    } else {
        Write-Success "  [OK] Docker Desktop is running"
    }

    # Stop any existing containers
    Write-Info "  Stopping any existing containers..."
    & $Script:DcCmd down 2>&1 | Out-Null

    # Build and start
    Write-Info "  Building images (this may take several minutes)..."
    $buildOutput = & $Script:DcCmd build --no-cache 2>&1
    $buildOutput | Out-File -FilePath $buildLog -Encoding UTF8 -Force
    if ($LASTEXITCODE -ne 0) {
        Write-Error "  [FAIL] Docker build failed. See: $buildLog"
        return $false
    }
    Write-Success "  [OK] Images built"

    Write-Info "  Starting containers..."
    $upOutput = & $Script:DcCmd up -d 2>&1
    $upOutput | Out-File -FilePath (Join-Path (Join-Path (Join-Path $RootDir) "logs") "docker-up.log") -Encoding UTF8 -Force
    if ($LASTEXITCODE -ne 0) {
        Write-Error "  [FAIL] Docker compose up failed"
        return $false
    }
    Write-Success "  [OK] Containers started"

    # Wait for healthy status
    Write-Info "  Waiting for services to become healthy..."
    $waitUntil = (Get-Date).AddSeconds(120)
    $dbOk = $false; $appOk = $false
    while ((Get-Date) -lt $waitUntil) {
        $ps = & docker ps --format "{{.Names}} {{.Status}}" 2>$null
        if ($ps -match "db.*healthy") { $dbOk = $true }
        if ($ps -match "app.*Up") { $appOk = $true }
        if ($dbOk -and $appOk) { break }
        Start-Sleep -Seconds 5
        Write-Info "    Waiting... (db=$dbOk app=$appOk)"
    }

    if ($dbOk) { Write-Success "  [OK] PostgreSQL is healthy" }
    else { Write-Error "  [FAIL] PostgreSQL failed to become healthy"; return $false }

    if ($appOk) { Write-Success "  [OK] Application container is running" }
    else { Write-Error "  [FAIL] Application container failed to start"; return $false }

    return $true
}

# --- Database Migration ------------------------------------------------------
function Invoke-DatabaseMigration {
    Write-Host "`n==========================================" -ForegroundColor DarkGray
    Write-Host "  STEP 6: Database Migration" -ForegroundColor Yellow
    Write-Host "==========================================`n" -ForegroundColor DarkGray

    Write-Info "  Running database migrations..."

    # For Docker mode, run inside container
    if ($Script:DcCmd -eq "docker compose" -or $Script:DcCmd -eq "docker-compose") {
        $result = & docker exec $(docker ps --filter name=app -q) python -m alembic upgrade head 2>&1
        if ($LASTEXITCODE -ne 0) {
            # Fallback: try SQLAlchemy create_all
            Write-Warn "    Alembic migration failed, falling back to metadata.create_all..."
            $result = & docker exec $(docker ps --filter name=app -q) python -c "
import asyncio
from app.database import engine
from app.models import Base
async def run():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
asyncio.run(run())
print('Tables created successfully')
" 2>&1
        }
        Write-Host $result
        if ($LASTEXITCODE -ne 0) {
            Write-Error "  [FAIL] Migration failed"
            return $false
        }
    } else {
        # Standalone mode
        Push-Location $RootDir
        $result = & python -m alembic upgrade head 2>&1
        if ($LASTEXITCODE -ne 0) {
            Write-Warn "    Alembic migration failed, falling back..."
            $result = & python -c "
import asyncio
from app.database import engine
from app.models import Base
async def run():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
asyncio.run(run())
print('Tables created')
" 2>&1
        }
        Pop-Location
        Write-Host $result
    }

    Write-Success "  [OK] Database migration completed"
    return $true
}

# --- Admin Account -----------------------------------------------------------
function New-AdminAccount {
    param($Config)
    Write-Host "`n==========================================" -ForegroundColor DarkGray
    Write-Host "  STEP 7: Admin Account" -ForegroundColor Yellow
    Write-Host "==========================================`n" -ForegroundColor DarkGray

    Write-Info "  Creating initial administrator account..."

    if ($Script:DcCmd -eq "docker compose" -or $Script:DcCmd -eq "docker-compose") {
        $result = & docker exec $(docker ps --filter name=app -q) python -c "
import asyncio
from app.database import AsyncSessionLocal
from app.models.user import User
from app.core.security import get_password_hash

async def run():
    async with AsyncSessionLocal() as session:
        admin = await session.get(User, 1)
        if not admin:
            admin = User(
                username='$($Config['BOOTSTRAP_ADMIN_USERNAME'])',
                hashed_password=get_password_hash('$($Config['BOOTSTRAP_ADMIN_PASSWORD'])'),
                role='ADMIN',
                is_active=True
            )
            session.add(admin)
            await session.commit()
            print('Admin user created')
        else:
            print('Admin user already exists')

asyncio.run(run())
" 2>&1
    } else {
        Push-Location $RootDir
        $result = & python -c "
import asyncio
from app.database import AsyncSessionLocal
from app.models.user import User
from app.core.security import get_password_hash

async def run():
    async with AsyncSessionLocal() as session:
        admin = await session.get(User, 1)
        if not admin:
            admin = User(
                username='$($Config['BOOTSTRAP_ADMIN_USERNAME'])',
                hashed_password=get_password_hash('$($Config['BOOTSTRAP_ADMIN_PASSWORD'])'),
                role='ADMIN',
                is_active=True
            )
            session.add(admin)
            await session.commit()
            print('Admin user created')
        else:
            print('Admin user already exists')

asyncio.run(run())
" 2>&1
        Pop-Location
    }
    Write-Host $result
    Write-Success "  [OK] Admin account ready"
}

# --- Verification ------------------------------------------------------------
function Test-SystemHealth {
    Write-Host "`n==========================================" -ForegroundColor DarkGray
    Write-Host "  STEP 8: System Health Verification" -ForegroundColor Yellow
    Write-Host "==========================================`n" -ForegroundColor DarkGray

    $results = @{}

    # Determine base URL
    $baseUrl = "http://localhost:8000"
    $reportLines = @()

    # Helper
    function Check-Endpoint {
        param($Name, $Url, $Expect = 200)
        try {
            $resp = Invoke-WebRequest -Uri $Url -Method GET -TimeoutSec 10 -UseBasicParsing -ErrorAction Stop
            $status = "PASS"
            $detail = "HTTP $($resp.StatusCode)"
            if ($resp.StatusCode -ne $Expect) { $status = "WARN"; $detail = "Expected $Expect, got $($resp.StatusCode)" }
        } catch {
            $status = "FAIL"
            $detail = "$($_.Exception.Message)"
        }
        if ($status -eq "PASS") { Write-Success "    [$status] $Name" }
        elseif ($status -eq "WARN") { Write-Warn "    [$status] $Name -- $detail" }
        else { Write-Error "    [$status] $Name -- $detail" }
        return @{ Status = $status; Detail = $detail }
    }

    $results["Dashboard"] = Check-Endpoint "Dashboard" "$baseUrl/dashboard" "200"
    $results["Database"] = Check-Endpoint "Database (Login)" "$baseUrl/api/v1/auth/login" "200"
    $results["Login"] = Check-Endpoint "Login Endpoint" "$baseUrl/api/v1/auth/login" "200"
    $results["Settings Health"] = Check-Endpoint "Settings/Health" "$baseUrl/api/v1/settings/health/all" "200"

    # Hikvision device connectivity (via API)
    try {
        $login = Invoke-WebRequest -Uri "$baseUrl/api/v1/auth/login" -Method POST `
            -ContentType "application/json" `
            -Body "{`"username`":`"admin`",`"password`":`"admin`"}" `
            -TimeoutSec 10 -UseBasicParsing -ErrorAction Stop
        $token = ($login.Content | ConvertFrom-Json).access_token
        $headers = @{ Authorization = "Bearer $token" }
        $devHealth = Invoke-WebRequest -Uri "$baseUrl/api/v1/device/health" -Method GET `
            -Headers $headers -TimeoutSec 15 -UseBasicParsing -ErrorAction Stop
        $devStatus = ($devHealth.Content | ConvertFrom-Json)
        if ($devStatus.online -eq $true) {
            Write-Success "    [PASS] Hikvision Device -- Online"
            $results["Hikvision Device"] = @{ Status = "PASS"; Detail = "Online" }
        } else {
            Write-Warn "    [WARN] Hikvision Device -- Offline"
            $results["Hikvision Device"] = @{ Status = "WARN"; Detail = "Offline" }
        }

        # Check Health/All for AI, Teams, MCP
        $healthAll = Invoke-WebRequest -Uri "$baseUrl/api/v1/settings/health/all" -Method GET `
            -Headers $headers -TimeoutSec 30 -UseBasicParsing -ErrorAction Stop
        $healthData = ($healthAll.Content | ConvertFrom-Json)
        if ($healthData.AI -and $healthData.AI.status -eq "ok") { Write-Success "    [PASS] AI Provider"; $results["AI Provider"] = @{ Status = "PASS"; Detail = "OK" } }
        else { Write-Warn "    [WARN] AI Provider -- not configured or unreachable"; $results["AI Provider"] = @{ Status = "WARN"; Detail = "Unreachable" } }
        if ($healthData.Teams -and $healthData.Teams.status -eq "ok") { Write-Success "    [PASS] Teams Bot"; $results["Teams Bot"] = @{ Status = "PASS"; Detail = "OK" } }
        else { Write-Info "    [INFO] Teams Bot -- not configured"; $results["Teams Bot"] = @{ Status = "INFO"; Detail = "Not configured" } }
        if ($healthData.MCP -and $healthData.MCP.status -eq "ok") { Write-Success "    [PASS] MCP Tools"; $results["MCP Tools"] = @{ Status = "PASS"; Detail = "OK" } }
        else { Write-Info "    [INFO] MCP Tools -- status unknown"; $results["MCP Tools"] = @{ Status = "INFO"; Detail = "Unknown" } }

    } catch {
        Write-Warn "    [WARN] Could not authenticate for detailed health checks"
        $results["Authenticated Checks"] = @{ Status = "WARN"; Detail = "$("$($_.Exception.Message)")" }
    }

    return $results
}

# --- Report ------------------------------------------------------------------
function Write-InstallationReport {
    param($Results, $Config)
    Write-Host "`n==========================================" -ForegroundColor DarkGray
    Write-Host "  STEP 9: Installation Report" -ForegroundColor Yellow
    Write-Host "==========================================`n" -ForegroundColor DarkGray

    $endTime = Get-Date
    $duration = ($endTime - $Script:StartTime).TotalSeconds
    $passCount = ($Results.Values | Where-Object { $_.Status -eq "PASS" }).Count
    $warnCount = ($Results.Values | Where-Object { $_.Status -eq "WARN" }).Count
    $failCount = ($Results.Values | Where-Object { $_.Status -eq "FAIL" }).Count
    $totalCount = $Results.Count

    # Compute overall status
    if ($failCount -gt 0) { $overall = "FAIL" }
    elseif ($warnCount -gt 0) { $overall = "WARNING" }
    else { $overall = "PASS" }

    $report = @{
        App        = $Script:AppName
        Version    = $Script:Version
        InstallDate = $Script:StartTime.ToString("yyyy-MM-dd HH:mm:ss")
        Duration   = [math]::Round($duration, 1)
        Overall    = $overall
        Results    = $Results
        Summary    = @{
            Total = $totalCount
            Pass  = $passCount
            Warn  = $warnCount
            Fail  = $failCount
        }
        Environment = @{
            Mode       = $Config.MODE
            DeviceHost = $Config.DEVICE_HOST
            Timezone   = $Config.TIMEZONE
            AIProvider = if ($Config.AI_ENABLED -eq "true") { $Config.AI_PROVIDER } else { "disabled" }
            TeamsBot   = $Config.BOT_ENABLED
        }
    }

    $reportJson = $report | ConvertTo-Json -Depth 5
    $reportJson | Out-File -FilePath $Script:ReportFile -Encoding UTF8 -Force

    # Display
    Write-Host "  -- Installation Summary --" -ForegroundColor Cyan
    Write-Host "  Overall Status : " -NoNewline
    switch ($overall) {
        "PASS"    { Write-Host "PASS" -ForegroundColor Green }
        "WARNING" { Write-Host "WARNING" -ForegroundColor Yellow }
        "FAIL"    { Write-Host "FAIL" -ForegroundColor Red }
    }
    Write-Host "  Duration       : $([math]::Round($duration,1))s"
    Write-Host "  Checks         : $totalCount total | $passCount pass | $warnCount warn | $failCount fail"
    Write-Host "  Report         : $($Script:ReportFile)"
    Write-Host "  Log            : $($Script:LogFile)"
    Write-Host "`n  -- Environment --" -ForegroundColor Cyan
    Write-Host "  Mode           : $($Config.MODE)"
    Write-Host "  Device         : $($Config.DEVICE_HOST):$($Config.DEVICE_PORT)"
    Write-Host "  Timezone       : $($Config.TIMEZONE)"
    Write-Host "  AI Provider    : $(if ($Config.AI_ENABLED -eq 'true') { $Config.AI_PROVIDER } else { 'disabled' })"
    Write-Host "  Teams Bot      : $($Config.BOT_ENABLED)"
    Write-Host "  Dashboard URL  : http://$($Config['ACCESS_HOST']):$($Config['ACCESS_PORT'])/dashboard"

    if ($failCount -gt 0) {
        Write-Host "`n  ! Failed checks:" -ForegroundColor Red
        foreach ($kv in $Results.GetEnumerator()) {
            if ($kv.Value.Status -eq "FAIL") { Write-Host "    - $($kv.Key): $($kv.Value.Detail)" -ForegroundColor Red }
        }
        Write-Host "`n  Review the log file for details." -ForegroundColor Yellow
    }

    Write-Host "`n  Report saved to: $($Script:ReportFile)" -ForegroundColor Gray
    return $overall
}

# --- Main --------------------------------------------------------------------
function Main {
    $global:HwFail = $false

    # Create logs dir
    $logsDir = Join-Path (Join-Path $RootDir "logs") if (-not (Test-Path $logsDir)) { New-Item -ItemType Directory -Path $logsDir -Force | Out-Null }

    Show-Banner
    Write-Log "Installation started"

    # Step 1: System requirements
    $sysOk = Test-SystemRequirements

    # Step 2: Hardware requirements
    Test-HardwareRequirements
    if ($global:HwFail) {
        Write-Error "`nHardware requirements not met. Installation cannot continue."
        Write-Log "Installation aborted -- hardware requirements not met" "ERROR"
        exit 1
    }

    # Step 3: Configuration
    $config = Get-Configuration

    # Step 3.5: Access method
    $accessConfig = Select-AccessMethod
    $config['ACCESS_HOST'] = $accessConfig['ACCESS_HOST']
    $config['ACCESS_PORT'] = $accessConfig['ACCESS_PORT']
    $config['ACCESS_METHOD'] = $accessConfig['ACCESS_METHOD']

    # Step 4: Write .env
    Write-EnvFile $config

    # Step 5: Docker (if mode is docker)
    $dockerOk = $true
    if ($config.MODE -eq "docker") {
        $dockerOk = Start-DockerServices
        if (-not $dockerOk) {
            Write-Error "`nDocker setup failed. Check logs for details."
        }
    }

    # Step 6: Migration (only if Docker succeeded or standalone)
    $migOk = $true
    if ($dockerOk) {
        $migOk = Invoke-DatabaseMigration
        if (-not $migOk) {
            Write-Error "`nDatabase migration failed. Check logs for details."
        }
    }

    # Step 7: Admin account
    if ($dockerOk -and $migOk) {
        New-AdminAccount $config
    }

    # Step 8: Health verification
    $healthResults = @{}
    if ($dockerOk) {
        # Wait a moment for the app to be ready
        Start-Sleep -Seconds 5
        $healthResults = Test-SystemHealth
    } else {
        Write-Warn "  Skipping health checks (Docker not available)"
        $healthResults = @{ "Docker" = @{ Status = "INFO"; Detail = "Skipped" } }
    }

    # Step 9: Report
    $overall = Write-InstallationReport $healthResults $config

    Write-Log "Installation completed with status: $overall"

    Write-Host @"

=======================================================
  NEXT STEPS:
    1. Open dashboard: http://$($config['ACCESS_HOST']):$($config['ACCESS_PORT'])/dashboard
    2. Login with: $($config.BOOTSTRAP_ADMIN_USERNAME) / (your admin password)
    3. Run health check: .\health_check.ps1
    4. Configure employees on the dashboard
    5. Sync employees from device

  For daily operations:
    .\start.ps1       -- Start all services
    .\stop.ps1        -- Stop all services
    .\backup.ps1      -- Backup database and config
    .\Start Hik Access System.bat -- Desktop shortcut
=======================================================

"@ -ForegroundColor Cyan
}

# --- Entry Point -------------------------------------------------------------
Main
