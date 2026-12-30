"""Always-listening voice agent.

    jarvis voice-agent            wake word ("jarvis") required
    jarvis voice-agent --always   answer anything it hears

It listens, transcribes, and if the wake word is present it answers out loud,
then goes back to listening. Ctrl+C stops it. Every I/O call is injectable so
the loop can be tested without a microphone.
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path
from typing import Callable

from . import config, voice
from .llm import ConfigError, Jarvis

Capture = Callable[[], str | None]
Say = Callable[[str], None]


def _capture_from_mic(tmp: Path) -> str | None:
    """Record one utterance and transcribe it. None = nothing usable."""
    pcm = voice.record_until_silence(max_seconds=12.0)
    if len(pcm) < 8000:                      # under ~0.25 s of audio
        return None
    wav = voice.pcm_to_wav(pcm, tmp / "agent_in.wav")
    text = voice.transcribe(wav)
    return text.strip() or None


def _say_out_loud(text: str) -> None:
    print(f"jarvis> {text}")
    if config.TTS_ENABLED:
        voice.play_wav(voice.speak(text))


def strip_wake_word(text: str, wake: str) -> str:
    """Remove the wake word (and anything before it) from the utterance."""
    lowered = text.lower()
    index = lowered.find(wake)
    if index == -1:
        return ""
    return text[index + len(wake):].lstrip(" ,.!?-")


def run(
    jarvis: Jarvis,
    *,
    wake: str = "jarvis",
    require_wake: bool = True,
    turns: int | None = None,
    session: str = "voice-agent",
    capture: Capture | None = None,
    say: Say | None = None,
    log: Callable[[str], None] = print,
) -> dict[str, int]:
    """The loop. Returns counters so callers (and tests) can check behaviour."""
    if capture is None:
        tmp = Path(tempfile.gettempdir())
        capture = lambda: _capture_from_mic(tmp)          # noqa: E731
    say = say or _say_out_loud

    stats = {"listened": 0, "ignored": 0, "answered": 0}
    try:
        while turns is None or stats["listened"] < turns:
            log("listening..." if not require_wake else f'listening... (say "{wake} ...")')
            heard = capture()
            stats["listened"] += 1
            if not heard:
                log("(heard nothing)")
                continue
            log(f"heard: {heard}")
            text = heard
            if require_wake:
                text = strip_wake_word(heard, wake)
                if not text:
                    stats["ignored"] += 1
                    log("(ignored - no wake word)")
                    continue
            reply = jarvis.chat(text, session_id=session)
            say(reply)
            stats["answered"] += 1
    except KeyboardInterrupt:
        log("\nstopped")
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="jarvis voice-agent",
        description="Always-listening voice agent. Ctrl+C to stop.",
    )
    parser.add_argument("--always", action="store_true",
                        help="answer everything, no wake word needed")
    parser.add_argument("--wake", default=config.WAKE_WORD, help="wake word to listen for")
    parser.add_argument("--session", default="voice-agent", help="memory session name")
    args = parser.parse_args(argv)

    print(f"{config.APP_NAME} {config.VERSION} — voice agent")
    print(f"  wake word: {'(none)' if args.always else args.wake}")
    print("  Ctrl+C to stop.\n")
    try:
        jarvis = Jarvis()
    except ConfigError as exc:
        print(f"Not configured: {exc}", file=sys.stderr)
        return 2
    if not config.TTS_ENABLED:
        print("(JARVIS_TTS=0 - replies will be printed, not spoken)\n")

    try:
        stats = run(
            jarvis,
            wake=args.wake,
            require_wake=not args.always,
            session=args.session,
        )
    except Exception as exc:                 # mic permission, API error: say it
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(f"\nlistened {stats['listened']}, answered {stats['answered']}, "
          f"ignored {stats['ignored']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
