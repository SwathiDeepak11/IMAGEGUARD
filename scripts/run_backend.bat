@echo off
title IMAGEGUARD AI - Backend
cd /d "%~dp0..\backend"
echo IMAGEGUARD AI backend  -  http://127.0.0.1:8000   (API docs: http://127.0.0.1:8000/docs)
echo Close this window or run STOP_PROJECT.bat to stop it.
echo.
"%~dp0..\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
echo.
echo The backend has stopped. Scroll up to read any error message.
pause
