@echo off
cd /d "%~dp0backend"
call .venv\Scripts\activate.bat || (echo Run setup-windows.bat first. & pause & exit /b 1)
python -m pytest -v
pause
