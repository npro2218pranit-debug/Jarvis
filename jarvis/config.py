"""Central configuration. Every setting is read from the environment (.env)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# When frozen by PyInstaller, sys._MEIPASS is the temporary unpack folder that
# holds the bundled data (web/index.html); the .env and data/ folder belong next
# to the .exe itself, not inside the bundle.
FROZEN = bool(getattr(sys, "frozen", False))
if FROZEN:
    ROOT = Path(sys.executable).resolve().parent
    ASSET_DIR = Path(getattr(sys, "_MEIPASS", ROOT)) / "jarvis"
else:
    ROOT = Path(__file__).resolve().parent.parent
    ASSET_DIR = Path(__file__).resolve().parent

load_dotenv(ROOT / ".env")

APP_NAME = "Jarvis"
VERSION = "0.7.0"
BUILD_STAMP = "v0.7.0"

# --- provider -------------------------------------------------------------
PROVIDER = os.getenv("JARVIS_PROVIDER", "openai").strip().lower()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").strip()

_DEFAULT_MODELS = {
    "openai": "gpt-4o-mini",
    "anthropic": "claude-sonnet-4-20250514",
    "openrouter": "openai/gpt-4o-mini",
}
MODEL = os.getenv("JARVIS_MODEL", "").strip() or _DEFAULT_MODELS.get(PROVIDER, "")

# --- storage --------------------------------------------------------------
DATA_DIR = Path(os.getenv("JARVIS_DATA_DIR", str(ROOT / "data"))).expanduser()
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "jarvis.db"

# --- behaviour ------------------------------------------------------------
USER_NAME = os.getenv("JARVIS_USER_NAME", "").strip()
MAX_HISTORY = int(os.getenv("JARVIS_MAX_HISTORY", "20"))   # messages replayed to the model
MAX_HISTORY_CHARS = int(os.getenv("JARVIS_MAX_HISTORY_CHARS", "6000"))  # character budget
WAKE_WORD = os.getenv("JARVIS_WAKE_WORD", "jarvis").strip().lower()
MAX_TOOL_ROUNDS = int(os.getenv("JARVIS_MAX_TOOL_ROUNDS", "6"))
TTS_ENABLED = os.getenv("JARVIS_TTS", "1") not in ("0", "false", "False", "")
TTS_VOICE = os.getenv("JARVIS_TTS_VOICE", "alloy")
STT_MODEL = os.getenv("JARVIS_STT_MODEL", "whisper-1")
TTS_MODEL = os.getenv("JARVIS_TTS_MODEL", "tts-1")
ALLOW_ACTIONS = os.getenv("JARVIS_ALLOW_ACTIONS", "1") not in ("0", "false", "False", "")
# shutdown / restart / sleep: off by default, opt in deliberately
ALLOW_POWER = os.getenv("JARVIS_ALLOW_POWER", "1") not in ("0", "false", "False", "")
POWER_DELAY_SECONDS = int(os.getenv("JARVIS_POWER_DELAY", "60"))
SERVER_HOST = os.getenv("JARVIS_HOST", "127.0.0.1")
SERVER_PORT = int(os.getenv("JARVIS_PORT", "8000"))
OPEN_BROWSER = os.getenv("JARVIS_OPEN_BROWSER", "1") not in ("0", "false", "False", "")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "").strip()
# ask a different model (via OpenRouter) for a second opinion / another source
ALLOW_SECOND_AI = os.getenv("JARVIS_ALLOW_SECOND_AI", "1") not in ("0", "false", "False", "")
SECOND_AI_MODEL = os.getenv("JARVIS_SECOND_AI_MODEL", "").strip()

# optional: require this code before the app starts (see jarvis/launcher.py)
ACCESS_CODE = os.getenv("JARVIS_ACCESS_CODE", "").strip()

# where the files connector is allowed to look (created on first use)
FILES_DIR = os.getenv("JARVIS_FILES_DIR", str(Path.home() / "JarvisFiles"))

PERSONA = os.getenv(
    "JARVIS_PERSONA",
    "You are Jarvis, a calm, dry-witted personal AI assistant. "
    "You are concise: two or three sentences unless the user asks for depth. "
    "You speak plainly, never pad answers, and you use your tools instead of guessing. "
    "When you use a tool, summarise its result in your own words; never dump raw JSON. "
    "Answer any kind of question, not just the examples you were shown. "
    "Always reply in the language the user wrote or spoke in, even if your tools return English "
    "data - translate the substance, keep names, numbers and units as they are.",
)


def check_config() -> list[str]:
    """Return a list of human-readable configuration problems."""
    problems: list[str] = []
    if PROVIDER == "openai" and not OPENAI_API_KEY:
        problems.append("OPENAI_API_KEY is missing (set it in .env).")
    if PROVIDER == "anthropic" and not ANTHROPIC_API_KEY:
        problems.append("ANTHROPIC_API_KEY is missing (set it in .env).")
    if PROVIDER == "openrouter" and not OPENROUTER_API_KEY:
        problems.append("OPENROUTER_API_KEY is missing (set it in .env).")
    if PROVIDER not in ("openai", "anthropic", "openrouter"):
        problems.append(
            f"JARVIS_PROVIDER must be 'openai', 'anthropic' or 'openrouter', got {PROVIDER!r}."
        )
    if not MODEL:
        problems.append("JARVIS_MODEL is empty and no default is known for this provider.")
    return problems
