@echo off

REM ==========================================
REM  File Translation System - Stop Script
REM  Windows version
REM ==========================================

echo Stopping all services...
echo.

REM Kill Celery worker window
taskkill /FI "WINDOWTITLE eq TranslateFiles-Celery" /T /F >nul 2>&1
if %errorlevel%==0 (
    echo [OK] Celery worker stopped
) else (
    echo [--] No Celery worker running
)

REM Kill FastAPI backend window
taskkill /FI "WINDOWTITLE eq TranslateFiles-Backend" /T /F >nul 2>&1
if %errorlevel%==0 (
    echo [OK] Backend stopped
) else (
    echo [--] No backend running
)

REM Kill Next.js frontend window
taskkill /FI "WINDOWTITLE eq TranslateFiles-Frontend" /T /F >nul 2>&1
if %errorlevel%==0 (
    echo [OK] Frontend stopped
) else (
    echo [--] No frontend running
)

REM Kill Redis window (only if started by deploy.bat)
taskkill /FI "WINDOWTITLE eq TranslateFiles-Redis" /T /F >nul 2>&1
if %errorlevel%==0 (
    echo [OK] Redis stopped
) else (
    echo [--] No Redis window to stop (may be running as a service)
)

echo.
echo All services stopped.
