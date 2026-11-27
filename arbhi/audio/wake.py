"""Wake-word and interruption detection."""

from __future__ import annotations

import logging
import re

logger = logging.getLogger("arbhi.audio.wake")

WAKE_PHRASES = (
    "wake up boss here",
    "wake up boss hear",
    "wake up boss",
    "wakeup boss",
    "wake up arbhi",
    "wakeup arbhi",
    "hey arbhi",
    "hello arbhi",
    "arbhi wake up",
    "boss wake up",
)

INTERRUPT_KEYWORDS = ("stop", "shut up", "quiet", "cancel", "halt", "pause")


def is_wake_word_detected(user_text: str) -> bool:
    """Match explicit wake phrases (avoids loose multi-word false positives)."""
    text = re.sub(r"[^\w\s]", "", user_text.lower()).strip()
    if not text:
        return False
    return any(phrase in text for phrase in WAKE_PHRASES)


def is_interruption_word(user_text: str) -> bool:
    """Return True if the user issued an explicit stop/interrupt command."""
    text = re.sub(r"[^\w\s]", "", user_text.lower()).strip()
    return any(re.search(rf"\b{re.escape(kw)}\b", text) for kw in INTERRUPT_KEYWORDS)
