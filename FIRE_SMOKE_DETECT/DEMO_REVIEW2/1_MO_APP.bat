@echo off
chcp 65001 >nul
title FireWatch - may chu (KHONG dong cua so nay khi dang demo)
cd /d "%~dp0.."
echo Dang mo FireWatch tai http://localhost:8000 ...
start "" cmd /c "timeout /t 8 /nobreak >/dev/null & start http://localhost:8000"
".venv\Scripts\python.exe" scripts\run_app.py
pause
