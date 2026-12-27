@echo off
REM Clean setup for a real deployment of the app on one Windows machine.
REM Unlike setup-windows.bat this loads NO demo doctors, NO demo patient and
REM NO demo password. It creates an empty database and one admin account.
REM Doctors appear only after they register and an admin verifies them.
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
pip install -r requirements.txt || goto :fail

echo.
echo === Backend: configuration (generates new secret keys) ===
python ..\scripts\make_env.py || goto :fail

echo.
echo === Backend: empty database ===
alembic upgrade head || goto :fail

echo.
echo === Backend: symptom knowledge base (no accounts) ===
python -c "from seeds import demo_knowledge_base as k; raise SystemExit(k.main())" || goto :fail

echo.
echo === Create the admin account ===
python -m seeds.create_admin || goto :fail
call deactivate
cd ..

echo.
echo === Frontend: packages ===
cd frontend
call npm install || goto :fail
cd ..

echo.
echo ============================================================
echo  Setup finished. No demo accounts were created.
echo  Start the backend:   start-backend.bat
echo  Start the frontend:  start-frontend.bat   (in a second window)
echo  Then open http://localhost:5173 and sign in with the admin account.
echo ============================================================
pause
exit /b 0

:fail
echo.
echo Setup stopped at the step above. Copy everything in this window and send it over.
pause
exit /b 1
