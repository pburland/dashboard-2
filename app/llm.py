"""Anthropic API access for the weekly report narrative and Pat-GPT.

The model is ANTHROPIC_MODEL if set; otherwise the newest Sonnet model the
API key can use, looked up once from the models list.
"""
from __future__ import annotations

import threading

from app.config import MissingConfig, load_settings

_MODEL: dict = {}
_LOCK = threading.Lock()


def client():
    import anthropic
    key = load_settings().anthropic_api_key
    if not key:
        raise MissingConfig("ANTHROPIC_API_KEY")
    # Replies stream, so a long answer never hits an HTTP timeout; this only caps a stalled call.
    return anthropic.Anthropic(api_key=key, timeout=300, max_retries=2)


CHAT_MODEL = "claude-opus-5-6"       # the chat: Anthropic's current Opus (smartest at this speed)
CHAT_EFFORT = "medium"               # thinking depth for the chat; "high" is slower and deeper


# The models the Coach tab's picker offers (id -> label).
CHAT_MODELS = {"claude-opus-5-6": "Opus 5.6 · smartest",
               "claude-sonnet-5-6": "Sonnet 5.6 · faster",
               "claude-haiku-5-5": "Haiku 5.5 · fastest"}


def chat_model(choice: str | None = None) -> str:
    """PatGPT's model: the picker's choice if it's one we offer, else ANTHROPIC_CHAT_MODEL, else CHAT_MODEL."""
    import os
    if choice in CHAT_MODELS:
        return choice
    return (os.environ.get("ANTHROPIC_CHAT_MODEL") or "").strip() or CHAT_MODEL


def converse(client, **kw):
    """One model call for the chat. Streams (no timeout on long replies), asks for
    the server-side fallback if a safety check declines, and falls back to a plain
    call for clients without streaming (tests)."""
    beta = getattr(client, "beta", None)
    if beta is None or not hasattr(beta.messages, "stream"):
        return client.messages.create(**kw)
    kw.setdefault("max_tokens", 16000)
    with beta.messages.stream(betas=["server-side-fallback-2026-07-01"], fallbacks="default",
                              output_config={"effort": CHAT_EFFORT}, **kw) as s:
        return s.get_final_message()


def model() -> str:
    configured = load_settings().anthropic_model
    if configured:
        return configured
    with _LOCK:
        if "id" not in _MODEL:
            ids = [m.id for m in client().models.list(limit=50)]       # newest first
            _MODEL["id"] = next((i for i in ids if "sonnet" in i), ids[0])
        return _MODEL["id"]


def text_of(message) -> str:
    return "".join(b.text for b in message.content if getattr(b, "type", "") == "text").strip()


def check() -> dict:
    return {"ok": True, "model": model()}
