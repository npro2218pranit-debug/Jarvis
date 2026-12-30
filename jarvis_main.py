"""Entry point for the packaged app (PyInstaller).

Kept tiny on purpose: PyInstaller needs a plain script, and the package's own
modules use relative imports.
"""
from __future__ import annotations

import sys

from jarvis.launcher import main

if __name__ == "__main__":
    sys.exit(main())
