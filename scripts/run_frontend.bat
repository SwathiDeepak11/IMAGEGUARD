@echo off
title IMAGEGUARD AI - Frontend
cd /d "%~dp0..\frontend"
echo IMAGEGUARD AI frontend  -  http://localhost:5173
echo Close this window or run STOP_PROJECT.bat to stop it.
echo.
call npm run dev
echo.
echo The frontend has stopped. Scroll up to read any error message.
pause
