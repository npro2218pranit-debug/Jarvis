"""Speech in and out. Uses the OpenAI audio endpoints (STT + TTS)."""
from __future__ import annotations

import io
import wave
from pathlib import Path

from . import config


def _client():
    from openai import OpenAI

    if not config.OPENAI_API_KEY:
        raise RuntimeError(
            "Voice needs OPENAI_API_KEY even when chat runs through Anthropic or OpenRouter."
        )
    return OpenAI(api_key=config.OPENAI_API_KEY)


def transcribe(path: str | Path) -> str:
    """Audio file -> text."""
    client = _client()
    with open(path, "rb") as fh:
        resp = client.audio.transcriptions.create(model=config.STT_MODEL, file=fh)
    return (getattr(resp, "text", "") or "").strip()


def speak(text: str, out_path: str | Path | None = None) -> bytes:
    """Text -> wav bytes (and optionally written to out_path)."""
    client = _client()
    resp = client.audio.speech.create(
        model=config.TTS_MODEL,
        voice=config.TTS_VOICE,
        input=text[:4000],
        response_format="wav",
    )
    audio = getattr(resp, "content", None) or resp.read()
    if out_path:
        Path(out_path).write_bytes(audio)
    return audio


# --- microphone loop helpers (desktop only) --------------------------------
def record_until_silence(
    samplerate: int = 16000,
    silence_seconds: float = 1.2,
    max_seconds: float = 20.0,
    threshold: float = 500.0,
) -> bytes:
    """Record from the default mic until the user stops talking. Returns raw PCM16."""
    import numpy as np
    import sounddevice as sd

    block = 1024
    frames: list[bytes] = []
    silent_blocks = 0
    started = False
    silence_limit = int(silence_seconds * samplerate / block)
    max_blocks = int(max_seconds * samplerate / block)

    with sd.RawInputStream(
        samplerate=samplerate, blocksize=block, dtype="int16", channels=1
    ) as stream:
        for _ in range(max_blocks):
            data, _overflow = stream.read(block)
            samples = np.frombuffer(data, dtype=np.int16)
            loud = float(np.abs(samples).mean()) if samples.size else 0.0
            if loud > threshold:
                started = True
                silent_blocks = 0
            elif started:
                silent_blocks += 1
            if started:
                frames.append(bytes(data))
            if started and silent_blocks > silence_limit:
                break
    return b"".join(frames)


def pcm_to_wav(pcm: bytes, path: str | Path, samplerate: int = 16000) -> Path:
    path = Path(path)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(samplerate)
        wf.writeframes(pcm)
    return path


def play_wav(audio: bytes) -> None:
    """Play wav bytes through the default speaker."""
    import sounddevice as sd
    import soundfile as sf

    data, samplerate = sf.read(io.BytesIO(audio), dtype="float32")
    sd.play(data, samplerate)
    sd.wait()
