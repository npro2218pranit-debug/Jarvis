#!/usr/bin/env bash
# One-time setup for macOS / Linux: creates the venv, installs everything,
# and puts a `jarvis` command on your PATH.
set -e
cd "$(dirname "$0")"
PROJ="$(pwd)"

echo "=== Jarvis setup ==="
if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 not found. Install Python 3.10+ first."
  exit 1
fi

if [ ! -d .venv ]; then
  echo "Creating virtual environment..."
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate

echo "Installing dependencies..."
python -m pip install -q --upgrade pip
python -m pip install -q -r requirements.txt
python -m pip install -q -e . --no-deps

if [ ! -f .env ]; then
  cp .env.example .env
  echo
  echo "Created .env - open it and paste your key, then run: jarvis"
  echo
fi

BINDIR="$HOME/.local/bin"
mkdir -p "$BINDIR"
cat > "$BINDIR/jarvis" <<EOF
#!/usr/bin/env bash
exec "$PROJ/.venv/bin/python" -m jarvis.launcher "\$@"
EOF
chmod +x "$BINDIR/jarvis"

echo "=== Registered $BINDIR/jarvis ==="
case ":$PATH:" in
  *":$BINDIR:"*) echo "$BINDIR is on your PATH." ;;
  *)
    echo "$BINDIR is not on your PATH yet. Add this line to ~/.bashrc or ~/.zshrc:"
    echo "  export PATH=\"\$HOME/.local/bin:\$PATH\""
    ;;
esac

echo
echo "Open a new terminal and type:  jarvis"
echo "  jarvis            web UI"
echo "  jarvis cli        terminal chat"
echo "  jarvis demo       no key needed"
