@echo off
setlocal EnableExtensions
title IMAGEGUARD AI - Automated tests
cd /d "%~dp0backend"
if not exist "%~dp0.venv\Scripts\python.exe" (
  echo The virtual environment does not exist yet. Run START_PROJECT.bat once first.
  pause
  exit /b 1
)
echo Running the IMAGEGUARD AI test suite - this takes about a minute...
echo.
"%~dp0.venv\Scripts\python.exe" -m pytest -q -p no:cacheprovider
set "RC=%errorlevel%"
echo.
if "%RC%"=="0" (echo ALL TESTS PASSED.) else (echo Some tests failed - see the report above.)
pause
exit /b %RC%
