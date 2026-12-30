@echo off
REM ============================================================
REM  JARVIS - one click. Sets itself up the first time, then
REM  starts the app. Keep this window open while you use it.
REM ============================================================
setlocal
cd /d "%~dp0"
title Jarvis
echo ============================================================
echo   J A R V I S
echo ============================================================
echo   Folder: %CD%
echo.

python --version >nul 2>&1
if errorlevel 1 goto :nopython

if exist ".venv\Scripts\python.exe" if exist ".setup-done" goto :ready

if exist ".venv\Scripts\python.exe" goto :installdeps
echo [1/4] Creating the Python environment - one time, about 30 seconds...
python -m venv .venv
if errorlevel 1 goto :envfail
echo       done.

:installdeps
echo [2/4] Installing dependencies - first run only, 1 to 5 minutes...
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip >nul 2>&1
".venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt
if errorlevel 1 goto :pipfail
".venv\Scripts\python.exe" -m pip install --quiet -e . --no-deps
if errorlevel 1 goto :pipfail
echo       core packages ready.
echo       Installing optional voice packages - a failure here is fine...
".venv\Scripts\python.exe" -m pip install --quiet -r requirements-voice.txt
if errorlevel 1 echo       (voice packages skipped - text chat still works)
echo done> ".setup-done"
echo       done.

:ready
echo [3/4] Checking your settings...
if not exist ".env" copy /y ".env.example" ".env" >nul
".venv\Scripts\python.exe" -m jarvis.launcher doctor
if errorlevel 1 goto :needkey
echo       settings look good.

echo.
echo [4/4] Starting Jarvis. Leave this window open. Ctrl+C stops it.
echo.
".venv\Scripts\python.exe" -m jarvis.launcher
goto :done

:needkey
echo.
echo ------------------------------------------------------------
echo  One thing is missing: your API key.
echo.
echo  Notepad is opening the file  .env  for you now.
echo  Put your key on the OPENROUTER_API_KEY= line, like this:
echo.
echo      JARVIS_PROVIDER=openrouter
echo      OPENROUTER_API_KEY=sk-or-v1-xxxxxxxxxxxxxxxx
echo.
echo  Save the file, close Notepad, then press any key here.
echo ------------------------------------------------------------
echo.
start notepad ".env"
pause >nul
echo.
echo Re-checking...
".venv\Scripts\python.exe" -m jarvis.launcher doctor
if errorlevel 1 goto :stillbad
echo       settings look good.
echo.
echo Starting Jarvis. Leave this window open. Ctrl+C stops it.
echo.
".venv\Scripts\python.exe" -m jarvis.launcher
goto :done

:stillbad
echo.
echo Still not ready. Read the FAIL lines above - they name the problem.
echo Most likely the key line is empty, or it has quotes or spaces in it.
echo.
pause
exit /b 1

:nopython
echo.
echo ------------------------------------------------------------
echo  Python is not installed, so Jarvis cannot run yet.
echo.
echo  1. Go to  https://python.org/downloads
echo  2. Download Python for Windows and run the installer
echo  3. IMPORTANT: tick "Add python.exe to PATH" on the first screen
echo  4. Finish the install, then double-click START.bat again
echo ------------------------------------------------------------
echo.
pause
exit /b 1

:envfail
echo.
echo Could not create the Python environment (.venv).
echo Try running this file as administrator, or install Python again.
echo.
pause
exit /b 1

:pipfail
echo.
echo ------------------------------------------------------------
echo  Downloading the packages failed.
echo.
echo  Usually one of these:
echo    - no internet connection
echo    - a firewall or antivirus blocking pip
echo    - a work/school network with a proxy
echo.
echo  The red error above names the package that failed.
echo  Fix the connection, then double-click START.bat again.
echo ------------------------------------------------------------
echo.
pause
exit /b 1

:done
echo.
echo Jarvis stopped.
pause
exit /b 0
