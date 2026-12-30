#!/usr/bin/env bash
# JARVIS - one file. Sets itself up the first time, then starts the app.
# macOS / Linux:   bash START.sh      (or ./START.sh after chmod +x)
set -u
cd "$(dirname "$0")"
echo "============================================================"
echo "  J A R V I S"
echo "============================================================"
echo "  Folder: $(pwd)"
echo

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is not installed. Install it first:"
  echo "  macOS:  brew install python   (or python.org)"
  echo "  Linux:  sudo apt install python3 python3-venv"
  exit 1
fi

if [ -x .venv/bin/python ] && [ -f .setup-done ]; then
  echo "[1/4] environment ready"
  echo "[2/4] dependencies ready"
else
  if [ ! -x .venv/bin/python ]; then
    echo "[1/4] Creating the Python environment - one time..."
    python3 -m venv .venv || {
      echo "Could not create .venv. On Debian/Ubuntu: sudo apt install python3-venv"
      exit 1
    }
    echo "      done."
  else
    echo "[1/4] environment ready"
  fi

  echo "[2/4] Installing dependencies - first run only, 1 to 5 minutes..."
  .venv/bin/python -m pip install --quiet --upgrade pip >/dev/null 2>&1
  if ! .venv/bin/python -m pip install --quiet -r requirements.txt; then
    echo
    echo "Downloading the packages failed. Check your internet connection,"
    echo "then run START.sh again. The error above names the package."
    exit 1
  fi
  .venv/bin/python -m pip install --quiet -e . --no-deps || exit 1
  echo "      core packages ready."
  echo "      Installing optional voice packages - a failure here is fine..."
  .venv/bin/python -m pip install --quiet -r requirements-voice.txt \
    || echo "      (voice packages skipped - text chat still works)"
  touch .setup-done
  echo "      done."
fi

echo "[3/4] Checking your settings..."
[ -f .env ] || cp .env.example .env
if ! .venv/bin/python -m jarvis.launcher doctor; then
  echo
  echo "------------------------------------------------------------"
  echo " Your API key is missing. Open .env in a text editor and set:"
  echo "     JARVIS_PROVIDER=openrouter"
  echo "     OPENROUTER_API_KEY=sk-or-v1-xxxxxxxxxxxx"
  echo " Save the file, then run START.sh again."
  echo "------------------------------------------------------------"
  exit 1
fi

echo
echo "[4/4] Starting Jarvis. Leave this window open. Ctrl+C stops it."
echo
exec .venv/bin/python -m jarvis.launcher
