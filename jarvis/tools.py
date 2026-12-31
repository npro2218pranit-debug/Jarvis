"""Everything Jarvis can *do*. Each tool is a plain method + a JSON schema."""
from __future__ import annotations

import ipaddress
import json
import platform
import re
import shutil
import subprocess
import urllib.parse
from datetime import datetime
from typing import Any, Callable

from . import cache, config, connectors, net, system
from .memory import Memory

UA = net.USER_AGENT

WMO = {
    0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast",
    45: "fog", 48: "freezing fog", 51: "light drizzle", 53: "drizzle",
    55: "heavy drizzle", 56: "freezing drizzle", 57: "freezing drizzle",
    61: "light rain", 63: "rain", 65: "heavy rain", 66: "freezing rain",
    67: "freezing rain", 71: "light snow", 73: "snow", 75: "heavy snow",
    77: "snow grains", 80: "light showers", 81: "showers", 82: "violent showers",
    85: "snow showers", 86: "heavy snow showers", 95: "thunderstorm",
    96: "thunderstorm with hail", 99: "thunderstorm with heavy hail",
}

_SAFE_APP = re.compile(r"^[A-Za-z0-9 ._+/-]{1,80}$")


class ToolBox:
    """Holds the memory store and exposes tool schemas + dispatch."""

    def __init__(self, memory: Memory) -> None:
        self.memory = memory
        self.last_images: list[dict[str, Any]] = []
        self._tools: dict[str, Callable[..., Any]] = {
            "get_current_time": self.get_current_time,
            "get_weather": self.get_weather,
            "web_search": self.web_search,
            "save_note": self.save_note,
            "list_notes": self.list_notes,
            "search_notes": self.search_notes,
            "delete_note": self.delete_note,
            "remember_fact": self.remember_fact,
            "recall_facts": self.recall_facts,
            "forget_fact": self.forget_fact,
            "open_app": self.open_app,
            "open_url": self.open_url,
            "system_status": self.system_status,
            "system_power": self.system_power,
            "system_volume": self.system_volume,
            "system_brightness": self.system_brightness,
            "lock_screen": self.lock_screen,
            "take_screenshot": self.take_screenshot,
            "fetch_url": self.fetch_url,
            "ask_other_ai": self.ask_other_ai,
            "image_search": self.image_search,
            "wikipedia_search": self.wikipedia_search,
            "youtube_search": self.youtube_search,
            "generate_image": self.generate_image,
            "news_search": self.news_search,
            "dictionary": self.dictionary,
            "translate": self.translate,
            "currency_convert": self.currency_convert,
            "calculate": self.calculate,
            "unit_convert": self.unit_convert,
            "world_time": self.world_time,
            "connectors_list": self.connectors_list,
            "files_search": self.files_search,
            "files_read": self.files_read,
            "capabilities": self.capabilities,
        }

    # --- schema plumbing -------------------------------------------------
    def schemas(self) -> list[dict[str, Any]]:
        return SCHEMAS

    def run(self, name: str, args: dict[str, Any] | str | None) -> str:
        fn = self._tools.get(name)
        if fn is None:
            return json.dumps({"error": f"unknown tool {name!r}"})
        if isinstance(args, str):
            try:
                args = json.loads(args or "{}")
            except json.JSONDecodeError:
                return json.dumps({"error": "arguments were not valid JSON"})
        try:
            result = fn(**(args or {}))
        except TypeError as exc:
            return json.dumps({"error": f"bad arguments: {exc}"})
        except Exception as exc:  # surface, never swallow
            return json.dumps({"error": f"{type(exc).__name__}: {exc}"})
        return result if isinstance(result, str) else json.dumps(result, ensure_ascii=False)

    # --- tools -----------------------------------------------------------
    def get_current_time(self) -> dict[str, str]:
        now = datetime.now().astimezone()
        return {
            "local_time": now.strftime("%Y-%m-%d %H:%M:%S %Z"),
            "weekday": now.strftime("%A"),
        }

    def get_weather(self, city: str, days: int = 1) -> dict[str, Any]:
        """Current conditions plus a short forecast. Geocoding and results are cached."""
        days = max(1, min(int(days), 7))
        place = cache.GEOCODE.get_or_set(city.strip().lower(), lambda: self._geocode(city))
        if place is None or "error" in place:
            return place or {"error": f"could not find a place called {city!r}"}
        key = f"{place['latitude']},{place['longitude']},{days}"
        return cache.WEATHER.get_or_set(key, lambda: self._forecast(place, days))

    def _geocode(self, city: str) -> dict[str, Any]:
        resp = net.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city, "count": 1, "language": "en", "format": "json"},
        )
        resp.raise_for_status()
        hits = (resp.json() or {}).get("results") or []
        if not hits:
            return {"error": f"could not find a place called {city!r}"}
        hit = hits[0]
        return {
            "name": hit.get("name"),
            "admin1": hit.get("admin1"),
            "country": hit.get("country"),
            "latitude": hit["latitude"],
            "longitude": hit["longitude"],
        }

    def _forecast(self, place: dict[str, Any], days: int) -> dict[str, Any]:
        resp = net.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,"
                           "weather_code,wind_speed_10m",
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                "forecast_days": days,
                "timezone": "auto",
            },
        )
        resp.raise_for_status()
        data = resp.json()
        cur = data.get("current", {})
        daily = data.get("daily", {})
        out: dict[str, Any] = {
            "place": ", ".join(
                p for p in (place.get("name"), place.get("admin1"), place.get("country")) if p
            ),
            "now": {
                "temperature_c": cur.get("temperature_2m"),
                "feels_like_c": cur.get("apparent_temperature"),
                "humidity_pct": cur.get("relative_humidity_2m"),
                "wind_kmh": cur.get("wind_speed_10m"),
                "conditions": WMO.get(cur.get("weather_code"), "unknown"),
            },
            "daily": [
                {
                    "date": day,
                    "max_c": daily["temperature_2m_max"][i],
                    "min_c": daily["temperature_2m_min"][i],
                    "rain_chance_pct": daily["precipitation_probability_max"][i],
                }
                for i, day in enumerate(daily.get("time", [])[:days])
            ],
        }
        return out

    def web_search(self, query: str, max_results: int = 5) -> dict[str, Any]:
        """Tavily if a key is set, otherwise DuckDuckGo's HTML page (no key)."""
        limit = max(1, min(int(max_results), 8))
        key = f"{query.strip().lower()}|{limit}|{bool(config.TAVILY_API_KEY)}"
        return cache.SEARCH.get_or_set(key, lambda: self._search_uncached(query, limit))

    def _search_uncached(self, query: str, limit: int) -> dict[str, Any]:
        if config.TAVILY_API_KEY:
            return self._search_tavily(query, limit)
        return self._search_duckduckgo(query, limit)

    def _search_tavily(self, query: str, limit: int) -> dict[str, Any]:
        resp = net.post(
            "https://api.tavily.com/search",
            json={"api_key": config.TAVILY_API_KEY, "query": query,
                  "max_results": limit, "search_depth": "basic"},
            headers={"Authorization": f"Bearer {config.TAVILY_API_KEY}"},
        )
        resp.raise_for_status()
        hits = (resp.json() or {}).get("results") or []
        return {
            "query": query,
            "source": "tavily",
            "results": [
                {"title": h.get("title", ""), "url": h.get("url", ""),
                 "snippet": (h.get("content") or "")[:400]}
                for h in hits[:limit]
            ],
        }

    def _search_duckduckgo(self, query: str, limit: int) -> dict[str, Any]:
        """DuckDuckGo HTML endpoint: no API key needed."""
        from bs4 import BeautifulSoup

        resp = net.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query},
        )
        resp.raise_for_status()
        if resp.status_code == 202 or "anomaly" in resp.text.lower()[:4000]:
            return {
                "query": query,
                "results": [],
                "error": "DuckDuckGo refused this request as automated traffic. "
                         "Add a free TAVILY_API_KEY to .env, or try again later.",
            }
        soup = BeautifulSoup(resp.text, "html.parser")
        results = []
        for node in soup.select(".result"):
            link = node.select_one(".result__a")
            if not link:
                continue
            href = link.get("href", "")
            if href.startswith("//duckduckgo.com/l/?uddg="):
                qs = urllib.parse.parse_qs(urllib.parse.urlparse("https:" + href).query)
                href = (qs.get("uddg") or [href])[0]
            snippet = node.select_one(".result__snippet")
            results.append(
                {
                    "title": link.get_text(" ", strip=True),
                    "url": href,
                    "snippet": snippet.get_text(" ", strip=True) if snippet else "",
                }
            )
            if len(results) >= limit:
                break
        if not results:
            return {"query": query, "results": [],
                    "error": "DuckDuckGo returned a page I could not read. "
                             "Add a free TAVILY_API_KEY to .env for reliable search."}
        return {"query": query, "source": "duckduckgo", "results": results}

    # notes
    def save_note(self, title: str, body: str = "") -> dict[str, Any]:
        note_id = self.memory.add_note(title.strip() or "untitled", body.strip())
        return {"saved": True, "id": note_id, "title": title}

    def list_notes(self, limit: int = 10) -> dict[str, Any]:
        return {"notes": self.memory.list_notes(limit=max(1, min(int(limit), 50)))}

    def search_notes(self, query: str, limit: int = 10) -> dict[str, Any]:
        return {"notes": self.memory.search_notes(query, limit=max(1, min(int(limit), 50)))}

    def delete_note(self, note_id: int) -> dict[str, Any]:
        return {"deleted": self.memory.delete_note(int(note_id)), "id": note_id}

    # long-term facts
    def remember_fact(self, topic: str, detail: str) -> dict[str, Any]:
        self.memory.remember(topic, detail)
        return {"remembered": True, "topic": topic.strip().lower(), "detail": detail}

    def recall_facts(self, query: str = "", limit: int = 20) -> dict[str, Any]:
        return {
            "facts": self.memory.recall(
                query.strip() or None, limit=max(1, min(int(limit), 50))
            )
        }

    def forget_fact(self, topic: str) -> dict[str, Any]:
        return {"forgotten": self.memory.forget(topic), "topic": topic.strip().lower()}

    # actions on the user's machine
    def open_app(self, app: str) -> dict[str, Any]:
        if not config.ALLOW_ACTIONS:
            return {"error": "actions are disabled (JARVIS_ALLOW_ACTIONS=0)"}
        app = app.strip()
        if not _SAFE_APP.match(app):
            return {"error": "app name has characters I will not run"}
        system = platform.system()
        try:
            if system == "Windows":
                subprocess.Popen(["cmd", "/c", "start", "", app], shell=False)
            elif system == "Darwin":
                subprocess.Popen(["open", "-a", app], shell=False)
            else:
                path = shutil.which(app)
                if not path:
                    return {"error": f"{app!r} is not installed or not on PATH"}
                subprocess.Popen([path], shell=False, start_new_session=True)
        except OSError as exc:
            return {"error": f"{type(exc).__name__}: {exc}"}
        return {"opened": app, "platform": system}

    def open_url(self, url: str) -> dict[str, Any]:
        if not config.ALLOW_ACTIONS:
            return {"error": "actions are disabled (JARVIS_ALLOW_ACTIONS=0)"}
        if not re.match(r"^https?://", url.strip(), re.I):
            url = "https://" + url.strip()
        system = platform.system()
        try:
            if system == "Windows":
                subprocess.Popen(["cmd", "/c", "start", "", url], shell=False)
            elif system == "Darwin":
                subprocess.Popen(["open", url], shell=False)
            else:
                opener = shutil.which("xdg-open")
                if not opener:
                    return {"error": "xdg-open not available on this machine"}
                subprocess.Popen([opener, url], shell=False, start_new_session=True)
        except OSError as exc:
            return {"error": f"{type(exc).__name__}: {exc}"}
        return {"opened": url}

    # --- machine control -------------------------------------------------
    def _actions_gate(self) -> dict[str, Any] | None:
        if not config.ALLOW_ACTIONS:
            return {"error": "machine actions are disabled (JARVIS_ALLOW_ACTIONS=0)"}
        return None

    def system_status(self) -> dict[str, Any]:
        return system.status()

    def system_power(self, action: str, confirm: bool = False) -> dict[str, Any]:
        blocked = self._actions_gate()
        if blocked:
            return blocked
        if not confirm:
            return {
                "error": "not done: ask the user to confirm first, then call again with confirm=true",
                "action": action,
            }
        return system.power(action)

    def system_volume(self, change: str) -> dict[str, Any]:
        return self._actions_gate() or system.volume(change)

    def system_brightness(self, level: int) -> dict[str, Any]:
        return self._actions_gate() or system.brightness(level)

    def lock_screen(self) -> dict[str, Any]:
        return self._actions_gate() or system.lock()

    def take_screenshot(self, name: str = "") -> dict[str, Any]:
        return self._actions_gate() or system.screenshot(name)

    # --- reading the web -------------------------------------------------
    @staticmethod
    def _is_private(url: str) -> bool:
        """Refuse localhost / private ranges so the model cannot probe this machine."""
        host = urllib.parse.urlparse(url).hostname or ""
        if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
            return True
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            return host.endswith(".local") or host.endswith(".internal")
        return ip.is_private or ip.is_loopback or ip.is_link_local

    def fetch_url(self, url: str, max_chars: int = 4000) -> dict[str, Any]:
        """Download a page and return its readable text, for citing a real source."""
        from bs4 import BeautifulSoup

        url = (url or "").strip()
        if not re.match(r"^https?://", url, re.I):
            url = "https://" + url
        if self._is_private(url):
            return {"error": "refusing to fetch a local or private address"}
        resp = net.get(url, timeout=20, allow_redirects=True)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "noscript", "header", "footer", "nav", "form", "svg"]):
            tag.decompose()
        title = soup.title.get_text(" ", strip=True) if soup.title else ""
        body = re.sub(r"\n{2,}", "\n", soup.get_text("\n", strip=True))
        limit = max(500, min(int(max_chars), 8000))
        return {
            "url": resp.url,
            "status": resp.status_code,
            "title": title[:200],
            "text": body[:limit],
            "truncated": len(body) > limit,
            "chars": len(body),
        }

    def ask_other_ai(self, question: str, model: str = "") -> dict[str, Any]:
        """Put the question to a different model through OpenRouter."""
        if not config.ALLOW_SECOND_AI:
            return {"error": "second opinions are disabled (JARVIS_ALLOW_SECOND_AI=0)"}
        if not config.OPENROUTER_API_KEY:
            return {"error": "needs OPENROUTER_API_KEY in .env"}
        chosen = (model or config.SECOND_AI_MODEL or config.MODEL).strip()
        resp = net.post(
            f"{config.OPENROUTER_BASE_URL}/chat/completions",
            json={
                "model": chosen,
                "messages": [{"role": "user", "content": question}],
                "max_tokens": 600,
            },
            headers={"Authorization": f"Bearer {config.OPENROUTER_API_KEY}"},
            timeout=60,
        )
        resp.raise_for_status()
        data = resp.json()
        answer = ""
        if data.get("choices"):
            answer = (data["choices"][0]["message"].get("content") or "").strip()
        return {
            "asked_model": chosen,
            "answered_by": data.get("model", chosen),
            "answer": answer[:2000] or "(empty reply)",
            "source": "openrouter",
        }

    # --- pictures --------------------------------------------------------
    def image_search(self, query: str, limit: int = 3) -> dict[str, Any]:
        """Real photographs from Wikimedia Commons, with the credit attached."""
        limit = max(1, min(int(limit), 6))
        query = (query or "").strip()
        if not query:
            return {"error": "give me something to look for"}
        headers = {"User-Agent": f"{config.APP_NAME}/{config.VERSION} (personal AI assistant)"}

        found = net.get(
            "https://commons.wikimedia.org/w/rest.php/v1/search/page",
            params={"q": query, "limit": limit},
            headers=headers,
        )
        found.raise_for_status()
        keys = [page["key"] for page in (found.json() or {}).get("pages", []) if page.get("key")]
        if not keys:
            self.last_images = []
            return {"query": query, "images": [], "note": "no photographs found for that"}

        info = net.get(
            "https://commons.wikimedia.org/w/api.php",
            params={
                "action": "query", "format": "json", "prop": "imageinfo",
                "iiprop": "url|extmetadata", "iiurlwidth": 900,
                "titles": "|".join(keys),
            },
            headers=headers,
        )
        info.raise_for_status()
        images: list[dict[str, Any]] = []
        for page in ((info.json() or {}).get("query") or {}).get("pages", {}).values():
            details = (page.get("imageinfo") or [{}])[0]
            meta = details.get("extmetadata") or {}
            credit = re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", "")).strip()
            url = details.get("thumburl") or details.get("url")
            if not url:
                continue
            images.append(
                {
                    "title": page.get("title", "").replace("File:", ""),
                    "url": url,
                    "page": details.get("descriptionurl"),
                    "credit": credit[:80] or "Wikimedia Commons",
                    "license": (meta.get("LicenseShortName") or {}).get("value", ""),
                }
            )
        self.last_images = images
        return {"query": query, "source": "wikimedia commons", "images": images}

    # --- more sources ----------------------------------------------------
    def wikipedia_search(self, query: str, limit: int = 3) -> dict[str, Any]:
        """Search Wikipedia for a topic."""
        limit = max(1, min(int(limit), 5))
        resp = net.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "query", "list": "search", "srsearch": query,
                    "srlimit": limit, "format": "json"},
            headers={"User-Agent": f"{config.APP_NAME}/{config.VERSION} (personal assistant)"},
        )
        resp.raise_for_status()
        hits = ((resp.json() or {}).get("query") or {}).get("search") or []
        results = []
        for h in hits:
            title = h.get("title", "")
            results.append({
                "title": title,
                "snippet": re.sub(r"<[^>]+>", "", h.get("snippet", "")),
                "url": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
            })
        return {"query": query, "source": "wikipedia", "results": results}

    def youtube_search(self, query: str, limit: int = 3) -> dict[str, Any]:
        """Find YouTube videos for a topic."""
        limit = max(1, min(int(limit), 5))
        resp = net.get(
            "https://www.youtube.com/results",
            params={"search_query": query},
            headers={"Accept-Language": "en"},
        )
        resp.raise_for_status()
        found = re.search(r"var ytInitialData = (\{.*?\});</script>", resp.text, re.S)
        if not found:
            return {"query": query, "videos": [], "note": "youtube returned an unexpected page"}
        data = json.loads(found.group(1))
        videos: list[dict[str, Any]] = []

        def walk(node: Any) -> None:
            if isinstance(node, dict):
                if "videoRenderer" in node and len(videos) < limit:
                    v = node["videoRenderer"]
                    title = "".join(r.get("text", "") for r in (v.get("title", {}).get("runs") or []))
                    channel = "".join(r.get("text", "") for r in (v.get("ownerText", {}).get("runs") or []))
                    videos.append({
                        "title": title,
                        "channel": channel,
                        "length": (v.get("lengthText") or {}).get("simpleText", ""),
                        "url": "https://www.youtube.com/watch?v=" + (v.get("videoId") or ""),
                    })
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)

        walk(data)
        return {"query": query, "source": "youtube", "videos": videos}

    def generate_image(self, prompt: str) -> dict[str, Any]:
        """Create an AI-generated picture from a description and show it to the user."""
        prompt = (prompt or "").strip()
        if not prompt:
            return {"error": "describe the picture you want"}
        url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt)
               + "?width=768&height=768&nologo=true")
        self.last_images = [{
            "title": prompt, "url": url, "page": url,
            "credit": "AI-generated image (pollinations.ai)", "license": "",
        }]
        return {"prompt": prompt, "url": url,
                "note": "AI-generated picture; it is shown to the user. Say you made it."}


    # --- everyday helpers -------------------------------------------------
    def news_search(self, query: str, limit: int = 5) -> dict[str, Any]:
        """Headlines from Google News RSS (no key)."""
        import xml.etree.ElementTree as ET

        limit = max(1, min(int(limit), 10))
        resp = net.get(
            "https://news.google.com/rss/search",
            params={"q": query, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"},
        )
        resp.raise_for_status()
        root = ET.fromstring(resp.content)
        items = []
        for item in root.iter("item"):
            items.append({
                "title": (item.findtext("title") or "").strip(),
                "link": (item.findtext("link") or "").strip(),
                "published": (item.findtext("pubDate") or "").strip(),
            })
            if len(items) >= limit:
                break
        return {"query": query, "source": "google news", "headlines": items}

    def dictionary(self, word: str) -> dict[str, Any]:
        """Meaning, pronunciation and examples for an English word."""
        word = (word or "").strip()
        resp = net.get("https://api.dictionaryapi.dev/api/v2/entries/en/" + urllib.parse.quote(word))
        if resp.status_code == 404:
            return {"error": f"no definition found for {word!r}"}
        resp.raise_for_status()
        data = resp.json()
        entry = data[0] if isinstance(data, list) and data else {}
        meanings = []
        for m in (entry.get("meanings") or [])[:3]:
            defs = [d.get("definition", "") for d in (m.get("definitions") or [])[:2]]
            meanings.append({"part_of_speech": m.get("partOfSpeech", ""), "definitions": defs})
        return {
            "word": entry.get("word", word),
            "phonetic": entry.get("phonetic", ""),
            "meanings": meanings,
        }

    def translate(self, text: str, to: str, source: str = "en") -> dict[str, Any]:
        """Translate text between languages using the free MyMemory API."""
        text = (text or "").strip()
        if not text:
            return {"error": "nothing to translate"}
        resp = net.get(
            "https://api.mymemory.translated.net/get",
            params={"q": text[:500], "langpair": f"{source}|{to}"},
        )
        resp.raise_for_status()
        data = resp.json()
        return {
            "from": source, "to": to,
            "translated": (data.get("responseData") or {}).get("translatedText", ""),
        }

    def currency_convert(self, amount: float, from_currency: str, to_currency: str) -> dict[str, Any]:
        """Convert money using live exchange rates."""
        frm = (from_currency or "USD").upper()
        to = (to_currency or "INR").upper()
        resp = net.get(f"https://open.er-api.com/v6/latest/{frm}")
        resp.raise_for_status()
        data = resp.json()
        rate = (data.get("rates") or {}).get(to)
        if rate is None:
            return {"error": f"no rate for {to}"}
        try:
            amount = float(amount)
        except (TypeError, ValueError):
            return {"error": "amount must be a number"}
        return {"amount": amount, "from": frm, "to": to, "rate": rate,
                "converted": round(amount * rate, 2), "date": data.get("time_last_update_utc", "")}

    def calculate(self, expression: str) -> dict[str, Any]:
        """Do arithmetic safely - no eval, only numbers and operators."""
        import ast
        import operator

        ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
               ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
               ast.USub: operator.neg}

        def ev(node: Any) -> float:
            if isinstance(node, ast.Expression):
                return ev(node.body)
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
                return node.value
            if isinstance(node, ast.BinOp) and type(node.op) in ops:
                return ops[type(node.op)](ev(node.left), ev(node.right))
            if isinstance(node, ast.UnaryOp) and type(node.op) in ops:
                return ops[type(node.op)](ev(node.operand))
            raise ValueError("only numbers, + - * / % and ** are allowed")

        try:
            tree = ast.parse(str(expression).replace("^", "**"), mode="eval")
            result = ev(tree)
        except Exception as exc:
            return {"error": f"could not calculate that: {exc}"}
        return {"expression": expression, "result": result}

    def unit_convert(self, value: float, from_unit: str, to_unit: str) -> dict[str, Any]:
        """Convert length, mass, temperature and speed units."""
        factors = {
            "mm": 0.001, "cm": 0.01, "m": 1.0, "km": 1000.0, "inch": 0.0254, "ft": 0.3048,
            "mile": 1609.344, "g": 0.001, "kg": 1.0, "lb": 0.45359237, "oz": 0.0283495,
            "kmh": 0.277778, "mph": 0.44704, "ms": 1.0,
        }
        a = (from_unit or "").lower()
        b = (to_unit or "").lower()
        try:
            value = float(value)
        except (TypeError, ValueError):
            return {"error": "value must be a number"}
        temp = {"c": "c", "celsius": "c", "f": "f", "fahrenheit": "f", "k": "k", "kelvin": "k"}
        if a in temp and b in temp:
            c = value if temp[a] == "c" else (value - 32) * 5 / 9 if temp[a] == "f" else value - 273.15
            out = c if temp[b] == "c" else c * 9 / 5 + 32 if temp[b] == "f" else c + 273.15
            return {"value": value, "from": from_unit, "to": to_unit, "result": round(out, 2)}
        if a not in factors or b not in factors:
            return {"error": "unknown unit. Try km, m, cm, inch, ft, mile, kg, g, lb, oz, kmh, mph, C, F, K"}
        return {"value": value, "from": from_unit, "to": to_unit,
                "result": round(value * factors[a] / factors[b], 4)}

    def world_time(self, place: str = "") -> dict[str, Any]:
        """Current time in a city or timezone (offline)."""
        from datetime import datetime
        from zoneinfo import ZoneInfo

        city = (place or "").strip().lower()
        zones = {
            "delhi": "Asia/Kolkata", "mumbai": "Asia/Kolkata", "india": "Asia/Kolkata",
            "pune": "Asia/Kolkata", "bhopal": "Asia/Kolkata", "london": "Europe/London",
            "paris": "Europe/Paris", "new york": "America/New_York", "tokyo": "Asia/Tokyo",
            "dubai": "Asia/Dubai", "sydney": "Australia/Sydney", "moscow": "Europe/Moscow",
            "singapore": "Asia/Singapore", "beijing": "Asia/Shanghai",
        }
        zone = zones.get(city) or (place.strip() if "/" in place else "Asia/Kolkata")
        try:
            now = datetime.now(ZoneInfo(zone))
        except Exception:
            return {"error": f"unknown place or timezone: {place!r}"}
        return {"place": place or zone, "timezone": zone,
                "time": now.strftime("%Y-%m-%d %H:%M"), "weekday": now.strftime("%A")}


    # --- connectors + self-knowledge -------------------------------------
    def connectors_list(self) -> dict[str, Any]:
        return connectors.list_connectors()

    def files_search(self, query: str, limit: int = 10) -> dict[str, Any]:
        return connectors.files_search(query, limit)

    def files_read(self, path: str, max_chars: int = 6000) -> dict[str, Any]:
        return connectors.files_read(path, max_chars)

    def capabilities(self) -> dict[str, Any]:
        """Answer "what can you do?" from the real registry, not from guesswork."""
        groups: dict[str, list[str]] = {}
        for name in self._tools:
            if name.startswith("system_"):
                groups.setdefault("control this computer", []).append(name)
            elif name in ("open_app", "open_url", "take_screenshot", "lock_screen"):
                groups.setdefault("control this computer", []).append(name)
            elif name in ("save_note", "list_notes", "search_notes", "delete_note",
                          "remember_fact", "recall_facts", "forget_fact"):
                groups.setdefault("remember things", []).append(name)
            elif name in ("web_search", "fetch_url", "ask_other_ai"):
                groups.setdefault("find information", []).append(name)
            elif name in ("files_search", "files_read", "connectors_list"):
                groups.setdefault("read your files and connectors", []).append(name)
            elif name in ("news_search", "dictionary", "translate", "currency_convert",
                          "calculate", "unit_convert", "world_time"):
                groups.setdefault("everyday helpers", []).append(name)
            else:
                groups.setdefault("answer questions", []).append(name)
        return {
            "groups": groups,
            "connectors": connectors.list_connectors()["connectors"],
            "ways_to_talk_to_me": [
                "type in the web page or the terminal (jarvis cli)",
                "press the mic in the web page, or turn on Hands-free",
                "speak out loud with jarvis voice, or always-listening jarvis voice-agent",
                "send a text or voice note to the Telegram bot",
            ],
            "power_actions_enabled": config.ALLOW_POWER,
        }


def _schema(name: str, description: str, props: dict, required: list[str]) -> dict:
    return {
        "name": name,
        "description": description,
        "parameters": {"type": "object", "properties": props, "required": required},
    }


SCHEMAS: list[dict[str, Any]] = [
    _schema("get_current_time", "Current local date, time and weekday of the user.", {}, []),
    _schema(
        "get_weather",
        "Current conditions and a short forecast for a city. Use for any weather question.",
        {
            "city": {"type": "string", "description": "City name, e.g. 'Pune'"},
            "days": {"type": "integer", "description": "Forecast days, 1-7. Default 1."},
        },
        ["city"],
    ),
    _schema(
        "web_search",
        "Search the live web. Use for news, prices, facts you are unsure of, anything recent.",
        {
            "query": {"type": "string"},
            "max_results": {"type": "integer", "description": "1-8, default 5."},
        },
        ["query"],
    ),
    _schema(
        "save_note",
        "Save a note the user wants to keep.",
        {"title": {"type": "string"}, "body": {"type": "string"}},
        ["title"],
    ),
    _schema(
        "list_notes", "List the user's most recent notes.",
        {"limit": {"type": "integer"}}, [],
    ),
    _schema(
        "search_notes", "Search the user's notes by keyword.",
        {"query": {"type": "string"}, "limit": {"type": "integer"}}, ["query"],
    ),
    _schema(
        "delete_note", "Delete one note by its id.",
        {"note_id": {"type": "integer"}}, ["note_id"],
    ),
    _schema(
        "remember_fact",
        "Store a durable fact about the user (preferences, names, projects) so it survives restarts.",
        {"topic": {"type": "string", "description": "Short key, e.g. 'favourite tea'"},
         "detail": {"type": "string"}},
        ["topic", "detail"],
    ),
    _schema(
        "recall_facts",
        "Look up stored facts about the user. Call with no query to see them all.",
        {"query": {"type": "string"}, "limit": {"type": "integer"}}, [],
    ),
    _schema(
        "forget_fact", "Delete a stored fact by its topic key.",
        {"topic": {"type": "string"}}, ["topic"],
    ),
    _schema(
        "open_app",
        "Open a desktop application on the user's machine, e.g. 'chrome', 'notepad', 'spotify'.",
        {"app": {"type": "string"}}, ["app"],
    ),
    _schema(
        "open_url", "Open a web page in the user's default browser.",
        {"url": {"type": "string"}}, ["url"],
    ),
    _schema(
        "system_status",
        "Report this computer's CPU, memory, disk, battery and uptime.",
        {}, [],
    ),
    _schema(
        "system_power",
        "Shut down, restart, sleep or cancel a pending shutdown of the user's computer. "
        "ALWAYS ask the user to confirm before calling this, then pass confirm=true.",
        {
            "action": {"type": "string", "enum": ["shutdown", "restart", "sleep", "cancel"]},
            "confirm": {"type": "boolean", "description": "true only after the user said yes"},
        },
        ["action"],
    ),
    _schema(
        "system_volume", "Turn the volume up, down or mute the computer.",
        {"change": {"type": "string", "enum": ["up", "down", "mute"]}}, ["change"],
    ),
    _schema(
        "system_brightness", "Set the laptop screen brightness, 0 to 100.",
        {"level": {"type": "integer"}}, ["level"],
    ),
    _schema("lock_screen", "Lock the user's screen.", {}, []),
    _schema(
        "take_screenshot", "Take a screenshot of the whole screen and save it to the data folder.",
        {"name": {"type": "string", "description": "Optional label for the file"}}, [],
    ),
    _schema(
        "fetch_url",
        "Download a web page and read its text. Use after web_search when you need the actual "
        "content of a result, and name the source in your answer.",
        {"url": {"type": "string"}, "max_chars": {"type": "integer"}}, ["url"],
    ),
    _schema(
        "image_search",
        "Find real photographs of a thing (a car, animal, place, product) on Wikimedia Commons "
        "and show them to the user with credit. Use this whenever someone asks what something "
        "looks like. Then describe what the photos show and name the source.",
        {"query": {"type": "string"}, "limit": {"type": "integer", "description": "1-6, default 3"}},
        ["query"],
    ),
    _schema(
        "wikipedia_search",
        "Search Wikipedia for facts about a topic. Use it for encyclopedic questions.",
        {"query": {"type": "string"}, "limit": {"type": "integer"}}, ["query"],
    ),
    _schema(
        "youtube_search",
        "Find YouTube videos on a topic. Use it when the user wants a video, tutorial or demo.",
        {"query": {"type": "string"}, "limit": {"type": "integer"}}, ["query"],
    ),
    _schema(
        "generate_image",
        "Create an AI-generated picture from a text description and show it to the user. "
        "Use it when the user asks you to draw, make or generate an image.",
        {"prompt": {"type": "string"}}, ["prompt"],
    ),
    _schema("news_search", "Latest news headlines on a topic.",
            {"query": {"type": "string"}, "limit": {"type": "integer"}}, ["query"]),
    _schema("dictionary", "Definition and pronunciation of an English word.",
            {"word": {"type": "string"}}, ["word"]),
    _schema("translate", "Translate text from one language to another.",
            {"text": {"type": "string"}, "to": {"type": "string"}, "source": {"type": "string"}},
            ["text", "to"]),
    _schema("currency_convert", "Convert an amount of money between currencies.",
            {"amount": {"type": "number"}, "from_currency": {"type": "string"},
             "to_currency": {"type": "string"}}, ["amount", "from_currency", "to_currency"]),
    _schema("calculate", "Do arithmetic: numbers, + - * / % ** only.",
            {"expression": {"type": "string"}}, ["expression"]),
    _schema("unit_convert", "Convert length, mass, temperature or speed units.",
            {"value": {"type": "number"}, "from_unit": {"type": "string"},
             "to_unit": {"type": "string"}}, ["value", "from_unit", "to_unit"]),
    _schema("world_time", "Current time in a city or timezone, e.g. 'Tokyo' or 'Europe/London'.",
            {"place": {"type": "string"}}, []),
    _schema(
        "capabilities",
        "Describe what you can do, which connectors are available, and the ways the user can "
        "talk to you. Use this when asked 'what can you do' or 'help'.",
        {}, [],
    ),
    _schema(
        "connectors_list",
        "List the connectors (files, web, github, calendar) and whether each one works here.",
        {}, [],
    ),
    _schema(
        "files_search", "Search text files in the user's Jarvis folder for a word or phrase.",
        {"query": {"type": "string"}, "limit": {"type": "integer"}}, ["query"],
    ),
    _schema(
        "files_read", "Read one text file from the user's Jarvis folder, by relative path.",
        {"path": {"type": "string"}, "max_chars": {"type": "integer"}}, ["path"],
    ),
    _schema(
        "ask_other_ai",
        "Ask a different AI model the same question, to cross-check an answer or get another "
        "source. Mention which model answered.",
        {"question": {"type": "string"}, "model": {"type": "string"}}, ["question"],
    ),
]
