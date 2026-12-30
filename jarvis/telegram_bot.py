"""Telegram front-end:  python -m jarvis.telegram_bot

Needs TELEGRAM_BOT_TOKEN in .env (talk to @BotFather to get one).
Text and voice messages both work; replies come back as voice when possible.
"""
from __future__ import annotations

import asyncio
import io
import sys
import tempfile
from pathlib import Path

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from . import config, voice
from .llm import ConfigError, Jarvis

_jarvis: Jarvis | None = None


def jarvis() -> Jarvis:
    global _jarvis
    if _jarvis is None:
        _jarvis = Jarvis()
    return _jarvis


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        f"{config.APP_NAME} {config.VERSION} online. Text me or send a voice note."
    )


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    session = f"tg-{update.effective_chat.id}"
    removed = jarvis().memory.clear_session(session)
    await update.message.reply_text(f"Cleared {removed} messages from this chat.")


async def _reply(update: Update, text: str, with_voice: bool) -> None:
    chat_id = update.effective_chat.id
    await context_typing(update)
    reply = await asyncio.to_thread(jarvis().chat, text, f"tg-{chat_id}")
    await update.message.reply_text(reply)
    if with_voice and config.TTS_ENABLED:
        try:
            audio = await asyncio.to_thread(voice.speak, reply)
            await update.message.reply_voice(voice=io.BytesIO(audio))
        except Exception as exc:  # voice is a bonus; the text already went out
            await update.message.reply_text(f"(voice reply failed: {type(exc).__name__}: {exc})")


async def context_typing(update: Update) -> None:
    try:
        await update.effective_chat.send_action(ChatAction.TYPING)
    except Exception:
        pass


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _reply(update, update.message.text or "", with_voice=False)


async def on_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.message
    tg_file = await (msg.voice or msg.audio).get_file()
    tmp = Path(tempfile.gettempdir()) / f"tg_{msg.message_id}.ogg"
    await tg_file.download_to_drive(custom_path=str(tmp))
    try:
        said = await asyncio.to_thread(voice.transcribe, tmp)
    except Exception as exc:
        await msg.reply_text(f"Transcription failed: {type(exc).__name__}: {exc}")
        return
    if not said:
        await msg.reply_text("I could not make out any words in that voice note.")
        return
    await msg.reply_text(f"heard: {said}")
    await _reply(update, said, with_voice=True)


def main() -> int:
    if not config.TELEGRAM_TOKEN:
        print("TELEGRAM_BOT_TOKEN is missing in .env", file=sys.stderr)
        return 2
    try:
        jarvis()
    except ConfigError as exc:
        print(f"Not configured: {exc}", file=sys.stderr)
        return 2
    app = Application.builder().token(config.TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, on_voice))
    print(f"{config.APP_NAME} Telegram bot polling. Ctrl+C to stop.")
    app.run_polling()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
