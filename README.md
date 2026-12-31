# Jarvis

A personal AI assistant that runs on your own machine. Text or voice in, text or voice out,
with real tools (weather, web search, notes, long-term memory, opening apps) and a web UI,
a terminal UI and a Telegram bot — all sharing one brain and one SQLite memory.

Version 0.6.1.

**Providers:** OpenAI, Anthropic, or **OpenRouter** (one key, hundreds of models, some free).
Voice is always OpenAI.

---

## 1. The build plan (where this starter sits)

| Phase | What it adds | Status in this zip |
|---|---|---|
| 0. Skeleton | config, memory store, tool registry, model loop | **done** |
| 1. Text brain | chat with tool-calling, both OpenAI and Anthropic | **done** |
| 2. Tools | weather, web search, notes, memory, open app/url | **done** |
| 3. Typing UI | terminal chat + browser chat box | **done** |
| 4. Voice | speech-to-text, text-to-speech, mic loop | **done** (needs a real mic to try) |
| 5. Surfaces | FastAPI web UI, Telegram bot, one-click laptop launchers | **done** |
| 6. Sample | `python -m jarvis.demo` — scripted replies, real tools, no key | **done** |
| 7. Next for you | wake word ("Hey Jarvis"), calendar/email tools, RAG over your PDFs, phone notifications | not built |

Suggested order for the next phase: add one tool at a time to `jarvis/tools.py` plus its schema,
then let the model decide when to call it. That file is the only place that needs to grow.

---

## 2. Setup (5 minutes)

### The easy way — one file, `START.bat`

**Windows:** double-click **`START.bat`**. That is the whole setup.

It needs **Python 3.10 or newer** (python.org, with "Add python.exe to PATH" ticked). The Python
Install Manager from python.org works too — answer `y` to its app-execution-aliases prompt so the
`python` command points at real Python.

It creates the Python environment, installs the dependencies, opens `.env` in Notepad so you can
paste your key, checks everything, then starts Jarvis and opens your browser. The first run takes
a few minutes; after that it starts in seconds. Leave the window open while you use the app.

**macOS / Linux:** `bash START.sh` (or `chmod +x START.sh` once, then `./START.sh`).

If anything is wrong, the window stays open and names the problem — missing Python, no internet,
an empty key line, or the port already in use.

Once set up, you can also use the `jarvis` command (see below).

### Building Jarvis.exe (no Python needed on the machine that runs it)

On Windows, run **`build_exe.bat`** once. It installs PyInstaller and produces `dist\Jarvis.exe`
(about 80 MB, everything bundled).

Then:

1. Make a folder, e.g. `C:\JarvisApp`.
2. Copy `Jarvis.exe` into it, and copy your `.env` beside it.
3. Double-click `Jarvis.exe`.

No Python, no venv, no `START.bat` on that machine. The exe creates `data\` next to itself on
first run (notes, facts, history) and opens the browser.

You need Python **once**, on the machine that builds it — PyInstaller cannot cross-compile, so a
Windows exe has to be built on Windows. The build is not reproducible across machines: rebuild
after changing the code.

### The `jarvis` command

After `install.bat` has registered it:

```
jarvis            web UI (default), opens the browser for you
jarvis cli        chat in the terminal
jarvis demo       sample mode, no key needed
jarvis voice      talk out loud
jarvis voice-agent always-listening agent ("jarvis ..." wake word)
jarvis bot        Telegram bot
jarvis doctor     explain why it will not start
jarvis check      run the offline self-test
jarvis --version  print the version
jarvis --help     list every command
```

`jarvis` finds its own virtual environment, so it works from any folder and you never have to
activate anything. If it says `'jarvis' is not recognized`, the PATH entry is missing — see
Troubleshooting. Double-clicking `jarvis.bat` in the project folder always works.

### How the browser gets open

| Step | What happens |
|---|---|
| you type `jarvis` | the Python server starts on port 8000 |
| server starts | it prints `open this in your browser: http://127.0.0.1:8000` |
| about 1.5 s later | it opens your default browser at that URL by itself |
| you type or press the mic | the page calls the server on the same address |

If the browser does not open, paste `http://127.0.0.1:8000` into it manually. If the server
prints a different port (8000 was busy), use that number instead. Set `JARVIS_OPEN_BROWSER=0`
to stop it opening a window.

### If http://127.0.0.1:8000 will not open

Run this first — it names the problem in one screen:

```
jarvis doctor
```

Then check the three things that actually cause it:

| Check | What to look for |
|---|---|
| Is the cmd window still open? | The server **is** that window. Close it or press Ctrl+C and the site stops. It must stay open while you use the page. |
| Did the window print an error and exit? | `Configuration problem: ... is missing` means `.env` has no key. `Port 8000 is already in use` means it is already running (just open the URL) or another program holds the port (set `JARVIS_PORT=8001`). |
| Are you on the same machine? | `127.0.0.1` only exists on the computer running the server. A phone or another laptop needs the tunnel described in §2. |

### The manual way

```bash
cd jarvis-assistant
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # then paste your key into .env
```

`.env.example` ships set to OpenRouter. If you'd rather use OpenAI directly, set
`JARVIS_PROVIDER=openai` and fill `OPENAI_API_KEY` instead.

Now pick how you want to talk to it:

```bash
python -m jarvis.demo             # SAMPLE: try it now, no API key needed
python -m jarvis                  # prints the entry points
python -m jarvis.cli              # TYPE in the terminal
python -m jarvis.server           # TYPE or TALK in the browser -> http://127.0.0.1:8000
python -m jarvis.voice_loop       # TALK out loud; you can still type (press Enter to speak)
python -m jarvis.telegram_bot     # text or voice notes from your phone
```

The browser UI has a text box **and** a mic button — that is the easiest place to start.
Voice needs `sounddevice` + a working mic, so it only works on your laptop, not on a server.

> **Open the URL, not the file.** `python -m jarvis.server` prints `http://127.0.0.1:8000` and opens
> it for you. Double-clicking `jarvis/web/index.html` gives a blank-looking page with
> "Cannot reach the Jarvis server" — that page has no backend to talk to.

### Sample run, before you buy a key

`python -m jarvis.demo` is the sample: scripted replies, real tools, no API key.

```
you  > save a note: call the plumber tomorrow
jarvis> Saved as note #1: call the plumber tomorrow

you  > show my notes
jarvis> #1  call the plumber tomorrow

you  > remember I like masala chai, no sugar
jarvis> Stored. I'll recall it as "i like masala": I like masala chai, no sugar

you  > what do you remember
jarvis> - i like masala: I like masala chai, no sugar

you  > what time is it
jarvis> It is 2026-12-20 12:49:56 UTC (Sunday)
```

Weather and search need working internet; notes, memory and the clock never do.

### Running it on your own laptop

Everything is plain Python 3.10+, so it runs the same on Windows, macOS and Linux.

| | Windows | macOS | Linux |
|---|---|---|---|
| Launcher | `run.bat` | `./run.sh` | `./run.sh` |
| Activate venv | `.venv\Scripts\activate` | `source .venv/bin/activate` | `source .venv/bin/activate` |
| Microphone | allow it when Windows asks | allow Terminal/Python in System Settings → Privacy → Microphone | install `portaudio19-dev` first, then `pip install sounddevice` |
| Opens apps with | `start` | `open -a` | `xdg-open` / PATH |
| Data file | `data\jarvis.db` | `data/jarvis.db` | `data/jarvis.db` |

The web UI binds to `127.0.0.1`, so only your own laptop can reach it. Your phone can too
if you later put it behind a tunnel (Tailscale, Cloudflare Tunnel) — not by default.

First run on Windows may show a firewall prompt; "Allow on private networks" is enough.

---

## 3. How it is put together

```
jarvis/
  config.py        every setting, read once from .env
  memory.py        SQLite: messages, notes, facts
  tools.py         the 12 things Jarvis can do + their JSON schemas
  llm.py           the agent loop (model -> tool call -> model -> answer)
  voice.py         speech-to-text, text-to-speech, mic recording
  cli.py           terminal chat
  voice_loop.py    hands-free loop (also accepts typing)
  demo.py          the no-key sample mode
  launcher.py      the `jarvis` command (arg parsing, access code, dispatch)
  doctor.py        `jarvis doctor` — environment checks with fixes
  server.py        FastAPI JSON API + serves the web UI
  telegram_bot.py  Telegram front-end
  web/index.html   the whole browser UI in one file
pyproject.toml     makes `jarvis` an installed command
install.bat/sh     one-time setup, registers the command
jarvis.bat/sh      the command itself (points at the project's venv)
run.bat / run.sh   a menu, if you prefer clicking
jarvis/            the package
requirements.txt   core dependencies (required)
requirements-voice.txt  optional voice packages (sounddevice, soundfile, numpy)
tests/smoke.py     offline checks, no API key needed
```

The loop is always the same:

1. Build a system prompt (persona + today's date + stored facts about you).
2. Send it to the model together with the last 20 messages and the tool schemas.
3. If the model asks for a tool, run it locally, feed the result back, repeat (max 6 rounds).
4. Save both sides of the exchange to SQLite and return the text.
5. Optionally turn the text into speech.

---

## 3a. What Jarvis can do (35 tools)

| Group | Tools |
|---|---|
| Time and weather | `get_current_time`, `get_weather` (current + 7-day, cached 10 min) |
| Web | `web_search`, `fetch_url` (reads a page's text so it can cite it), `ask_other_ai`, `image_search`, `wikipedia_search`, `youtube_search`, `generate_image` |
| Memory | `save_note`, `list_notes`, `search_notes`, `delete_note`, `remember_fact`, `recall_facts`, `forget_fact` |
| Machine | `open_app`, `open_url`, `system_status`, `system_power`, `system_volume`, `system_brightness`, `lock_screen`, `take_screenshot` |
| Files and connectors | `files_search`, `files_read`, `connectors_list`, `capabilities` |
| Visual | `image_search`, `generate_image` |
| Everyday | `news_search`, `dictionary`, `translate`, `currency_convert`, `calculate`, `unit_convert`, `world_time` |

`ask_other_ai` puts the same question to a second model through OpenRouter, so you can
cross-check an answer or get a second source. Set `JARVIS_SECOND_AI_MODEL` to pick which one;
it falls back to your main model. Disable with `JARVIS_ALLOW_SECOND_AI=0`.

`fetch_url` refuses localhost, `192.168.*`, `169.254.*` and `.local` addresses, so the model
cannot use it to probe your own network.

### Sources, images and pictures

- **`wikipedia_search`** — encyclopedic facts, with the article link
- **`youtube_search`** — videos and tutorials (title, channel, length, link)
- **`image_search`** — real photographs from Wikimedia Commons with credit
- **`generate_image`** — an AI-made picture from a text description (pollinations.ai, free, no key)
- **`fetch_url`** — read a page so a source can be named
- **`ask_other_ai`** — a second model's opinion through OpenRouter

The 3D schematic was removed in v0.9.0.

### Connectors

`jarvis/connectors.py` is the list of outside sources. Each one reports honestly whether it
works on this machine, so when you ask "is GitHub connected?" you get the truth instead of a
guess.

| Connector | State | What it needs |
|---|---|---|
| `files` | ready | reads text files in `JARVIS_FILES_DIR` (default `~/JarvisFiles`). Cannot escape that folder — `../` is refused. |
| `web` | ready | Tavily if `TAVILY_API_KEY` is set, otherwise DuckDuckGo |
| `github` | not connected | set `GITHUB_TOKEN` |
| `calendar` | not connected | set `JARVIS_ICS_URL` to a read-only calendar link |

Ask "what can you do?" and Jarvis answers from `capabilities()`, which is built from the real
tool registry — it cannot invent a skill it does not have. The **?** button in the web UI shows
the same thing: capability groups, connector states, and the four ways to talk to it.

### Power actions are off until you turn them on

`system_power` (shutdown / restart / sleep) needs **two** things:

1. `JARVIS_ALLOW_POWER=1` in `.env` — now the default in `.env.example`; set `0` to forbid it.
2. An explicit `confirm=true` in the tool call, which the prompt only permits after you have
   said yes in plain words.

On Windows the shutdown is scheduled `JARVIS_POWER_DELAY` seconds ahead (60 by default) and
tells you how to cancel: `shutdown /a`.

### Feelings, not just answers

`jarvis/feelings.py` reads each message before it is sent to the model and classifies it —
pain, illness, sadness, anxiety, frustration, tiredness, happiness, gratitude, confusion, or
neutral. Two things follow:

- **Care instructions** are added to that turn's prompt. Say "my leg is burning" and the model
  is told to acknowledge it first, ask at most one question, and not to diagnose or name
  medicines. Anything that reads as an emergency (chest pain, can't breathe, self-harm) is
  pushed towards a real human — emergency services 112, and Tele-MANAS 14416 in India.
- **An expression** comes back with the reply, and the web UI shows it: a coloured chip and
  the orb changes colour (amber for concern, red for urgent, green for happy).

It is a keyword model, not a diagnosis. It costs nothing and adds no latency, and it will
occasionally misfire on sarcasm — the instructions it produces are always "be careful", never
"here is a treatment".

### Conversation history

Every exchange is written to `data/jarvis.db` as it happens, so nothing is lost when you close
the window. The browser keeps its session id in `localStorage`, so reloading the page — or
closing it and coming back tomorrow — restores the transcript and continues the same
conversation. **Reset** starts a fresh session; your notes and facts stay in **Memory**.

History replayed to the model is capped (`JARVIS_MAX_HISTORY` messages and
`JARVIS_MAX_HISTORY_CHARS` characters), so a long conversation costs a bounded number of tokens.
The full transcript stays in the database regardless — see `GET /api/history?session_id=...`.

### Efficiency

| Change | Why it matters |
|---|---|
| One pooled `requests.Session` (`jarvis/net.py`) with 2 retries | connection reuse instead of a TLS handshake per call; a 429 no longer fails the turn |
| TTL caches (`jarvis/cache.py`) — geocoding 24 h, weather 10 min, search 5 min | asking the same thing twice costs one API call |
| Tool schemas converted once per process (`llm.openai_tools`) | was rebuilt on every single turn |
| System prompt rebuilt only when a fact changes (`memory.revision`) | one fewer query per turn |
| History trimmed by characters as well as count (`JARVIS_MAX_HISTORY_CHARS`) | long sessions stop quietly inflating your token bill |
| Voice packages split out of `requirements.txt` | one missing wheel can no longer block the whole install |

## 3b. On your phone

The web UI is a PWA — it installs to your home screen like an app, with all the same
features (chat, voice, memory, photos, AI images, any language).

1. On the PC, set `JARVIS_HOST=0.0.0.0` in `.env` (or edit it) and restart Jarvis
2. The black window now prints `on your phone (same Wi-Fi): http://192.168.x.x:8000`
3. On the phone, open that address in Chrome
4. Menu (⋮) → **Add to Home screen** → it appears with the Jarvis icon, full screen, no browser bar

Notes: the phone and the PC must be on the same Wi-Fi; the PC has to be on (the phone is a
remote screen, not the server). Voice works in Chrome on Android; iPhone Safari has no
speech recognition, so typing works there.

### Built-in facts

`SEED_FACTS` in `jarvis/config.py` holds facts Jarvis is born knowing — itz_senkai47, Techno
Gamerz (with its gold TG logo), MrBeast. They are written into memory on first run and refresh
themselves when the text changes, so they show up in the Memory panel like any other fact.

## 4. Data sources — what data it actually uses

There is **no training dataset** here and nothing is fine-tuned. Jarvis is an orchestration layer:
the knowledge comes from the model you point it at, and the live facts come from free public APIs.
This is the complete list.

| What | Where it comes from | Key needed | Used by |
|---|---|---|---|
| Language understanding and answers | Your chosen LLM API — OpenRouter, OpenAI or Anthropic | Yes | every turn |
| Speech → text | OpenAI `whisper-1` | Yes (OpenAI) | mic button, voice loop, Telegram voice notes |
| Text → speech | OpenAI `tts-1` | Yes (OpenAI) | voice replies |
| Weather, current + up to 7-day forecast | Open-Meteo forecast API (`api.open-meteo.com`) | No | `get_weather` |
| City name → latitude/longitude | Open-Meteo geocoding API (`geocoding-api.open-meteo.com`) | No | `get_weather` |
| Live web results (titles, URLs, snippets) | Tavily API if `TAVILY_API_KEY` is set; otherwise DuckDuckGo HTML endpoint (`html.duckduckgo.com/html/`) | No, but Tavily key recommended | `web_search` |
| Your notes | Your own `data/jarvis.db`, `notes` table | No | `save_note`, `list_notes`, `search_notes`, `delete_note` |
| Facts about you | `data/jarvis.db`, `facts` table | No | `remember_fact`, `recall_facts`, `forget_fact` |
| Conversation history | `data/jarvis.db`, `messages` table | No | replayed as context each turn |
| Date, time, weekday | Your computer's clock | No | system prompt + `get_current_time` |

Two things to be clear about:

- **Your conversations leave your machine** — to the LLM provider (and to OpenAI for speech).
  Notes, facts and history stay in the local SQLite file and are only sent as context.
- **Weather data** is Open-Meteo, which is free for non-commercial use and needs no account.
  If you later ship this commercially, check their terms. Web search falls back to scraping
  DuckDuckGo's HTML page, which blocks datacenter and heavy automated traffic — so a free
  Tavily key is the reliable path (2,000 free searches/month at the time of writing; check
  their current plan). Both paths live in `tools.py` behind the same tool schema.

---

## 5. Every variable, explained

### 5.1 Settings in `.env` (change these)

| Variable | Default | What it does |
|---|---|---|
| `JARVIS_PROVIDER` | `openrouter` | Which model provider: `openrouter`, `openai` or `anthropic`. |
| `OPENROUTER_API_KEY` | — | OpenRouter key (`sk-or-v1-...`) from openrouter.ai/keys. Required when provider is `openrouter`. |
| `OPENAI_API_KEY` | — | OpenAI key. Required when provider is `openai`, and always required for voice (Whisper + TTS). |
| `ANTHROPIC_API_KEY` | — | Anthropic key. Required only when provider is `anthropic`. |
| `JARVIS_MODEL` | provider default | Model id. Blank = `openai/gpt-4o-mini` (OpenRouter), `gpt-4o-mini` (OpenAI), `claude-sonnet-4-20250514` (Anthropic). On OpenRouter you can put any id from openrouter.ai/models, including `:free` ones. |
| `JARVIS_USER_NAME` | blank | Your name, so Jarvis addresses you properly. |
| `JARVIS_TTS` | `1` | `1` speaks replies out loud, `0` text only (saves TTS cost). |
| `JARVIS_TTS_VOICE` | `alloy` | Voice for speech output (`alloy`, `echo`, `fable`, `onyx`, `nova`, `shimmer`). |
| `JARVIS_ALLOW_ACTIONS` | `1` | `0` blocks `open_app` / `open_url`, so the model can never touch your desktop. |
| `JARVIS_HOST` | `127.0.0.1` | Web server bind address. Keep it on localhost unless you know why. |
| `JARVIS_PORT` | `8000` | Web server port. |
| `JARVIS_OPEN_BROWSER` | `1` | `1` opens your browser at the server URL when `python -m jarvis.server` starts. Set `0` on a headless machine. |
| `JARVIS_ACCESS_CODE` | blank | If set, `jarvis` asks for this code before starting (3 tries). Blank = starts immediately. |
| `TELEGRAM_BOT_TOKEN` | blank | Token from @BotFather. Blank = Telegram front-end off. |
| `TAVILY_API_KEY` | blank | Optional. Free key from tavily.com; when set, `web_search` uses Tavily instead of DuckDuckGo scraping. |

### 5.2 Settings in `.env` that you rarely touch

| Variable | Default | What it does |
|---|---|---|
| `JARVIS_DATA_DIR` | `./data` | Where `jarvis.db` lives. Point it at a synced folder to back it up. |
| `JARVIS_MAX_HISTORY` | `20` | How many past messages are replayed to the model each turn. Higher = more context, more tokens. |
| `JARVIS_MAX_TOOL_ROUNDS` | `6` | Safety cap on model→tool→model loops per turn. |
| `JARVIS_STT_MODEL` | `whisper-1` | Speech-to-text model. |
| `JARVIS_TTS_MODEL` | `tts-1` | Text-to-speech model. |
| `OPENROUTER_BASE_URL` | `https://openrouter.ai/api/v1` | Only change this to point at another OpenAI-compatible endpoint (Groq, Together, a local server). |
| `JARVIS_PERSONA` | built-in | The personality paragraph at the top of the system prompt. Rewrite it to change Jarvis's tone. |

### 5.3 Variables inside the code

`config.py` — module-level constants mirroring the table above (`PROVIDER`, `MODEL`, `DB_PATH`,
`TTS_ENABLED`, `MAX_HISTORY`, `MAX_TOOL_ROUNDS`, `ALLOW_ACTIONS`, `SERVER_HOST`, `SERVER_PORT`,
`VERSION`), plus `check_config()`, which returns a list of problems instead of crashing.

`memory.py` — `Memory(path)`, one SQLite connection behind a lock (safe for the web server and
bot at once). Tables: `messages(id, session_id, role, content, created_at)`,
`notes(id, title, body, created_at)`, `facts(id, topic UNIQUE, detail, created_at)`.
`topic` is lowercased so "Favourite Tea" and "favourite tea" are the same fact.

`tools.py` — `ToolBox(memory)` with one method per tool, and `SCHEMAS`, the JSON list that tells
the model what exists. `ToolBox.run(name, args)` is the single entry point; it always returns a
JSON string, and turns a bad name, bad JSON or bad arguments into `{"error": ...}` rather than
raising — that way the model can read the error and correct itself.

`llm.py` — `Jarvis(memory)` with `.chat(text, session_id)`. `build_system_prompt()` assembles
persona + clock + stored facts. Two private paths: `_chat_openai` (function-calling format) and
`_chat_anthropic` (tool-use blocks); both respect `MAX_TOOL_ROUNDS`.

`voice.py` — `transcribe(path)`, `speak(text)` (returns wav bytes), and the desktop-only
`record_until_silence()` / `play_wav()`. In `record_until_silence` the tuning knobs are
`samplerate` (16000), `silence_seconds` (1.2 — how long a pause ends your turn), `max_seconds`
(20 — hard stop) and `threshold` (500 — mic loudness that counts as speech; raise it in a noisy room).

`server.py` — `app` (FastAPI), `get_jarvis()` (lazy single instance), `_tts()` (returns audio or
an error string, never breaks the text reply). Endpoints: `GET /`, `GET /api/health`,
`POST /api/chat {message, session_id}`, `POST /api/voice` (multipart `file` + `session_id`),
`POST /api/reset {session_id}`.

`web/index.html` — `sessionId` (random per page load, so each tab has its own history),
`recorder`/`chunks` (MediaRecorder state), `currentAudio` (so a new reply stops the old one).

`telegram_bot.py` — session id is `tg-<chat id>`, so each Telegram chat keeps its own memory.

---

## 6. Checks you can run

```bash
python tests/smoke.py     # offline: notes, facts, history, tool dispatch, safety refusals
python -m jarvis          # prints version + entry points
```

`tests/smoke.py` needs no API key. If it prints `all checks passed`, the storage and tool layer
are fine and any remaining problem is in the key, the model name or the network.

---

## 7. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `'jarvis' is not recognized as an internal or external command` | The command is not on PATH. Either `install.bat` was never run, or you are in a cmd window that was opened before it. Run `install.bat`, then open a **new** cmd. Still failing: add `%LOCALAPPDATA%\Jarvis` to your user Path by hand, or run `%LOCALAPPDATA%\Jarvis\jarvis.bat` directly. |
| Browser says "Cannot reach the Jarvis server" / "Failed to fetch" | You opened `jarvis/web/index.html` by double-clicking it (`file://`), so there is no server behind the page. Run `python -m jarvis.server` and open **http://127.0.0.1:8000** — never the .html file. |
| Page loads but every reply is "Network error" | The server terminal was closed or crashed. Restart `python -m jarvis.server`; if it prints a different port (e.g. 8001 because 8000 was busy), open that port. |
| `Not configured: OPENAI_API_KEY is missing` | `.env` is missing or the key line is empty. `cp .env.example .env` and fill it in. |
| `AuthenticationError` / `401` | Key is wrong, expired or has no credit. Check the provider dashboard. |
| `model_not_found` / 404 on the model | Your account has no access to that model name. Set `JARVIS_MODEL` to one it does have. |
| Reply arrives, no sound | `JARVIS_TTS=0`, or a TTS error printed in the server log. Browser autoplay can also block audio until you click the page once. |
| Mic does nothing | Browser blocked the mic — allow it in the address bar. For `voice_loop`, install `sounddevice` and check your OS mic permission. |
| `web_search` returns an error | DuckDuckGo refused the request as automated traffic (common on cloud IPs). Add a free `TAVILY_API_KEY` to `.env`. |
| OpenRouter replies are empty, or `429` | `:free` models are rate-limited and many are reasoning models that spend the token budget before writing an answer. Use a paid id like `openai/gpt-4o-mini`, or raise `max_tokens`. |
| `401` with an OpenRouter key | The key was revoked, or copied with a stray space. Re-copy from openrouter.ai/keys. |
| Weather says "could not find a place" | Geocoding needs a real city name; try "Pune, India". |

---

## 8. Safety notes

### The access code is a speed bump, not security

`JARVIS_ACCESS_CODE` makes `jarvis` ask for a code before anything starts. That stops someone
who picks up your unlocked laptop from launching it in one keystroke. It does **not** protect
the data: the code sits in `.env`, `data/jarvis.db` is unencrypted, and anyone who can run
`python -m jarvis.server` from this folder skips the prompt. If you want real protection, use
full-disk encryption and an OS account password.

- `open_app` and `open_url` run things on your machine. They refuse names with shell
  metacharacters and never use a shell, but a model can still open the wrong thing —
  set `JARVIS_ALLOW_ACTIONS=0` if that bothers you.
- The server binds to `127.0.0.1` on purpose. It has no login; do not expose it to the internet
  as-is. If you want it on your phone, put it behind a tunnel with auth (e.g. Tailscale).
- `.env` holds your keys. `.gitignore` already excludes it — keep it that way.
