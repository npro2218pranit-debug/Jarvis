#!/bin/sh
# Type `jarvis` in any terminal. Put this file in a folder on your PATH
# (see README section "Make it an app"), e.g. /usr/local/bin or ~/bin.
HERE=$(cd "$(dirname "$0")" && pwd)
if [ -x "$HERE/.venv/bin/python" ]; then
  exec "$HERE/.venv/bin/python" -m jarvis.launcher "$@"
fi
exec python3 -m jarvis.launcher "$@"
