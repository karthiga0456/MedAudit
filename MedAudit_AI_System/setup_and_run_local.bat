@echo off
echo ===================================================
echo   MedAudit AI System - Local Setup and Runner
echo ===================================================

echo.
echo [1/4] Starting PostgreSQL...
docker run -d -p 5432:5432 -e POSTGRES_USER=mba_user -e POSTGRES_PASSWORD=mba_pass -e POSTGRES_DB=medical_bill_analyzer postgres:16-alpine

echo.
echo [2/4] Setting up Backend Virtual Environment...
cd backend
if not exist "venv\" (
    echo Creating virtual environment...
    python -m venv venv
)
echo Installing backend dependencies...
call venv\Scripts\python.exe -m pip install -r requirements.txt

echo.
echo [3/4] Setting up Frontend...
cd ..\frontend
echo Installing frontend dependencies...
call npm install
cd ..

echo.
echo [4/4] Launching Services in New Windows...

echo Starting Backend Server...
start "MedAudit Backend" cmd /k "cd backend && call venv\Scripts\activate.bat && set DATABASE_URL=postgresql+asyncpg://mba_user:mba_pass@localhost:5432/medical_bill_analyzer && set SECRET_KEY=local-dev-secret-key-min-32-chars-long && echo Running Database Setup and Training... && python ../scripts/seed_admin.py --train-model && echo Starting Uvicorn Server... && uvicorn app.main:app --reload --port 8000"

echo Starting Frontend Server...
start "MedAudit Frontend" cmd /k "cd frontend && npm run dev"

echo.
echo Done! Please check the newly opened command prompt windows.
echo - Backend API will be available at http://localhost:8000
echo - Frontend App will be available at http://localhost:5173
echo.
pause
