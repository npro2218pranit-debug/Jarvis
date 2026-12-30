"""Hands-free voice loop:  python -m jarvis.voice_loop

Speak, it answers out loud. You can also just type.
Needs a microphone and a speaker on the machine running it (your laptop, not a remote server).
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from . import config, voice
from .llm import ConfigError, Jarvis


def main() -> int:
    print(f"{config.APP_NAME} {config.VERSION} voice mode.")
    print("Press Enter to talk, or type a message and press Enter. /quit to exit.\n")
    try:
        jarvis = Jarvis()
    except ConfigError as exc:
        print(f"Not configured: {exc}", file=sys.stderr)
        return 2

    tmp = Path(tempfile.gettempdir())
    session = "voice"
    try:
        while True:
            try:
                typed = input("[Enter = talk] you > ").strip()
            except EOFError:
                print()
                return 0
            if typed in ("/quit", "/exit"):
                return 0
            if typed == "/reset":
                jarvis.memory.clear_session(session)
                print("(session cleared)\n")
                continue

            if typed:
                said = typed
            else:
                print("listening... (speak now)")
                pcm = voice.record_until_silence()
                if len(pcm) < 8000:            # under ~0.25 s of audio: nothing said
                    print("(heard nothing)\n")
                    continue
                wav = voice.pcm_to_wav(pcm, tmp / "jarvis_in.wav")
                said = voice.transcribe(wav)
                if not said:
                    print("(could not transcribe that)\n")
                    continue
                print(f"heard > {said}")

            reply = jarvis.chat(said, session_id=session)
            print(f"jarvis> {reply}\n")
            if config.TTS_ENABLED:
                voice.play_wav(voice.speak(reply))
    except KeyboardInterrupt:
        print("\nbye")
        return 0
    except Exception as exc:              # mic/permission/API errors must be visible
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
