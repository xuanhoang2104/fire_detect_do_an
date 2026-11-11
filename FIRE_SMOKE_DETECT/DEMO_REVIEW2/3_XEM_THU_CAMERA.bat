@echo off
chcp 65001 >nul
title Xem thu hinh camera 20 giay
cd /d "%~dp0.."
echo Mo luong RTSP 20 giay (nhan q de thoat som) ...
".venv\Scripts\python.exe" scripts\test_camera.py --rtsp --seconds 20
pause
