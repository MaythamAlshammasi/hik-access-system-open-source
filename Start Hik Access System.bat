@echo off
title Hik Access System

:: Check admin rights
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo Requesting administrator privileges...
    powershell -Command "Start-Process '%~f0' -Verb RunAs -Wait"
    exit /b
)

cd /d "%~dp0"

:: Read access config from .env
for /f "tokens=2 delims==" %%a in ('findstr "^ACCESS_HOST=" .env 2^>nul') do set ACCESS_HOST=%%a
for /f "tokens=2 delims==" %%a in ('findstr "^ACCESS_PORT=" .env 2^>nul') do set ACCESS_PORT=%%a
if not defined ACCESS_HOST set ACCESS_HOST=localhost
if not defined ACCESS_PORT set ACCESS_PORT=8000

echo.
echo ============================================
echo   Hik Access System — Starting Platform
echo ============================================
echo.

:: Run startup
powershell -ExecutionPolicy Bypass -File "start.ps1" -NoProfile
if %errorLevel% neq 0 (
    echo.
    echo Startup encountered issues. Check logs\startup.log.
    pause
    exit /b 1
)

:: Wait for dashboard to respond
echo.
echo Waiting for dashboard to respond...
set /a count=0
:waitloop
set /a count+=1
if %count% gtr 30 (
    echo Dashboard did not respond in time. Check logs\startup.log.
    pause
    exit /b 1
)
timeout /t 2 /nobreak >nul
powershell -Command "try { $r=Invoke-WebRequest -Uri 'http://%ACCESS_HOST%:%ACCESS_PORT%/dashboard' -TimeoutSec 5 -UseBasicParsing -ErrorAction Stop; if($r.StatusCode -eq 200){exit 0}} catch{}; exit 1"
if %errorLevel% neq 0 goto waitloop

:: Open dashboard
start http://%ACCESS_HOST%:%ACCESS_PORT%/dashboard

echo.
echo ============================================
echo   Hik Access System is running
echo   Dashboard: http://%ACCESS_HOST%:%ACCESS_PORT%/dashboard
echo ============================================
echo.
echo Press any key to close this window (services continue in background).
pause >nul
