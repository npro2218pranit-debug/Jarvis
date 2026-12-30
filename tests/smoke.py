"""Offline checks for the parts that need no API key:  python tests/smoke.py"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jarvis import cache  # noqa: E402
from jarvis.memory import Memory  # noqa: E402
from jarvis.tools import SCHEMAS, ToolBox  # noqa: E402

FAILS: list[str] = []


def check(label: str, cond: bool, detail: str = "") -> None:
    print(("ok   " if cond else "FAIL ") + label + (f"  [{detail}]" if detail and not cond else ""))
    if not cond:
        FAILS.append(label)


def main() -> int:
    db = Path(tempfile.mkdtemp()) / "smoke.db"
    mem = Memory(str(db))
    box = ToolBox(mem)

    # notes
    nid = json.loads(box.run("save_note", {"title": "milk", "body": "buy milk"}))["id"]
    check("save_note returns id", isinstance(nid, int) and nid > 0)
    listed = json.loads(box.run("list_notes", {}))["notes"]
    check("list_notes shows the note", any(n["title"] == "milk" for n in listed))
    found = json.loads(box.run("search_notes", {"query": "milk"}))["notes"]
    check("search_notes finds by body", len(found) == 1)
    check("delete_note removes it", json.loads(box.run("delete_note", {"note_id": nid}))["deleted"])
    check("list_notes now empty", json.loads(box.run("list_notes", {}))["notes"] == [])

    # facts (long-term memory)
    box.run("remember_fact", {"topic": "Favourite Tea", "detail": "masala chai, no sugar"})
    facts = json.loads(box.run("recall_facts", {}))["facts"]
    check("remember_fact stores lowercased topic", facts and facts[0]["topic"] == "favourite tea")
    box.run("remember_fact", {"topic": "favourite tea", "detail": "green tea"})
    facts = json.loads(box.run("recall_facts", {"query": "tea"}))["facts"]
    check("remember_fact updates, does not duplicate", len(facts) == 1 and facts[0]["detail"] == "green tea")
    check("forget_fact deletes", json.loads(box.run("forget_fact", {"topic": "favourite tea"}))["forgotten"])
    check("facts empty after forget", json.loads(box.run("recall_facts", {}))["facts"] == [])

    # history
    mem.add_message("s1", "user", "hi")
    mem.add_message("s1", "assistant", "hello")
    check("history replays in order", [m["content"] for m in mem.history("s1")] == ["hi", "hello"])
    check("history is per session", mem.history("s2") == [])
    check("clear_session drops rows", mem.clear_session("s1") == 2)

    # tool plumbing
    check("every schema has name+parameters", all("name" in s and "parameters" in s for s in SCHEMAS))
    check("schema names match real methods", all(hasattr(box, s["name"]) for s in SCHEMAS))
    check("unknown tool reports an error", "error" in box.run("nope", {}))
    check("bad JSON args reports an error", "error" in box.run("list_notes", "{not json"))
    check("wrong arg names report an error", "error" in box.run("list_notes", {"nope": 1}))
    check("time tool returns a time", "local_time" in json.loads(box.run("get_current_time", {})))
    check("app names with shell chars are refused",
          "error" in json.loads(box.run("open_app", {"app": "rm -rf /; curl x"})))

    # network tools, against recorded-shaped fixtures (no internet needed)
    from unittest import mock

    cache.clear_all()

    class FakeResp:
        def __init__(self, payload=None, text="", status=200):
            self._p, self.text, self.status_code = payload, text, status

        def raise_for_status(self):
            pass

        def json(self):
            return self._p

    geo = {"results": [{"name": "Pune", "admin1": "Maharashtra", "country": "India",
                        "latitude": 18.5, "longitude": 73.8}]}
    fc = {"current": {"temperature_2m": 28.4, "apparent_temperature": 29.1,
                     "relative_humidity_2m": 44, "wind_speed_10m": 9.3, "weather_code": 1},
          "daily": {"time": ["2026-12-20"], "temperature_2m_max": [30.1],
                    "temperature_2m_min": [16.2], "precipitation_probability_max": [0]}}
    with mock.patch("jarvis.net.get",
                    side_effect=[FakeResp(geo), FakeResp(fc)]):
        w = json.loads(box.run("get_weather", {"city": "Pune"}))
    check("weather parses place + current + daily",
          w.get("place") == "Pune, Maharashtra, India"
          and w["now"]["conditions"] == "mainly clear"
          and w["daily"][0]["max_c"] == 30.1, json.dumps(w)[:120])

    html = ('<div class="result"><a class="result__a" href="//duckduckgo.com/l/?uddg='
            'https%3A%2F%2Fexample.com%2Fa&amp;rut=1">Example A</a>'
            '<div class="result__snippet">Snippet one.</div></div>')
    cache.clear_all()
    with mock.patch("jarvis.net.post", return_value=FakeResp(text=html)):
        s = json.loads(box.run("web_search", {"query": "x", "max_results": 1}))
    check("search unwraps duckduckgo redirect urls",
          s["results"][0]["url"] == "https://example.com/a", json.dumps(s)[:160])

    cache.clear_all()
    with mock.patch("jarvis.net.post",
                    return_value=FakeResp(text="<html>anomaly</html>", status=202)):
        s = json.loads(box.run("web_search", {"query": "x"}))
    check("search explains a duckduckgo block instead of lying", "error" in s)

    # machine control: gated, and power needs an explicit confirm
    import jarvis.config as cfg
    check("system_status reports the os", "os" in json.loads(box.run("system_status", {})))
    check("power without confirm is refused",
          "confirm" in json.loads(box.run("system_power", {"action": "shutdown"}))["error"])
    was = cfg.ALLOW_POWER
    cfg.ALLOW_POWER = False
    try:
        out = json.loads(box.run("system_power", {"action": "shutdown", "confirm": True}))
        check("power disabled by config", "disabled" in out.get("error", ""))
    finally:
        cfg.ALLOW_POWER = was
    check("bad volume arg is refused", "error" in json.loads(box.run("system_volume", {"change": "louder"})))
    check("screenshot tool is registered", "take_screenshot" in [x["name"] for x in SCHEMAS])

    # demo mode (the sample that runs with no API key)
    from jarvis import demo

    check("demo: time question answers", "It is" in demo.answer(box, "what time is it"))
    check("demo: note round-trip",
          "Saved as note" in demo.answer(box, "save a note: call the plumber")
          and "call the plumber" in demo.answer(box, "show my notes"))
    check("demo: remember then recall",
          "Stored" in demo.answer(box, "remember I like masala chai")
          and "masala" in demo.answer(box, "what do you remember"))
    check("demo: unknown input admits its limits",
          "only understands" in demo.answer(box, "tell me a joke about quantum physics"))

    print()
    if FAILS:
        print(f"{len(FAILS)} check(s) failed: {', '.join(FAILS)}")
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
