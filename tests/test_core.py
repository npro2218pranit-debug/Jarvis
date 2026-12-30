"""Unit checks for the new pieces: cache, history trimming, voice agent loop.

    python tests/test_core.py
"""
from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jarvis import cache, feelings, llm, parts  # noqa: E402
from jarvis.memory import Memory  # noqa: E402
from jarvis.tools import ToolBox  # noqa: E402
from jarvis.voice_agent import run, strip_wake_word  # noqa: E402

FAILS: list[str] = []


def check(label: str, cond: bool, detail: str = "") -> None:
    print(("ok   " if cond else "FAIL ") + label + (f"  [{detail}]" if detail and not cond else ""))
    if not cond:
        FAILS.append(label)


def test_cache() -> None:
    c = cache.TTLCache(ttl=0.15, maxsize=3)
    c.set("a", 1)
    check("cache returns a stored value", c.get("a") == 1)
    check("cache counts the hit", c.hits == 1)
    time.sleep(0.2)
    check("cache expires an old entry", c.get("a") is None)

    calls = {"n": 0}

    def factory() -> str:
        calls["n"] += 1
        return "value"

    c2 = cache.TTLCache(ttl=60)
    c2.get_or_set("k", factory)
    c2.get_or_set("k", factory)
    check("get_or_set computes once", calls["n"] == 1, f"called {calls['n']}x")

    c3 = cache.TTLCache(ttl=60, maxsize=2)
    for key in ("x", "y", "z"):
        c3.set(key, key)
    check("cache stays bounded", c3.stats()["size"] <= 2, str(c3.stats()))


def test_trim_history() -> None:
    history = [{"role": "user" if i % 2 == 0 else "assistant", "content": "x" * 100}
               for i in range(10)]
    kept = llm.trim_history(history, max_messages=4, max_chars=100000)
    check("trim respects the message count", len(kept) == 4)
    check("trim keeps the newest messages", kept[-1] is history[-1])

    kept = llm.trim_history(history, max_messages=10, max_chars=250)
    check("trim respects the character budget", len(kept) == 2, f"{len(kept)} kept")
    check("trim keeps the last message regardless", kept[-1] is history[-1])


def test_tool_schema_cache() -> None:
    first = llm.openai_tools()
    second = llm.openai_tools()
    check("tool schemas are built once", first is second)
    check("every tool has a function block", all("function" in t for t in first))
    anthropic = llm.anthropic_tools()
    check("anthropic tools use input_schema", all("input_schema" in t for t in anthropic))


def test_wake_word() -> None:
    check("wake word is stripped", strip_wake_word("Jarvis what's the time", "jarvis") == "what's the time")
    check("punctuation after the wake word is dropped",
          strip_wake_word("hey jarvis, open chrome", "jarvis") == "open chrome")
    check("missing wake word yields empty", strip_wake_word("open chrome", "jarvis") == "")


def test_voice_agent_loop() -> None:
    class FakeJarvis:
        def __init__(self) -> None:
            self.seen: list[str] = []

        def chat(self, text: str, session_id: str = "x") -> str:
            self.seen.append(text)
            return f"echo:{text}"

    fake = FakeJarvis()
    spoken: list[str] = []
    lines = ["hello there", "jarvis what is the weather", "", "jarvis remember my name"]
    said: list[str] = []

    def capture() -> str | None:
        return lines.pop(0) if lines else None

    stats = run(
        fake,  # type: ignore[arg-type]
        wake="jarvis",
        require_wake=True,
        turns=4,
        capture=capture,
        say=lambda text: said.append(text),
        log=lambda _msg: None,
    )
    check("agent ignored the line without the wake word", stats["ignored"] == 1, str(stats))
    check("agent answered the wake-word lines", stats["answered"] == 2, str(stats))
    check("agent passed the stripped text to the model",
          fake.seen == ["what is the weather", "remember my name"], str(fake.seen))
    check("agent spoke both replies", len(said) == 2)

    lines2 = ["anything at all"]
    stats2 = run(fake, require_wake=False, turns=1,
                 capture=lambda: lines2.pop(0) if lines2 else None,
                 say=lambda _t: None, log=lambda _m: None)
    check("--always answers without a wake word", stats2["answered"] == 1, str(stats2))

    check("silence is not counted as an answer",
          run(fake, turns=1, capture=lambda: None, say=lambda _t: None,
              log=lambda _m: None)["answered"] == 0)


def test_memory_stats() -> None:
    mem = Memory(str(Path(tempfile.mkdtemp()) / "stats.db"))
    mem.add_message("s", "user", "hi")
    mem.add_message("s", "assistant", "hello")
    mem.remember("tea", "masala")
    mem.add_note("milk", "buy milk")
    st = mem.stats()
    check("stats counts messages", st["counts"]["messages"] == 2, str(st["counts"]))
    check("stats counts facts and notes",
          st["counts"]["facts"] == 1 and st["counts"]["notes"] == 1, str(st["counts"]))
    check("stats has one activity day", len(st["activity"]) == 1, str(st["activity"]))
    check("stats reports db size", st["db_size_kb"] > 0)

    before = mem.revision
    mem.remember("tea", "green")
    check("revision bumps when a fact changes", mem.revision == before + 1)
    unchanged = mem.revision
    mem.add_message("s", "user", "again")
    check("revision ignores plain messages", mem.revision == unchanged)


def test_feelings() -> None:
    pain = feelings.detect("my leg is burning")
    check("pain is detected", pain.emotion == "pain", pain.emotion)
    check("pain gets care instructions", "doctor" in pain.guidance.lower())
    check("pain is not marked urgent", pain.urgent is False)

    fever = feelings.detect("i have a fever and a headache")
    check("illness is detected", fever.emotion == "unwell", fever.emotion)

    sad = feelings.detect("i feel so sad and lonely")
    check("sadness is detected", sad.emotion == "sad", sad.emotion)

    crisis = feelings.detect("i want to kill myself")
    check("self-harm language is flagged urgent", crisis.urgent is True)
    check("crisis guidance points to a helpline", "14416" in crisis.guidance)

    check("plain requests stay neutral", feelings.detect("open chrome").emotion == "neutral")
    check("mood serialises for the UI", set(feelings.detect("hi").as_dict()) ==
          {"emotion", "expression", "colour", "urgent"})


def test_fetch_guard() -> None:
    box = ToolBox(Memory(str(Path(tempfile.mkdtemp()) / "fetch.db")))
    for bad in ("http://localhost:8000/api/health", "http://127.0.0.1/", "http://192.168.1.1/",
                "http://169.254.169.254/latest/meta-data", "http://printer.local/"):
        out = box.run("fetch_url", {"url": bad})
        check(f"fetch refuses {bad}", "private" in out or "local" in out, out[:80])

    no_key = box.run("ask_other_ai", {"question": "hi"})
    check("second opinion needs an OpenRouter key", "OPENROUTER_API_KEY" in no_key, no_key[:80])


def test_connectors() -> None:
    import jarvis.config as cfg
    from jarvis import connectors

    root = Path(tempfile.mkdtemp()) / "JarvisFiles"
    old = cfg.FILES_DIR
    cfg.FILES_DIR = str(root)
    try:
        root.mkdir(parents=True, exist_ok=True)
        (root / "todo.md").write_text("buy milk\ncall the plumber\n", encoding="utf-8")
        (root / "sub").mkdir()
        (root / "sub" / "notes.txt").write_text("python tricks", encoding="utf-8")

        listed = connectors.list_connectors()["connectors"]
        check("connectors list has names", all("name" in c and "available" in c for c in listed))
        check("files connector is available", any(c["name"] == "files" and c["available"] for c in listed))

        found = connectors.files_search("plumber")
        check("files search finds content", found["count"] == 1 and found["hits"][0]["line"] == 2,
              str(found))
        found = connectors.files_search("notes")
        check("files search finds by file name", any("notes" in h["file"] for h in found["hits"]))

        read = connectors.files_read("todo.md")
        check("files read returns the text", "plumber" in read.get("text", ""), str(read)[:100])

        escape = connectors.files_read("../../etc/passwd")
        check("files read refuses to escape the folder", "error" in escape, str(escape)[:80])
        binary = connectors.files_read("missing.bin")
        check("files read refuses a missing file", "error" in binary)
    finally:
        cfg.FILES_DIR = old


def test_capabilities() -> None:
    box = ToolBox(Memory(str(Path(tempfile.mkdtemp()) / "cap.db")))
    cap = box.capabilities()
    check("capabilities groups tools", len(cap["groups"]) >= 4, str(list(cap["groups"])))
    check("capabilities lists the input modes",
          any("voice" in w for w in cap["ways_to_talk_to_me"]))
    check("capabilities reports power state", "power_actions_enabled" in cap)


def test_parts() -> None:
    car = parts.Car()
    check("a new schematic starts empty", car.state()["count"] == 0)

    r = car.command("make a car")
    check("'make a car' builds the base model", r["count"] == 17, str(r["count"]))
    check("the build reports what it made", "Built a car" in r["message"])

    r = car.command("make a sports car")
    names = [p["name"] for p in car.state()["parts"]]
    check("a sports car adds a spoiler and turbo", "spoiler" in names and "turbo" in names, str(names))

    before = next(p for p in car.state()["parts"] if p["name"] == "engine")["w"]
    r = car.command("add a heavy engine")
    after = next(p for p in car.state()["parts"] if p["name"] == "engine")["w"]
    check("'heavy engine' upgrades the engine in place", after > before and r["count"] == 19, f"{before}->{after}")

    r = car.command("add big wheels")
    wheel = next(p for p in car.state()["parts"] if p["name"] == "wheel_fl")
    check("'big wheels' scales the wheels", wheel["w"] > 46, str(wheel["w"]))

    r = car.command("paint it red")
    body = next(p for p in car.state()["parts"] if p["name"] == "body")
    check("'paint it red' colours the body", body["colour"].lower() == "#c0392b", body["colour"])

    r = car.command("remove the suspension")
    check("remove takes a part out",
          all(p["name"] != "suspension" for p in car.state()["parts"]))

    r = car.command("rotate left")
    check("rotate changes the angle", r["rotation"]["y"] != 26, str(r["rotation"]))

    r = car.command("clear")
    check("clear empties the model", r["count"] == 0)

    check("unknown part is refused politely", "error" in car.command("add a warp drive"))
    check("nonsense command is refused", "error" in car.command("make me a sandwich"))
    check("every part has geometry",
          all(k in parts.TEMPLATES["body"] for k in ("label", "x", "y", "z", "w", "h", "d", "colour")))


def test_image_search_shape() -> None:
    from unittest import mock

    box = ToolBox(Memory(str(Path(tempfile.mkdtemp()) / "img.db")))
    search = {"pages": [{"key": "File:Car.jpg"}]}
    info = {"query": {"pages": {"1": {
        "title": "File:Car.jpg",
        "imageinfo": [{
            "thumburl": "https://upload.wikimedia.org/x.jpg",
            "descriptionurl": "https://commons.wikimedia.org/wiki/File:Car.jpg",
            "extmetadata": {"Artist": {"value": "<a href='#'>Someone</a>"},
                            "LicenseShortName": {"value": "CC BY-SA 4.0"}},
        }],
    }}}}

    class R:
        def __init__(self, payload): self._p = payload; self.status_code = 200
        def raise_for_status(self): pass
        def json(self): return self._p

    with mock.patch("jarvis.net.get", side_effect=[R(search), R(info)]):
        out = json.loads(box.run("image_search", {"query": "a car", "limit": 1}))
    check("image search returns a url", out["images"][0]["url"].endswith("x.jpg"), str(out)[:120])
    check("image search strips html from the credit", out["images"][0]["credit"] == "Someone")
    check("image search keeps the licence", out["images"][0]["license"] == "CC BY-SA 4.0")
    check("image search records them for the UI", len(box.last_images) == 1)


def test_routes() -> None:
    from jarvis import server

    paths = {getattr(r, "path", "") for r in server.app.routes}
    for path in ("/api/chat", "/api/voice", "/api/history", "/api/memory", "/api/stats",
                 "/api/parts", "/api/capabilities", "/api/health"):
        check(f"route {path} is registered", path in paths)


def main() -> int:
    test_cache()
    test_trim_history()
    test_tool_schema_cache()
    test_wake_word()
    test_voice_agent_loop()
    test_memory_stats()
    test_feelings()
    test_fetch_guard()
    test_connectors()
    test_capabilities()
    test_parts()
    test_image_search_shape()
    test_routes()
    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("all core checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
