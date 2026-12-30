@echo off
REM Starts Jarvis. Double-click this file, or type `jarvis` if it is on PATH.
setlocal
set "HERE=%~dp0"

if not exist "%HERE%.venv\Scripts\python.exe" goto :novenv

"%HERE%.venv\Scripts\python.exe" -m jarvis.launcher %*
if errorlevel 1 goto :failed
exit /b 0

:novenv
echo.
echo ============================================================
echo  Jarvis is not set up yet.
echo.
echo  The .venv folder is missing, so there is no Python to run it.
echo.
echo  Fix: double-click install.bat in this same folder, wait for
echo  "Setup finished", then run this file again.
echo.
echo  Folder: %HERE%
echo ============================================================
echo.
pause
exit /b 1

:failed
echo.
echo ============================================================
echo  Jarvis stopped with an error.
echo.
echo  Read the message above this line - that is the real cause.
echo.
echo  Most common ones:
echo    "No module named jarvis"      -^> run install.bat
echo    "OPENROUTER_API_KEY is ..."   -^> open .env and add your key
echo    "Port 8000 is already in use" -^> Jarvis is already running
echo.
echo  For a full report, type this in a cmd window opened in this folder:
echo      .venv\Scripts\python.exe -m jarvis.launcher doctor
echo ============================================================
echo.
pause
exit /b 1
