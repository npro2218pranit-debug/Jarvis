@echo off
REM Builds a single Jarvis.exe that runs without Python installed.
REM Run this once on Windows. The result is  dist\Jarvis.exe
setlocal
cd /d "%~dp0"

python --version >nul 2>&1
if errorlevel 1 goto :nopython

if not exist ".venv\Scripts\python.exe" (
  echo Creating environment...
  python -m venv .venv || goto :failed
)
call ".venv\Scripts\activate.bat"

echo Installing dependencies + PyInstaller...
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt || goto :failed
python -m pip install --quiet pyinstaller || goto :failed

echo Building Jarvis.exe - this takes a few minutes...
python -m PyInstaller --noconfirm --onefile --name Jarvis ^
  --add-data "jarvis\web;jarvis\web" ^
  --collect-submodules uvicorn ^
  --collect-submodules anyio ^
  --hidden-import multipart ^
  jarvis_main.py || goto :failed

if not exist ".env" copy /y ".env.example" ".env" >nul

echo.
echo ============================================================
echo  Done.  dist\Jarvis.exe
echo.
echo  Copy Jarvis.exe and your .env file into one folder, e.g. C:\JarvisApp
echo  and double-click Jarvis.exe. No Python needed on that machine.
echo ============================================================
pause
exit /b 0

:nopython
echo Python is needed to BUILD the exe (not to run it).
echo Install it from python.org, tick "Add python.exe to PATH", then run this again.
pause
exit /b 1

:failed
echo.
echo Build failed - read the error above.
pause
exit /b 1
