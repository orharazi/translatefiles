@echo off
setlocal enabledelayedexpansion

REM ==========================================
REM  File Translation System - Deploy Script
REM  Windows version
REM ==========================================

echo ==========================================
echo  Deploying File Translation System
echo ==========================================
echo.

REM Get the project root directory (parent of scripts/)
set "PROJECT_DIR=%~dp0.."
set "BACKEND_DIR=%PROJECT_DIR%\backend"
set "FRONTEND_DIR=%PROJECT_DIR%\frontend"
set "LOGS_DIR=%PROJECT_DIR%\logs"

REM Step 1: Stop existing services
echo [Step 1] Stopping existing services...
call "%~dp0stop.bat"
echo.

REM Step 2: Create logs directory
if not exist "%LOGS_DIR%" mkdir "%LOGS_DIR%"

REM Step 3: Check Redis
echo [Step 2] Checking Redis...
redis-cli ping >nul 2>&1
if %errorlevel%==0 (
    echo [OK] Redis is running
) else (
    echo [WARN] Redis is not running. Attempting to start...
    start "TranslateFiles-Redis" cmd /k "title TranslateFiles-Redis && redis-server"
    timeout /t 3 /nobreak >nul
    redis-cli ping >nul 2>&1
    if !errorlevel!==0 (
        echo [OK] Redis started successfully
    ) else (
        echo [ERROR] Failed to start Redis.
        echo.
        echo Install Redis for Windows using one of these options:
        echo   1. WSL:      wsl --install ^& wsl sudo apt install redis-server
        echo   2. Memurai:  https://www.memurai.com/
        echo   3. Docker:   docker run -d -p 6379:6379 redis
        echo.
        exit /b 1
    )
)
echo.

REM Step 4: Setup Python virtual environment
echo [Step 3] Setting up backend...
cd /d "%BACKEND_DIR%"

if exist "venv\Scripts\activate.bat" (
    echo [OK] Virtual environment found
) else (
    echo Creating virtual environment...
    python -m venv venv
    if !errorlevel! neq 0 (
        echo [ERROR] Failed to create virtual environment.
        echo Make sure Python is installed and in your PATH.
        exit /b 1
    )
    call venv\Scripts\activate.bat
    echo Installing dependencies...
    pip install --upgrade pip >nul 2>&1
    pip install -r requirements.txt
    echo [OK] Virtual environment created and dependencies installed
)

REM Create storage directories
if not exist "user-generated-data\uploads" mkdir "user-generated-data\uploads"
if not exist "user-generated-data\processed" mkdir "user-generated-data\processed"
if not exist "user-generated-data\temp" mkdir "user-generated-data\temp"
echo [OK] Storage directories ready
echo.

REM Check .env file
if not exist "%BACKEND_DIR%\.env" (
    if exist "%BACKEND_DIR%\.env.example" (
        echo [WARN] .env file not found, copying from .env.example...
        copy "%BACKEND_DIR%\.env.example" "%BACKEND_DIR%\.env" >nul
        echo [WARN] Please edit backend\.env with your configuration before uploading files.
    ) else (
        echo [WARN] No .env or .env.example found in backend\
    )
)
echo.

REM Step 5: Start Celery worker
REM Note: --pool=solo is required on Windows (prefork pool is not supported)
echo [Step 4] Starting Celery worker...
start "" cmd /k "title TranslateFiles-Celery && cd /d "%BACKEND_DIR%" && call venv\Scripts\activate.bat && celery -A app.workers.celery_app worker --loglevel=info --pool=solo -Q translation,maintenance"
timeout /t 3 /nobreak >nul
echo [OK] Celery worker started (window: TranslateFiles-Celery)
echo.

REM Step 6: Start FastAPI backend
echo [Step 5] Starting FastAPI backend...
start "" cmd /k "title TranslateFiles-Backend && cd /d "%BACKEND_DIR%" && call venv\Scripts\activate.bat && uvicorn app.main:socket_app --reload --host 0.0.0.0 --port 8000"
timeout /t 3 /nobreak >nul
echo [OK] Backend started (window: TranslateFiles-Backend)
echo.

REM Step 7: Setup and start frontend
echo [Step 6] Setting up frontend...
cd /d "%FRONTEND_DIR%"

if not exist "node_modules" (
    echo Installing frontend dependencies...
    call npm install
    echo [OK] Frontend dependencies installed
) else (
    echo [OK] Frontend dependencies already installed
)
echo.

echo [Step 7] Starting Next.js dev server...
start "" cmd /k "title TranslateFiles-Frontend && cd /d "%FRONTEND_DIR%" && npm run dev"
timeout /t 5 /nobreak >nul
echo [OK] Frontend started (window: TranslateFiles-Frontend)
echo.

cd /d "%PROJECT_DIR%"

REM Summary
echo ==========================================
echo  Deployment Complete!
echo ==========================================
echo.
echo Services running (each in its own window):
echo   - Redis:    TranslateFiles-Redis
echo   - Celery:   TranslateFiles-Celery
echo   - Backend:  TranslateFiles-Backend  (http://localhost:8000)
echo   - Frontend: TranslateFiles-Frontend (http://localhost:3000)
echo.
echo API Documentation: http://localhost:8000/docs
echo.
echo To stop all services:
echo   scripts\stop.bat
echo.

endlocal
