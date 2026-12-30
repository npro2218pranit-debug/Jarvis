@echo off
REM Jarvis launcher for Windows laptops. Double-click this file.
setlocal
cd /d "%~dp0"

if not exist ".venv" (
  echo Creating virtual environment...
  python -m venv .venv || goto :nopython
)
call ".venv\Scripts\activate.bat"

echo Installing / checking dependencies...
python -m pip install -q --upgrade pip
python -m pip install -q -r requirements.txt

if not exist ".env" (
  echo.
  echo No .env found - copying .env.example
  copy /y ".env.example" ".env" >nul
  echo Open .env and paste your OPENAI_API_KEY, then run this again.
  echo The demo works without a key though.
  echo.
)

echo.
echo  1  Demo        - try it now, no API key needed
echo  2  Web UI      - type or talk in the browser (http://127.0.0.1:8000)
echo  3  Terminal    - type in this window
echo  4  Voice       - talk out loud (needs a mic)
echo  5  Telegram    - bot on your phone (needs TELEGRAM_BOT_TOKEN)
echo  6  Checks      - run the offline self-test
echo.
set /p pick="Choose 1-6 [2]: "
if "%pick%"=="" set pick=2

if "%pick%"=="1" python -m jarvis.demo
if "%pick%"=="2" python -m jarvis.server
if "%pick%"=="3" python -m jarvis.cli
if "%pick%"=="4" python -m jarvis.voice_loop
if "%pick%"=="5" python -m jarvis.telegram_bot
if "%pick%"=="6" python tests\smoke.py
goto :end

:nopython
echo Python was not found. Install it from https://python.org (tick "Add to PATH"), then run this again.

:end
echo.
pause
