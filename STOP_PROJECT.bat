@echo off
setlocal
title IMAGEGUARD AI - Stop
echo Stopping IMAGEGUARD AI...
taskkill /FI "WINDOWTITLE eq IMAGEGUARD AI - Backend*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq IMAGEGUARD AI - Frontend*" /T /F >nul 2>&1
rem Anything still listening on the two application ports belongs to IMAGEGUARD AI - stop it too.
powershell -NoProfile -Command "foreach ($p in 8000,5173) { Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue } }"
echo Done. The backend (port 8000) and the frontend (port 5173) are stopped.
timeout /t 3 >nul
exit /b 0
