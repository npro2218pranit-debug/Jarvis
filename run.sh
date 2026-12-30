#!/usr/bin/env bash
# Jarvis launcher for macOS / Linux laptops.  Run:  ./run.sh
set -e
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  echo "Creating virtual environment..."
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate

echo "Installing / checking dependencies..."
python -m pip install -q --upgrade pip
python -m pip install -q -r requirements.txt

if [ ! -f .env ]; then
  cp .env.example .env
  echo
  echo "No .env found - created one from .env.example."
  echo "Open .env and paste your OPENAI_API_KEY, then run this again."
  echo "The demo works without a key though."
  echo
fi

cat <<'MENU'

  1  Demo        - try it now, no API key needed
  2  Web UI      - type or talk in the browser (http://127.0.0.1:8000)
  3  Terminal    - type in this window
  4  Voice       - talk out loud (needs a mic)
  5  Telegram    - bot on your phone (needs TELEGRAM_BOT_TOKEN)
  6  Checks      - run the offline self-test

MENU
read -r -p "Choose 1-6 [2]: " pick
pick="${pick:-2}"

case "$pick" in
  1) exec python -m jarvis.demo ;;
  2) exec python -m jarvis.server ;;
  3) exec python -m jarvis.cli ;;
  4) exec python -m jarvis.voice_loop ;;
  5) exec python -m jarvis.telegram_bot ;;
  6) exec python tests/smoke.py ;;
  *) echo "Unknown choice: $pick"; exit 1 ;;
esac
