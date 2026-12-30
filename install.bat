@echo off
REM One-time setup for Windows: creates the venv, installs everything,
REM and registers the `jarvis` command for this user.
setlocal
cd /d "%~dp0"
set "PROJ=%CD%"

echo === Jarvis setup ===
echo Project folder: %PROJ%
echo.
python --version >nul 2>&1
if errorlevel 1 goto :nopython

if not exist ".venv" (
  echo Creating virtual environment...
  python -m venv .venv
  if errorlevel 1 goto :failed
)
call ".venv\Scripts\activate.bat"

echo Installing dependencies...
python -m pip install -q --upgrade pip
python -m pip install -q -r requirements.txt
if errorlevel 1 goto :failed
python -m pip install -q -e . --no-deps
if errorlevel 1 goto :failed

if not exist ".env" (
  copy /y ".env.example" ".env" >nul
  echo.
  echo Created .env - open it and paste your key.
  echo.
)

echo === Registering the `jarvis` command ===
set "BINDIR=%LOCALAPPDATA%\Jarvis"
if not exist "%BINDIR%" mkdir "%BINDIR%"
> "%BINDIR%\jarvis.bat" echo @echo off
>> "%BINDIR%\jarvis.bat" echo "%PROJ%\.venv\Scripts\python.exe" -m jarvis.launcher %%*
>> "%BINDIR%\jarvis.bat" echo if errorlevel 1 pause

powershell -NoProfile -Command "$d='%BINDIR%'; $p=[Environment]::GetEnvironmentVariable('Path','User'); if ($p -notlike ('*'+$d+'*')) { [Environment]::SetEnvironmentVariable('Path', ($p.TrimEnd(';')+';'+$d), 'User'); Write-Host ('PATH: added '+$d) } else { Write-Host ('PATH: '+$d+' is already there') }"

echo.
echo === Self-check: does the command file run? ===
call "%BINDIR%\jarvis.bat" --version
if errorlevel 1 goto :shimfailed

echo.
echo ============================================================
echo  Setup finished.
echo.
echo  1. Close this window. Open a NEW cmd window.
echo  2. Type:   jarvis
echo.
echo  If the new window still says 'jarvis' is not recognized,
echo  add this folder to PATH by hand:
echo.
echo      %BINDIR%
echo.
echo  Start menu ^> "Edit the system environment variables"
echo    ^> Environment Variables ^> User variables ^> Path
echo    ^> New ^> paste the folder above ^> OK ^> OK
echo  Then open another NEW cmd window and type: jarvis
echo.
echo  Until then, this always works:
echo      "%BINDIR%\jarvis.bat"
echo ============================================================
echo.
pause
exit /b 0

:nopython
echo.
echo Python was not found on PATH.
echo Install it from https://python.org and TICK "Add python.exe to PATH"
echo during setup, then run install.bat again.
echo.
pause
exit /b 1

:failed
echo.
echo Setup failed - read the error above this line.
echo.
pause
exit /b 1

:shimfailed
echo.
echo The command file was created but it did not run.
echo Open a cmd in this folder and run:
echo     .venv\Scripts\python.exe -m jarvis.launcher --version
echo to see the real error.
echo.
pause
exit /b 1
