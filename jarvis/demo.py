"""Sample / demo mode — no API key needed.

    python -m jarvis.demo

Replies are scripted instead of coming from a model, but every tool is the real
one, so you can see the tool layer, the notes store and the memory working
before you spend anything on an API key.
"""
from __future__ import annotations

import json
import re
import sys

from . import config
from .memory import Memory
from .tools import ToolBox

BANNER = f"""{config.APP_NAME} {config.VERSION} — DEMO MODE (sample)
No API key, no model: replies are scripted, tools are real.
Type /help for what the demo understands, /quit to exit.
"""

HELP = """Demo understands, roughly:
  weather in <city>              -> live Open-Meteo data
  save a note: <text>            -> writes to data/jarvis.db
  show my notes                  -> lists them
  remember <something>           -> stores a durable fact
  what do you remember           -> reads facts back
  what time is it                -> your clock
  search <query>                 -> live web results (needs TAVILY_API_KEY or open internet)
Anything else gets an honest "the demo can't do that" answer.
"""


def _pretty(payload: dict) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False)


def answer(box: ToolBox, text: str) -> str:
    """Scripted intent routing — deliberately dumb, so the demo stays offline."""
    low = text.lower().strip()

    if low in ("/help", "help"):
        return HELP.strip()

    m = re.search(r"weather (?:in|at|for)\s+([a-z ,.'-]+)", low)
    if m:
        city = m.group(1).strip().rstrip("?.")
        data = json.loads(box.run("get_weather", {"city": city}))
        if "error" in data:
            return f"I could not get the weather: {data['error']}"
        now = data["now"]
        today = data["daily"][0] if data.get("daily") else {}
        return (
            f"{data['place']}: {now['temperature_c']}°C, {now['conditions']} "
            f"(feels like {now['feels_like_c']}°C), "
            f"humidity {now['humidity_pct']}%, wind {now['wind_kmh']} km/h. "
            f"Today {today.get('min_c')}–{today.get('max_c')}°C, "
            f"{today.get('rain_chance_pct')}% chance of rain."
        )

    if low.startswith("save a note") or low.startswith("note:") or low.startswith("save note"):
        body = re.sub(r"^(save a note|save note|note)\s*:?\s*", "", text, flags=re.I).strip()
        if not body:
            return "Give me something to write down, e.g. 'save a note: call the plumber'."
        title = body[:60]
        out = json.loads(box.run("save_note", {"title": title, "body": body}))
        return f"Saved as note #{out['id']}: {title}"

    if low in ("show my notes", "my notes", "list notes", "notes"):
        notes = json.loads(box.run("list_notes", {"limit": 10}))["notes"]
        if not notes:
            return "No notes yet. Try 'save a note: buy milk'."
        return "\n".join(f"#{n['id']}  {n['title']}" for n in notes)

    m = re.match(r"remember (?:that )?(.+)", text, flags=re.I)
    if m:
        detail = m.group(1).strip()
        topic = " ".join(detail.split()[:3]).lower()
        box.run("remember_fact", {"topic": topic, "detail": detail})
        return f"Stored. I'll recall it as “{topic}”: {detail}"

    if "what do you remember" in low or "what do you know about me" in low:
        facts = json.loads(box.run("recall_facts", {}))["facts"]
        if not facts:
            return "Nothing stored yet. Try 'remember I like masala chai'."
        return "\n".join(f"- {f['topic']}: {f['detail']}" for f in facts)

    if "time" in low or "date" in low:
        now = json.loads(box.run("get_current_time", {}))
        return f"It is {now['local_time']} ({now['weekday']})."

    if low.startswith("search "):
        data = json.loads(box.run("web_search", {"query": text[7:].strip(), "max_results": 3}))
        if data.get("error"):
            return f"Search failed: {data['error']}"
        if not data.get("results"):
            return "No results came back."
        return "\n".join(
            f"{i}. {r['title']}\n   {r['url']}\n   {r['snippet'][:160]}"
            for i, r in enumerate(data["results"], 1)
        )

    return (
        "The demo only understands the handful of commands in /help. "
        "For real conversation, add an API key to .env and run: python -m jarvis.cli"
    )


def main() -> int:
    print(BANNER)
    box = ToolBox(Memory())
    while True:
        try:
            text = input("you  > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not text:
            continue
        if text in ("/quit", "/exit"):
            return 0
        try:
            print(f"jarvis> {answer(box, text)}\n")
        except Exception as exc:  # keep the demo alive, but never hide the cause
            print(f"error: {type(exc).__name__}: {exc}\n", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
