@echo off
setlocal EnableExtensions EnableDelayedExpansion
title IMAGEGUARD AI - Setup and Launcher
cd /d "%~dp0"
set "ROOT=%~dp0"
set "VENV=%ROOT%.venv"
set "VPY=%ROOT%.venv\Scripts\python.exe"
set "PY_EXE="

echo ============================================================
echo    IMAGEGUARD AI  -  Intelligent Image Forgery Detection
echo ============================================================
echo.

rem ------------------------------------------------------------
rem  Step 1 - Python
rem ------------------------------------------------------------
echo [1/7] Checking Python...
for %%V in (3.12 3.11) do (
  if not defined PY_EXE (
    py -%%V -c "import sys" >nul 2>&1
    if !errorlevel! equ 0 set "PY_EXE=py -%%V"
  )
)
if not defined PY_EXE (
  python -c "import sys; sys.exit(0 if (3,11) <= sys.version_info[:2] <= (3,13) else 1)" >nul 2>&1
  if !errorlevel! equ 0 set "PY_EXE=python"
)
if not defined PY_EXE (
  echo.
  echo [ERROR] Python 3.11 or 3.12 was not found.
  echo         1. Download it from https://www.python.org/downloads/windows/
  echo         2. In the installer, tick "Add python.exe to PATH".
  echo         3. Close this window, open a new one and run START_PROJECT.bat again.
  echo         Step-by-step help: docs\SETUP_GUIDE.md
  goto :fail
)
echo       Using: %PY_EXE%

rem ------------------------------------------------------------
rem  Step 2 - Node.js and npm
rem ------------------------------------------------------------
echo [2/7] Checking Node.js...
where node >nul 2>&1
if errorlevel 1 (
  echo.
  echo [ERROR] Node.js was not found.
  echo         1. Download the LTS version from https://nodejs.org/
  echo         2. Install it with the default options.
  echo         3. Close this window, open a new one and run START_PROJECT.bat again.
  echo         Step-by-step help: docs\SETUP_GUIDE.md
  goto :fail
)
where npm >nul 2>&1
if errorlevel 1 (
  echo [ERROR] npm was not found. Re-install Node.js from https://nodejs.org/
  goto :fail
)
for /f "delims=" %%i in ('node --version') do set "NODE_VER=%%i"
echo       Node.js !NODE_VER!

rem ------------------------------------------------------------
rem  Step 3 - virtual environment
rem ------------------------------------------------------------
echo [3/7] Preparing the Python virtual environment...
if not exist "%VPY%" (
  echo       Creating .venv ...
  %PY_EXE% -m venv "%VENV%"
  if errorlevel 1 (
    echo [ERROR] Could not create the virtual environment.
    goto :fail
  )
) else (
  echo       .venv already exists.
)

rem ------------------------------------------------------------
rem  Step 4 - Python dependencies
rem ------------------------------------------------------------
echo [4/7] Checking Python dependencies...
set "REQ=%ROOT%requirements.txt"
set "REQ_DONE=%VENV%\requirements.installed.txt"
set "NEED_PIP=1"
if exist "%REQ_DONE%" (
  fc /b "%REQ%" "%REQ_DONE%" >nul 2>&1
  if not errorlevel 1 set "NEED_PIP=0"
)
if "!NEED_PIP!"=="1" (
  echo       Installing packages. The first run downloads about 300 MB and can take a few minutes.
  "%VPY%" -m pip install --upgrade pip
  if errorlevel 1 echo       [WARNING] Could not upgrade pip - continuing with the current version.
  "%VPY%" -m pip install -r "%REQ%"
  if errorlevel 1 (
    echo.
    echo [ERROR] Installing the Python packages failed. Read the pip message above.
    echo         Common causes: no internet connection, a proxy or firewall, or an unsupported Python version.
    echo         Fix the problem and run START_PROJECT.bat again - it will resume.
    goto :fail
  )
  copy /y "%REQ%" "%REQ_DONE%" >nul
) else (
  echo       Already installed.
)
"%VPY%" -c "import fastapi, uvicorn, multipart, sqlalchemy, cv2, numpy, skimage, scipy, PIL, reportlab" >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Some Python packages are missing or broken. Delete the .venv folder and run this script again.
  goto :fail
)

rem ------------------------------------------------------------
rem  Step 5 - frontend dependencies
rem ------------------------------------------------------------
echo [5/7] Checking frontend dependencies...
set "PKG=%ROOT%frontend\package.json"
set "PKG_DONE=%ROOT%frontend\node_modules\.package.installed.json"
set "NEED_NPM=1"
if exist "%ROOT%frontend\node_modules\vite" if exist "%PKG_DONE%" (
  fc /b "%PKG%" "%PKG_DONE%" >nul 2>&1
  if not errorlevel 1 set "NEED_NPM=0"
)
if "!NEED_NPM!"=="1" (
  echo       Running npm install. The first run can take a few minutes.
  pushd "%ROOT%frontend"
  call npm install --no-audit --no-fund
  set "NPM_RC=!errorlevel!"
  popd
  if not "!NPM_RC!"=="0" (
    echo.
    echo [ERROR] npm install failed. Read the npm message above.
    echo         Common causes: no internet connection, a proxy or firewall, or an old Node.js version.
    echo         Fix the problem and run START_PROJECT.bat again - it will resume.
    goto :fail
  )
  copy /y "%PKG%" "%PKG_DONE%" >nul
) else (
  echo       Already installed.
)

rem ------------------------------------------------------------
rem  Step 6 - database and ports
rem ------------------------------------------------------------
echo [6/7] Initialising the SQLite database...
pushd "%ROOT%backend"
"%VPY%" -c "from app.database import init_db; init_db(); print('      Database and storage folders are ready.')"
set "DB_RC=!errorlevel!"
popd
if not "!DB_RC!"=="0" (
  echo [ERROR] The database could not be initialised. Read the message above.
  goto :fail
)
powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }"
if errorlevel 1 (
  echo [ERROR] Port 8000 is already in use. Run STOP_PROJECT.bat, or close the program using it, then try again.
  goto :fail
)
powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }"
if errorlevel 1 (
  echo [ERROR] Port 5173 is already in use. Run STOP_PROJECT.bat, or close the program using it, then try again.
  goto :fail
)

rem ------------------------------------------------------------
rem  Step 7 - start everything
rem ------------------------------------------------------------
echo [7/7] Starting the backend and the frontend...
start "IMAGEGUARD AI - Backend" /D "%ROOT%scripts" cmd /k run_backend.bat
echo       Waiting for the backend...
powershell -NoProfile -Command "for ($i=0; $i -lt 90; $i++) { try { $r = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } } catch { } Start-Sleep -Seconds 1 }; exit 1"
if errorlevel 1 (
  echo [ERROR] The backend did not start within 90 seconds. Look at the "IMAGEGUARD AI - Backend" window for the error.
  goto :fail
)
echo       Backend is online.
start "IMAGEGUARD AI - Frontend" /D "%ROOT%scripts" cmd /k run_frontend.bat
echo       Waiting for the frontend...
powershell -NoProfile -Command "for ($i=0; $i -lt 90; $i++) { try { $r = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:5173/' -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } } catch { } Start-Sleep -Seconds 1 }; exit 1"
if errorlevel 1 (
  echo [ERROR] The frontend did not start within 90 seconds. Look at the "IMAGEGUARD AI - Frontend" window for the error.
  goto :fail
)
echo       Frontend is online.
echo.
echo ============================================================
echo   IMAGEGUARD AI is running:  http://localhost:5173
echo   Run STOP_PROJECT.bat when you are finished.
echo ============================================================
start "" "http://localhost:5173"
timeout /t 4 >nul
exit /b 0

:fail
echo.
echo Setup stopped. Fix the problem described above, then run START_PROJECT.bat again.
pause
exit /b 1
