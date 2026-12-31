"""The brain: one `Jarvis` object that talks to the model and runs tools.

Two things are cached because they are rebuilt on every turn otherwise:
the tool schemas (converted once per process) and the system prompt
(rebuilt only when stored facts change).
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from . import config, feelings
from .memory import Memory
from .tools import SCHEMAS, ToolBox


class ConfigError(RuntimeError):
    """Raised when the provider or key is missing."""


# --- tool schemas, converted once -----------------------------------------
_openai_tools: list[dict[str, Any]] | None = None
_anthropic_tools: list[dict[str, Any]] | None = None


def openai_tools() -> list[dict[str, Any]]:
    global _openai_tools
    if _openai_tools is None:
        _openai_tools = [{"type": "function", "function": s} for s in SCHEMAS]
    return _openai_tools


def anthropic_tools() -> list[dict[str, Any]]:
    global _anthropic_tools
    if _anthropic_tools is None:
        _anthropic_tools = [
            {"name": s["name"], "description": s["description"], "input_schema": s["parameters"]}
            for s in SCHEMAS
        ]
    return _anthropic_tools


# --- prompt ---------------------------------------------------------------
def build_system_prompt(toolbox: ToolBox) -> str:
    now = datetime.now().astimezone()
    facts = toolbox.memory.recall(limit=40)
    fact_block = "\n".join(f"- {f['topic']}: {f['detail']}" for f in facts) or "- (nothing stored yet)"
    user_line = f"The user's name is {config.USER_NAME}." if config.USER_NAME else ""
    return (
        f"{config.PERSONA}\n\n"
        f"Right now it is {now.strftime('%A, %d %B %Y, %H:%M %Z')} for the user. "
        f"{user_line}\n\n"
        f"Long-term memory about the user:\n{fact_block}\n\n"
        "Use remember_fact whenever the user tells you something durable about themselves, "
        "and save_note for anything they ask you to note down. "
        "You can also act on this computer: open apps and URLs, check its status, change volume "
        "or brightness, lock the screen, take a screenshot, and shut down or restart it. "
        "Before any power action, say what you are about to do and wait for a clear yes; "
        "only then call system_power with confirm=true. "
        "If a tool returns an error, tell the user what failed in one line instead of pretending."
    )


# --- history --------------------------------------------------------------
def trim_history(
    history: list[dict[str, str]],
    max_messages: int | None = None,
    max_chars: int | None = None,
) -> list[dict[str, str]]:
    """Keep the newest messages that fit both the count and character budget."""
    max_messages = max_messages or config.MAX_HISTORY
    max_chars = max_chars or config.MAX_HISTORY_CHARS
    recent = history[-max_messages:] if max_messages > 0 else list(history)
    kept: list[dict[str, str]] = []
    total = 0
    for message in reversed(recent):
        total += len(message.get("content") or "")
        if kept and total > max_chars:
            break
        kept.append(message)
    kept.reverse()
    return kept


class Jarvis:
    """Holds one provider client, one tool box and one memory store."""

    def __init__(self, memory: Memory | None = None) -> None:
        problems = config.check_config()
        if problems:
            raise ConfigError(" ".join(problems))
        self.memory = memory or Memory()
        if config.SEED_FACTS:
            self.memory.seed_facts(config.SEED_FACTS)
        self.toolbox = ToolBox(self.memory)
        self.provider = config.PROVIDER
        self._client = self._make_client()
        self._prompt_cache: tuple[int, str] | None = None
        self.last_mood = feelings.Mood()

    # --- setup -----------------------------------------------------------
    def _make_client(self):
        if self.provider == "openai":
            from openai import OpenAI

            return OpenAI(api_key=config.OPENAI_API_KEY)
        if self.provider == "openrouter":
            from openai import OpenAI

            return OpenAI(
                api_key=config.OPENROUTER_API_KEY,
                base_url=config.OPENROUTER_BASE_URL,
                default_headers={"HTTP-Referer": "http://localhost", "X-Title": config.APP_NAME},
            )
        if self.provider == "ollama":
            from openai import OpenAI

            # Ollama speaks the OpenAI API; any non-empty key is accepted locally
            return OpenAI(api_key="ollama", base_url=config.OLLAMA_BASE_URL)
        if self.provider == "anthropic":
            from anthropic import Anthropic

            return Anthropic(api_key=config.ANTHROPIC_API_KEY)
        raise ConfigError(f"unknown provider {self.provider!r}")

    def system_prompt(self, mood: "feelings.Mood | None" = None) -> str:
        """The cached base prompt, plus care instructions for this turn's mood."""
        revision = self.memory.revision
        if self._prompt_cache is not None and self._prompt_cache[0] == revision:
            base = self._prompt_cache[1]
        else:
            base = build_system_prompt(self.toolbox)
            self._prompt_cache = (revision, base)
        if mood is not None and mood.guidance:
            return f"{base}\n\nHow to answer this particular message: {mood.guidance}"
        return base

    # --- public ----------------------------------------------------------
    def chat(self, text: str, session_id: str = "default") -> str:
        text = (text or "").strip()
        if not text:
            return "Say something and I'll answer."
        self.toolbox.last_images = []
        mood = feelings.detect(text)
        self.last_mood = mood
        history = trim_history(self.memory.history(session_id, limit=config.MAX_HISTORY))
        system = self.system_prompt(mood)
        if self.provider in ("openai", "openrouter", "ollama"):
            reply = self._chat_openai(system, history, text)
        else:
            reply = self._chat_anthropic(system, history, text)
        self.memory.add_message(session_id, "user", text)
        self.memory.add_message(session_id, "assistant", reply)
        return reply

    # --- OpenAI / OpenRouter ---------------------------------------------
    def _chat_openai(self, system: str, history: list[dict], text: str) -> str:
        messages: list[dict[str, Any]] = [{"role": "system", "content": system}]
        messages += [{"role": h["role"], "content": h["content"]} for h in history]
        messages.append({"role": "user", "content": text})

        for _ in range(config.MAX_TOOL_ROUNDS):
            response = self._client.chat.completions.create(
                model=config.MODEL,
                messages=messages,
                tools=openai_tools(),
                tool_choice="auto",
                temperature=0.4,
            )
            message = response.choices[0].message
            if not message.tool_calls:
                return (message.content or "").strip() or "(no reply)"
            messages.append(
                {
                    "role": "assistant",
                    "content": message.content,
                    "tool_calls": [
                        {
                            "id": call.id,
                            "type": "function",
                            "function": {
                                "name": call.function.name,
                                "arguments": call.function.arguments or "{}",
                            },
                        }
                        for call in message.tool_calls
                    ],
                }
            )
            for call in message.tool_calls:
                result = self.toolbox.run(call.function.name, call.function.arguments)
                messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
        return "I kept looping on tools without settling. Try asking that in a simpler way."

    # --- Anthropic --------------------------------------------------------
    def _chat_anthropic(self, system: str, history: list[dict], text: str) -> str:
        messages: list[dict[str, Any]] = []
        for message in history:
            role = "user" if message["role"] == "user" else "assistant"
            if messages and messages[-1]["role"] == role:
                messages[-1]["content"] += "\n\n" + message["content"]
            else:
                messages.append({"role": role, "content": message["content"]})
        if messages and messages[-1]["role"] == "user":
            messages[-1]["content"] += "\n\n" + text
        else:
            messages.append({"role": "user", "content": text})

        for _ in range(config.MAX_TOOL_ROUNDS):
            response = self._client.messages.create(
                model=config.MODEL,
                max_tokens=1024,
                system=system,
                messages=messages,
                tools=anthropic_tools(),
            )
            text_parts = [b.text for b in response.content if getattr(b, "type", "") == "text"]
            tool_uses = [b for b in response.content if getattr(b, "type", "") == "tool_use"]
            if not tool_uses:
                return ("".join(text_parts)).strip() or "(no reply)"
            messages.append({"role": "assistant", "content": response.content})
            results = []
            for use in tool_uses:
                output = self.toolbox.run(use.name, json.dumps(use.input or {}))
                results.append({"type": "tool_result", "tool_use_id": use.id, "content": output})
            messages.append({"role": "user", "content": results})
        return "I kept looping on tools without settling. Try asking that in a simpler way."
