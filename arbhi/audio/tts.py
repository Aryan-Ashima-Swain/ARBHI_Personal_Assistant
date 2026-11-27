"""Multilingual TTS engine (Kokoro EN + Edge-TTS Indic) with Unicode-safe cleaning and sentence chunking."""

from __future__ import annotations

import asyncio
import logging
import os
import re
import tempfile
import threading
import time
from pathlib import Path

import sounddevice as sd

logger = logging.getLogger("arbhi.audio.tts")

INDIAN_VOICES: dict[str, str] = {
    "hi": "hi-IN-MadhurNeural",
    "ta": "ta-IN-ValluvarNeural",
    "te": "te-IN-MohanNeural",
    "bn": "bn-IN-BashkarNeural",
    "mr": "mr-IN-AarohiNeural",
    "gu": "gu-IN-NiranjanNeural",
    "kn": "kn-IN-GaganNeural",
    "ml": "ml-IN-MidhunNeural",
    "pa": "pa-IN-GurpreetNeural",
    "en": "en-IN-NeerjaNeural",
}

# Unicode script blocks for Indian languages
_SCRIPT_RANGES: list[tuple[str, int, int]] = [
    ("hi", 0x0900, 0x097F),  # Devanagari (Hindi / Marathi)
    ("bn", 0x0980, 0x09FF),  # Bengali
    ("pa", 0x0A00, 0x0A7F),  # Gurmukhi (Punjabi)
    ("gu", 0x0A80, 0x0AFF),  # Gujarati
    ("ta", 0x0B80, 0x0BFF),  # Tamil
    ("te", 0x0C00, 0x0C7F),  # Telugu
    ("kn", 0x0C80, 0x0CFF),  # Kannada
    ("ml", 0x0D00, 0x0D7F),  # Malayalam
]

_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002700-\U000027BF"
    "\U0000FE00-\U0000FE0F"
    "\U0001F1E0-\U0001F1FF"
    "]+",
    flags=re.UNICODE,
)


def clean_text_for_speech(text: str) -> str:
    """Strip markdown and emojis while preserving all Unicode letters, vowel signs, and symbols like ° and %."""
    cleaned = re.sub(r"[*_#`~]+", "", text)
    cleaned = _EMOJI_RE.sub("", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def detect_script_lang(text: str) -> str:
    """Detect Indian language code from Unicode script, defaulting to 'en'."""
    counts: dict[str, int] = {}
    for ch in text:
        cp = ord(ch)
        for lang, start, end in _SCRIPT_RANGES:
            if start <= cp <= end:
                counts[lang] = counts.get(lang, 0) + 1
                break
    if not counts:
        return "en"
    return max(counts, key=counts.__getitem__)


def split_sentences(text: str) -> list[str]:
    """Split text into speakable sentence chunks (handles English '.' and Devanagari '।')."""
    parts = re.split(r"(?<=[.!?।])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


class TTSEngine:
    """Manages Kokoro ONNX (English) and Edge-TTS (Indic/fallback) playback."""

    def __init__(self, kokoro_model_path: Path, kokoro_voices_path: Path):
        self.is_speaking = False
        self.interrupt_flag = False
        self._kokoro = None
        self._load_kokoro(kokoro_model_path, kokoro_voices_path)

    def _load_kokoro(self, model_path: Path, voices_path: Path) -> None:
        if not (model_path.exists() and voices_path.exists()):
            logger.info("Kokoro model files not found; will use Edge-TTS/pyttsx3.")
            return
        try:
            from kokoro_onnx import Kokoro

            self._kokoro = Kokoro(str(model_path), str(voices_path))
            logger.info("Kokoro ONNX voice engine loaded.")
        except Exception as exc:
            logger.warning("Kokoro ONNX failed to load: %s", exc)
            self._kokoro = None

    def stop(self) -> None:
        self.interrupt_flag = True
        try:
            sd.stop()
        except Exception:
            pass
        try:
            import pygame

            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
        except Exception:
            pass
        self.is_speaking = False

    def _speak_kokoro_blocking(self, text: str) -> None:
        assert self._kokoro is not None
        audio_data, sample_rate = self._kokoro.create(text, voice="af_bella", speed=1.0, lang="en-us")
        if self.interrupt_flag:
            return
        sd.play(audio_data, sample_rate)
        while sd.get_stream() is not None and sd.get_stream().active:
            if self.interrupt_flag:
                sd.stop()
                break
            sd.sleep(50)

    def _speak_edge_blocking(self, text: str, lang_code: str) -> None:
        import edge_tts
        import pygame

        voice = INDIAN_VOICES.get(lang_code, INDIAN_VOICES["en"])
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
        tmp_mp3 = tmp.name
        tmp.close()

        async def _synth() -> None:
            communicate = edge_tts.Communicate(text, voice)
            await communicate.save(tmp_mp3)

        try:
            asyncio.run(_synth())
            if self.interrupt_flag:
                return
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.music.load(tmp_mp3)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                if self.interrupt_flag:
                    pygame.mixer.music.stop()
                    break
                time.sleep(0.05)
        except Exception as exc:
            logger.warning("Edge-TTS failed (%s), falling back to pyttsx3.", exc)
            try:
                import pyttsx3

                engine = pyttsx3.init()
                engine.say(text)
                engine.runAndWait()
            except Exception as exc2:
                logger.error("pyttsx3 fallback failed: %s", exc2)
        finally:
            try:
                if pygame.mixer.get_init():
                    pygame.mixer.music.unload()
            except Exception:
                pass
            if os.path.exists(tmp_mp3):
                try:
                    os.remove(tmp_mp3)
                except OSError:
                    pass

    def speak_blocking(self, text: str, lang: str | None = None) -> None:
        """Speak text sentence-by-sentence, blocking until done or interrupted."""
        cleaned = clean_text_for_speech(text)
        if not cleaned:
            return

        detected = lang or detect_script_lang(cleaned)
        sentences = split_sentences(cleaned) or [cleaned]

        self.is_speaking = True
        self.interrupt_flag = False
        try:
            for sentence in sentences:
                if self.interrupt_flag:
                    break
                if detected != "en" or self._kokoro is None:
                    self._speak_edge_blocking(sentence, detected)
                else:
                    self._speak_kokoro_blocking(sentence)
        finally:
            self.is_speaking = False

    def speak_async(self, text: str, lang: str | None = None) -> threading.Thread:
        """Speak text in a background daemon thread."""
        t = threading.Thread(target=self.speak_blocking, args=(text, lang), daemon=True)
        t.start()
        return t
