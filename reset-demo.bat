@echo off
REM Wipes the local SQLite database and rebuilds it with fresh demo data.
REM Also creates a new video appointment starting in 10 minutes.
cd /d "%~dp0backend"
call .venv\Scripts\activate.bat || (echo Run setup-windows.bat first. & pause & exit /b 1)
if exist medassist.db del medassist.db
alembic upgrade head && python -m seeds.demo_all
pause
