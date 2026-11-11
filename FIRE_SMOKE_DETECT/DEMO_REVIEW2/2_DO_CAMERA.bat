@echo off
chcp 65001 >nul
title Do tim camera EZVIZ
cd /d "%~dp0.."
echo Dang quet mang hien tai tim camera (cong 554/8000/9010) ...
".venv\Scripts\python.exe" scripts\find_camera.py --update
echo.
echo Neu thay camera: IP moi da duoc ghi vao configs\camera.local.yaml
pause
