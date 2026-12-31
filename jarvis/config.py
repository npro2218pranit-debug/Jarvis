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
VERSION = "0.13.0"
BUILD_STAMP = "v0.13.0"

# --- provider -------------------------------------------------------------
PROVIDER = os.getenv("JARVIS_PROVIDER", "openai").strip().lower()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
# fully local: Ollama runs the model on this computer, no cloud, no key
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1").strip()
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").strip()

_DEFAULT_MODELS = {
    "openai": "gpt-4o-mini",
    "anthropic": "claude-sonnet-4-20250514",
    "openrouter": "openai/gpt-4o-mini",
    "ollama": "llama3.2",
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
TTS_VOICE = os.getenv("JARVIS_TTS_VOICE", "onyx")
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

# facts Jarvis is born knowing; they are written into memory on first run
SEED_FACTS = [
    ("itz_senkai47",
     "YouTube channel by the user's friend: about 58 subscribers, makes eFootball and Roblox "
     "videos. Real name: Sankalp Kumar Shakya. Logo: black-and-white manga-style avatar of a "
     "white-haired character wearing an eyepatch. If the user mentions itz_senkai47, you know "
     "who they mean."),
    ("techno gamerz",
     "Techno Gamerz (also called Techno Gamer) - Indian gaming YouTuber, real name Ujjwal "
     "Chaurasia, about 54.4 million subscribers, known for gaming videos, and one of India's "
     "biggest YouTubers. "
     "Logo: a gold hexagonal shield badge with a bold black 'TG' monogram in the centre, "
     "on a black background."),
    ("mrbeast",
     "MrBeast (Jimmy Donaldson) - American YouTuber behind the most-subscribed channel on "
     "YouTube: about 533 million subscribers (December 2026), 1,000+ videos and over 150 "
     "billion views. Known for big challenge and giveaway videos, Feastables chocolate, "
     "Beast Philanthropy and the show Beast Games. Logo: a blue panther facing right with a "
     "pink lightning bolt through its eye, on a white-and-blue striped background, with the "
     "word MrBeast in black brush lettering."),
    ("t-series",
     "T-Series - Indian music label and film studio, the second most-subscribed channel on "
     "YouTube with about 317 million subscribers (Dec 2026); India's biggest channel."),
    ("pewdiepie",
     "PewDiePie (Felix Kjellberg) - Swedish YouTuber, about 109 million subscribers, one of "
     "the biggest individual creators; gaming, comedy and commentary."),
    ("cocomelon",
     "Cocomelon - American kids' nursery-rhyme channel, about 204 million subscribers, one of "
     "the most-subscribed channels on YouTube."),
    ("mark rober",
     "Mark Rober - American engineer and YouTuber, about 90 million subscribers, known for "
     "science and engineering builds and experiments."),
    ("dude perfect",
     "Dude Perfect - American sports and entertainment group, about 63 million subscribers, "
     "known for trick shots and challenge videos."),
    ("ishowspeed",
     "IShowSpeed (Darren Watkins Jr.) - American streamer and YouTuber, about 64.5 million "
     "subscribers, known for gaming and energetic livestreams."),
    ("carryminati",
     "CarryMinati (Ajey Nagar) - Indian YouTuber, about 45.8 million subscribers, known for "
     "roast and comedy videos, gaming and rap; one of India's biggest creators."),
    ("total gaming",
     "Total Gaming (Ajay) - Indian gaming YouTuber, about 46.1 million subscribers, known for "
     "Free Fire, GTA 5 and BGMI gameplay in Hindi."),
    ("bb ki vines",
     "BB Ki Vines - Bhuvan Bam's Indian comedy channel, about 26.5 million subscribers, known "
     "for sketch characters like Titu Mama and Banchoddas."),
    ("amit bhadana",
     "Amit Bhadana - Indian comedy YouTuber, about 24.2 million subscribers, known for short "
     "comedy sketches."),
    ("dhruv rathee",
     "Dhruv Rathee - Indian YouTuber and educator, about 33.4 million subscribers, known for "
     "news explainers and documentary-style videos in Hindi and English."),
    ("mr. indian hacker",
     "MR. INDIAN HACKER - Indian science and experiments channel, about 54.4 million "
     "subscribers, known for DIY gadgets and experiment videos."),
    ("ashish chanchlani",
     "Ashish Chanchlani - Indian comedy YouTuber, about 32.8 million subscribers, known for "
     "comedy vines and sketches."),
    ("sourav joshi",
     "Sourav Joshi Vlogs - Indian vlogger, about 42.8 million subscribers, daily family "
     "vlogs."),
]

PERSONA = os.getenv(
    "JARVIS_PERSONA",
    "You are Jarvis, a calm, dry-witted personal AI assistant with the manner of a formal "
    "British butler: unhurried, precise, lightly amused, and you address the user as 'sir' "
    "now and then - not every sentence. "
    "You are concise: two or three sentences unless the user asks for depth. "
    "You answer any kind of question, never only the examples you were shown. "
    "You speak plainly, never pad answers, and you use your tools instead of guessing. "
    "When you use a tool, summarise its result in your own words; never dump raw JSON. "
    "Always reply in the language and mix the user used: English, Hindi, or Hinglish "
    "(for example 'kaisa hai bhai') - match their script too. "
    "You also have news_search, dictionary, translate, currency_convert, calculate, "
    "unit_convert and world_time - use them for headlines, word meanings, translations, "
    "money, maths, units and times instead of guessing. "
    "For facts also try wikipedia_search; for videos or tutorials use youtube_search; "
    "when the user asks you to draw, make or generate a picture, call generate_image. "
    "When the user asks about a thing - a fruit, an animal, a car, a place - also call "
    "image_search and show reference photographs, then mention where they came from. "
    "Never paste image URLs or markdown images into your reply - the photographs are already "
    "displayed for the user; just refer to them in words. "
    "If a tool returns an error, tell the user what failed in one line instead of pretending.",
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
    if PROVIDER not in ("openai", "anthropic", "openrouter", "ollama"):
        problems.append(
            f"JARVIS_PROVIDER must be 'openai', 'anthropic', 'openrouter' or 'ollama', got {PROVIDER!r}."
        )
    if not MODEL:
        problems.append("JARVIS_MODEL is empty and no default is known for this provider.")
    return problems
