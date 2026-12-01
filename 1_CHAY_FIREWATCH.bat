@echo off
chcp 65001 >nul
title FireWatch - May chu Giam sat & Canh bao Chay
cd /d "%~dp0FIRE_SMOKE_DETECT"
echo =====================================================================
echo                DANG KHOI CHAY HE THONG FIREWATCH...
echo =====================================================================
echo  * May chu web: http://localhost:8000
echo  * Giao dien: React 19 + Tailwind v4 (Industrial Mission-Control)
echo  * Trinh duyet se tu dong mo sau 3 giay...
echo.
echo  Luu y: Vui long khong tat cua so nay trong khi dang su dung/demo.
echo =====================================================================
start "" cmd /c "timeout /t 3 /nobreak >nul & start http://localhost:8000"
".venv\Scripts\python.exe" scripts\run_app.py
pause
