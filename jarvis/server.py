"""Web UI + JSON API:  python -m jarvis.server   then open http://127.0.0.1:8000"""
from __future__ import annotations

import asyncio
import base64
import sys
import tempfile
import traceback
from pathlib import Path

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse, JSONResponse

from . import config, parts, voice
from .llm import ConfigError, Jarvis
from .memory import Memory

WEB_DIR = config.ASSET_DIR / "web"

app = FastAPI(title=f"{config.APP_NAME} {config.VERSION}")
_jarvis: Jarvis | None = None
_memory: Memory | None = None
_start_error: str | None = None


def get_jarvis() -> Jarvis:
    global _jarvis, _start_error
    if _jarvis is None:
        try:
            _jarvis = Jarvis()
            _start_error = None
        except ConfigError as exc:
            _start_error = str(exc)
            raise
    return _jarvis


def get_memory() -> Memory:
    """Read-only access to stored memory, independent of the model config."""
    global _memory
    if _memory is None:
        _memory = Memory()
    return _memory


def _tts(text: str) -> tuple[str | None, str | None]:
    if not config.TTS_ENABLED:
        return None, None
    try:
        return base64.b64encode(voice.speak(text)).decode("ascii"), None
    except Exception as exc:  # key missing / quota / network: say so, keep text
        return None, f"{type(exc).__name__}: {exc}"


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/api/health")
def health() -> dict:
    return {
        "app": config.APP_NAME,
        "version": config.VERSION,
        "provider": config.PROVIDER,
        "model": config.MODEL,
        "tts": config.TTS_ENABLED and bool(config.OPENAI_API_KEY),
        "configured": _start_error is None and config.check_config() == [],
        "config_error": _start_error or " ".join(config.check_config()) or None,
    }


@app.get("/api/history")
def history(session_id: str = "web", limit: int = 40) -> JSONResponse:
    """The stored conversation for this session, oldest first."""
    try:
        rows = get_memory().history(session_id, limit=max(1, min(int(limit), 200)))
        return JSONResponse({"session_id": session_id, "messages": rows})
    except Exception as exc:
        traceback.print_exc()
        return JSONResponse({"error": f"{type(exc).__name__}: {exc}"}, status_code=500)


@app.get("/api/parts")
def parts_state() -> JSONResponse:
    return JSONResponse(parts.STATE.state())


@app.post("/api/parts")
async def parts_command(payload: dict) -> JSONResponse:
    command = (payload or {}).get("command", "")
    result = parts.STATE.command(command)
    if result.get("done") == "built":
        # show a reference next to the schematic, but never hold the reply for it
        try:
            from .tools import ToolBox

            box = ToolBox(get_memory())
            # "car" alone matches trains on Commons; ask for the thing properly
            query = {"car": "automobile car", "sports car": "sports car",
                     "apartment building": "apartment building"}.get(
                result.get("label", "car"), result.get("label", "car"))
            await asyncio.wait_for(
                asyncio.to_thread(box.image_search, query, 2), timeout=4
            )
            result["images"] = box.last_images
        except Exception as exc:                      # references are a bonus
            result["images_error"] = f"{type(exc).__name__}"
    return JSONResponse(result)


@app.get("/api/capabilities")
def capabilities() -> JSONResponse:
    try:
        from .tools import ToolBox

        return JSONResponse(ToolBox(get_memory()).capabilities())
    except Exception as exc:
        traceback.print_exc()
        return JSONResponse({"error": f"{type(exc).__name__}: {exc}"}, status_code=500)


@app.get("/api/memory")
def memory_dump() -> JSONResponse:
    try:
        store = get_memory()
        return JSONResponse(
            {
                "facts": store.recall(limit=100),
                "notes": store.list_notes(limit=100),
            }
        )
    except Exception as exc:
        traceback.print_exc()
        return JSONResponse({"error": f"{type(exc).__name__}: {exc}"}, status_code=500)


@app.get("/api/stats")
def stats() -> JSONResponse:
    try:
        return JSONResponse(get_memory().stats())
    except Exception as exc:
        traceback.print_exc()
        return JSONResponse({"error": f"{type(exc).__name__}: {exc}"}, status_code=500)


@app.post("/api/chat")
async def chat(payload: dict) -> JSONResponse:
    message = (payload.get("message") or "").strip()
    session_id = (payload.get("session_id") or "web").strip() or "web"
    if not message:
        return JSONResponse({"error": "empty message"}, status_code=400)
    try:
        reply = get_jarvis().chat(message, session_id=session_id)
    except ConfigError as exc:
        return JSONResponse({"error": str(exc)}, status_code=503)
    except Exception as exc:
        traceback.print_exc()
        return JSONResponse(
            {"error": f"{type(exc).__name__}: {exc}"}, status_code=502
        )
    audio, audio_error = _tts(reply)
    return JSONResponse(
        {
            "reply": reply,
            "audio": audio,
            "audio_error": audio_error,
            "session_id": session_id,
            "mood": getattr(get_jarvis(), "last_mood", None).as_dict()
            if getattr(get_jarvis(), "last_mood", None)
            else None,
            "images": getattr(get_jarvis().toolbox, "last_images", []) or [],
        }
    )


@app.post("/api/voice")
async def voice_turn(
    file: UploadFile = File(...), session_id: str = Form("web")
) -> JSONResponse:
    suffix = Path(file.filename or "clip.webm").suffix or ".webm"
    tmp = Path(tempfile.gettempdir()) / f"jarvis_upload{suffix}"
    tmp.write_bytes(await file.read())
    try:
        said = voice.transcribe(tmp)
    except Exception as exc:
        traceback.print_exc()
        return JSONResponse(
            {"error": f"transcription failed: {type(exc).__name__}: {exc}"}, status_code=502
        )
    if not said:
        return JSONResponse({"error": "I could not hear any words in that clip."}, status_code=422)
    try:
        reply = get_jarvis().chat(said, session_id=session_id or "web")
    except ConfigError as exc:
        return JSONResponse({"error": str(exc)}, status_code=503)
    except Exception as exc:
        traceback.print_exc()
        return JSONResponse({"error": f"{type(exc).__name__}: {exc}"}, status_code=502)
    audio, audio_error = _tts(reply)
    mood = getattr(get_jarvis(), "last_mood", None)
    return JSONResponse(
        {
            "transcript": said,
            "reply": reply,
            "audio": audio,
            "audio_error": audio_error,
            "mood": mood.as_dict() if mood else None,
            "images": getattr(get_jarvis().toolbox, "last_images", []) or [],
        }
    )


@app.post("/api/reset")
async def reset(payload: dict) -> dict:
    session_id = (payload.get("session_id") or "web").strip() or "web"
    try:
        removed = get_jarvis().memory.clear_session(session_id)
    except ConfigError as exc:
        return {"error": str(exc), "removed": 0}
    return {"cleared": True, "removed": removed}


def main() -> int:
    import socket
    import threading
    import webbrowser

    import uvicorn

    host = "127.0.0.1" if config.SERVER_HOST in ("0.0.0.0", "::", "") else config.SERVER_HOST
    url = f"http://{host}:{config.SERVER_PORT}"

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((host, config.SERVER_PORT))
        except OSError:
            print(f"Port {config.SERVER_PORT} is already in use.", file=sys.stderr)
            print(f"  If {config.APP_NAME} is already running, just open: {url}",
                  file=sys.stderr)
            print("  Otherwise pick another port: put JARVIS_PORT=8001 in .env",
                  file=sys.stderr)
            return 2

    print(f"{config.APP_NAME} {config.VERSION} server")
    print(f"  open this in your browser:  {url}")
    print("  (do not double-click jarvis/web/index.html - the page needs this server)")
    print("  Ctrl+C here to stop it.\n")
    if config.OPEN_BROWSER:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=config.SERVER_HOST, port=config.SERVER_PORT, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
