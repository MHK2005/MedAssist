@echo off
REM One-time setup on Windows. Double-click it, or run it from CMD.
REM Needs Python 3.11 or newer and Node 20 or newer on the PATH.
setlocal
cd /d "%~dp0"

echo === Checking Python ===
python --version || (echo Python is not installed or not on PATH. & goto :fail)

echo.
echo === Checking Node ===
call npm --version >nul 2>&1 || (echo Node.js is not installed. Get the LTS from https://nodejs.org & goto :fail)

echo.
echo === Backend: virtual environment and packages ===
cd backend
if not exist .venv python -m venv .venv || goto :fail
call .venv\Scripts\activate.bat || goto :fail
python -m pip install --upgrade pip >nul
pip install -r requirements-dev.txt || goto :fail

echo.
echo === Backend: configuration ===
python ..\scripts\make_env.py || goto :fail

echo.
echo === Backend: database ===
alembic upgrade head || goto :fail
python -m seeds.demo_all || goto :fail
call deactivate
cd ..

echo.
echo === Frontend: packages ===
cd frontend
call npm install || goto :fail
cd ..

echo.
echo ============================================================
echo  Setup finished.
echo  Start the backend:   start-backend.bat
echo  Start the frontend:  start-frontend.bat   (in a second window)
echo  Then open http://localhost:5173
echo ============================================================
pause
exit /b 0

:fail
echo.
echo Setup stopped at the step above. Copy everything in this window and send it over.
pause
exit /b 1
