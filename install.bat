@echo off
title Hik Access System Installer
setlocal enabledelayedexpansion

cd /d "%~dp0"

:: Read access config from .env
for /f "tokens=2 delims==" %%a in ('findstr "^ACCESS_HOST=" .env 2^>nul') do set ACCESS_HOST=%%a
for /f "tokens=2 delims==" %%a in ('findstr "^ACCESS_PORT=" .env 2^>nul') do set ACCESS_PORT=%%a
if not defined ACCESS_HOST set ACCESS_HOST=localhost
if not defined ACCESS_PORT set ACCESS_PORT=8000

:: Check admin
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo Requesting administrator privileges...
    powershell -Command "Start-Process '%~f0' -Verb RunAs -Wait"
    exit /b
)

cls
echo.
echo ============================================
echo   Hik Access System — Prerequisite Installer
echo ============================================
echo.
echo This will install everything needed:
echo   - WSL 2 + Virtual Machine Platform
echo   - Docker Desktop
echo   - Git for Windows
echo   - Python 3.12 (if needed for standalone mode)
echo.

:: ─── Logging ─────────────────────────────────────────────────────────────
set LOG_DIR=%~dp0logs
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"
set LOG_FILE=%LOG_DIR%\install-prereqs.log
echo [%DATE% %TIME%] Prerequisite installer started > "%LOG_FILE%"

call :LOG "========================================"
call :LOG "Checking and installing prerequisites..."
call :LOG "========================================"

:: ─── 1. Enable Windows Features (WSL 2 + Virtual Machine Platform) ──────
call :LOG "[1/5] Checking Windows features..."

dism /online /get-featureinfo /featurename:VirtualMachinePlatform >nul 2>&1
if %errorLevel% equ 0 (
    for /f "tokens=3" %%a in ('dism /online /get-featureinfo /featurename:VirtualMachinePlatform ^| find "State :"') do set VMP_STATE=%%a
) else set VMP_STATE=Disabled

if /i not "!VMP_STATE!"=="Enabled" (
    call :LOG "  Enabling Virtual Machine Platform..."
    echo   [1/5] Enabling Virtual Machine Platform (required for Docker)...
    dism /online /enable-feature /featurename:VirtualMachinePlatform /all /quiet /norestart >nul 2>&1
    call :LOG "  Virtual Machine Platform enabled (restart may be required)"
    set REBOOT_REQUIRED=1
) else (
    echo   [OK] Virtual Machine Platform is already enabled
    call :LOG "  Virtual Machine Platform already enabled"
)

dism /online /get-featureinfo /featurename:Microsoft-Windows-Subsystem-Linux >nul 2>&1
if %errorLevel% equ 0 (
    for /f "tokens=3" %%a in ('dism /online /get-featureinfo /featurename:Microsoft-Windows-Subsystem-Linux ^| find "State :"') do set WSL_STATE=%%a
) else set WSL_STATE=Disabled

if /i not "!WSL_STATE!"=="Enabled" (
    call :LOG "  Enabling WSL 2..."
    echo   [1/5] Enabling Windows Subsystem for Linux (WSL 2)...
    dism /online /enable-feature /featurename:Microsoft-Windows-Subsystem-Linux /all /quiet /norestart >nul 2>&1
    call :LOG "  WSL enabled (restart may be required)"
    set REBOOT_REQUIRED=1
) else (
    echo   [OK] WSL 2 is already enabled
    call :LOG "  WSL already enabled"
)

:: Set WSL 2 as default
wsl --set-default-version 2 >nul 2>&1
if !errorLevel! equ 0 (
    call :LOG "  WSL 2 set as default version"
) else (
    call :LOG "  Could not set WSL 2 as default (may need reboot)"
)

if defined REBOOT_REQUIRED (
    echo.
    echo   A system reboot is required to enable Windows features.
    echo   After reboot, run install.bat again to continue.
    call :LOG "  Rebooting to apply Windows feature changes..."
    echo.
    shutdown /r /t 10 /c "Hik Access System setup requires a reboot to enable WSL 2 and Virtual Machine Platform."
    echo   Rebooting in 10 seconds...
    pause
    exit /b 0
)
call :LOG "  Windows features OK"

:: ─── 2. Install Docker Desktop ──────────────────────────────────────────
call :LOG "[2/5] Checking Docker Desktop..."

where docker >nul 2>&1
if !errorLevel! neq 0 (
    echo   [2/5] Docker Desktop not found — downloading...
    call :LOG "  Docker Desktop not found, downloading..."
    
    :: Download Docker Desktop installer
    set DOCKER_INSTALLER=%TEMP%\DockerDesktopInstaller.exe
    powershell -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; (New-Object System.Net.WebClient).DownloadFile('https://desktop.docker.com/win/stable/Docker%20Desktop%20Installer.exe', '%DOCKER_INSTALLER%')" <nul
    
    if exist "%DOCKER_INSTALLER%" (
        call :LOG "  Installing Docker Desktop (this takes a few minutes)..."
        echo   [2/5] Installing Docker Desktop (silent install)...
        echo   This may take several minutes. Please wait...
        start /wait "" "%DOCKER_INSTALLER%" install --accept-license --quiet --backend=wsl-2
        if !errorLevel! equ 0 (
            echo   [OK] Docker Desktop installed
            call :LOG "  Docker Desktop installed successfully"
        ) else (
            echo   [WARN] Docker Desktop installer returned code !errorLevel!
            echo   You may need to install Docker Desktop manually from:
            echo   https://www.docker.com/products/docker-desktop/
            call :LOG "  Docker Desktop installer returned code !errorLevel!"
        )
        del "%DOCKER_INSTALLER%" >nul 2>&1
    ) else (
        echo   [FAIL] Could not download Docker Desktop installer
        echo   Please download manually from: https://www.docker.com/products/docker-desktop/
        call :LOG "  Failed to download Docker Desktop installer"
    )
) else (
    for /f "tokens=*" %%a in ('docker --version 2^>nul') do set DOCKER_VER=%%a
    echo   [OK] Docker Desktop is already installed: !DOCKER_VER!
    call :LOG "  Docker already installed: !DOCKER_VER!"
)

:: Start Docker Desktop if not running
call :LOG "  Checking if Docker Desktop is running..."
powershell -Command "if (-not (Get-Process 'Docker Desktop' -ErrorAction SilentlyContinue)) { Write-Host '  Starting Docker Desktop...'; Start-Process '${env:ProgramFiles}\Docker\Docker\Docker Desktop.exe' }" <nul

:: Wait for Docker to be ready
echo   Waiting for Docker Desktop to initialize (up to 120 seconds)...
call :LOG "  Waiting for Docker to become ready..."
set /a WAITED=0
:wait_docker
powershell -Command "& docker info --format '{{.ServerVersion}}' 2>$null" >nul 2>&1
if !errorLevel! equ 0 (
    echo   [OK] Docker Desktop is ready
    call :LOG "  Docker Desktop is ready"
) else (
    ping -n 4 127.0.0.1 >nul
    set /a WAITED+=3
    if !WAITED! lss 120 (
        goto wait_docker
    ) else (
        echo   [WARN] Docker Desktop did not become ready within 2 minutes
        echo   You may need to start Docker Desktop manually after installation
        call :LOG "  Docker Desktop did not become ready within timeout"
    )
)

:: ─── 3. Install Git ──────────────────────────────────────────────────────
call :LOG "[3/5] Checking Git..."

where git >nul 2>&1
if !errorLevel! neq 0 (
    echo   [3/5] Git not found — downloading...
    call :LOG "  Git not found, downloading..."
    
    set GIT_INSTALLER=%TEMP%\GitInstaller.exe
    powershell -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; (New-Object System.Net.WebClient).DownloadFile('https://github.com/git-for-windows/git/releases/download/v2.48.1.windows.1/Git-2.48.1-64-bit.exe', '%GIT_INSTALLER%')" <nul
    
    if exist "%GIT_INSTALLER%" (
        call :LOG "  Installing Git..."
        echo   [3/5] Installing Git for Windows...
        start /wait "" "%GIT_INSTALLER%" /SILENT /NORESTART /COMPONENTS="ext,ext\shellhere,ext\guihere,gitlfs,assoc"
        if !errorLevel! equ 0 (
            echo   [OK] Git installed
            call :LOG "  Git installed successfully"
        ) else (
            echo   [WARN] Git installer returned code !errorLevel!
            call :LOG "  Git installer returned code !errorLevel!"
        )
        del "%GIT_INSTALLER%" >nul 2>&1
    ) else (
        echo   [FAIL] Could not download Git installer
        call :LOG "  Failed to download Git installer"
    )
) else (
    for /f "tokens=*" %%a in ('git --version 2^>nul') do set GIT_VER=%%a
    echo   [OK] Git is already installed: !GIT_VER!
    call :LOG "  Git already installed: !GIT_VER!"
)

:: ─── 4. Install Python 3.12 (optional, for standalone mode) ──────────────
call :LOG "[4/5] Checking Python..."

where python >nul 2>&1
if !errorLevel! neq 0 (
    echo   [4/5] Python not found — downloading Python 3.12...
    call :LOG "  Python not found, downloading..."
    
    set PY_INSTALLER=%TEMP%\PythonInstaller.exe
    powershell -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; (New-Object System.Net.WebClient).DownloadFile('https://www.python.org/ftp/python/3.12.9/python-3.12.9-amd64.exe', '%PY_INSTALLER%')" <nul
    
    if exist "%PY_INSTALLER%" (
        call :LOG "  Installing Python..."
        echo   [4/5] Installing Python 3.12...
        start /wait "" "%PY_INSTALLER%" /quiet InstallAllUsers=1 PrependPath=1 Include_test=0
        if !errorLevel! equ 0 (
            echo   [OK] Python installed
            call :LOG "  Python installed successfully"
            :: Refresh PATH
            call refresh_path.cmd >nul 2>&1 || powershell -Command "[Environment]::SetEnvironmentVariable('Path', [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User'), 'Process')" <nul
        ) else (
            echo   [WARN] Python installer returned code !errorLevel!
            call :LOG "  Python installer returned code !errorLevel!"
        )
        del "%PY_INSTALLER%" >nul 2>&1
    ) else (
        echo   [FAIL] Could not download Python installer
        call :LOG "  Failed to download Python installer"
    )
) else (
    for /f "tokens=*" %%a in ('python --version 2^>nul') do set PY_VER=%%a
    echo   [OK] Python is already installed: !PY_VER!
    call :LOG "  Python already installed: !PY_VER!"
)

:: ─── 5. Summary ──────────────────────────────────────────────────────────
call :LOG "========================================"
call :LOG "Prerequisite installation complete"
call :LOG "========================================"

echo.
echo ============================================
echo   Prerequisite Installation Complete
echo ============================================
echo.
echo   Log file: %LOG_FILE%
echo.

:: ─── Launch PowerShell Installer ─────────────────────────────────────────
call :LOG "Launching main installer (install.ps1)..."
echo   Launching configuration wizard...

:: Refresh PATH in this session for newly installed tools
for %%i in (docker git python) do (
    where %%i >nul 2>&1
    if !errorLevel! neq 0 (
        call :LOG "  WARNING: %%i not found in PATH — may need a restart"
    )
)

powershell -ExecutionPolicy Bypass -File "%~dp0install.ps1"
set INSTALL_RESULT=%errorLevel%

if %INSTALL_RESULT% neq 0 (
    call :LOG "Main installer returned code %INSTALL_RESULT%"
    echo.
    echo Installation had issues. Check logs\install.log for details.
    pause
    exit /b 1
)

call :LOG "Installation completed successfully"

echo.
echo Installation complete. Press any key to open the dashboard.
pause >nul
start http://%ACCESS_HOST%:%ACCESS_PORT%/dashboard
exit /b 0

:: ─── Logging Helper ──────────────────────────────────────────────────────
:LOG
echo [%DATE% %TIME%] %~1 >> "%LOG_FILE%"
echo %~1
exit /b 0
