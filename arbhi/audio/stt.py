"""Speech-to-text engine using Faster-Whisper (GPU-aware) with Google STT fallback."""

from __future__ import annotations

import logging
import os
import re
import tempfile
import wave

from arbhi.config import ArbhiConfig

logger = logging.getLogger("arbhi.audio.stt")


def normalize_spoken_command(user_text: str) -> str:
    """Fix common English STT homophones without mangling Hindi/Indic words like 'abhi'."""
    text = user_text.lower().strip()
    replacements = {
        r"\b(u tube|utube|you tube|yt)\b": "youtube",
        r"\b(chrom|gogle|googl)\b": "google",
        r"\b(calc|calculater)\b": "calculator",
        r"\b(note pad|notpad)\b": "notepad",
        r"\b(wether|weathr)\b": "weather",
        r"\b(stok|stoks)\b": "stock",
    }
    for pat, rep in replacements.items():
        text = re.sub(pat, rep, text)
    return text


class STTEngine:
    """Faster-Whisper transcription with automatic CUDA/CPU selection."""

    def __init__(self, config: ArbhiConfig):
        self.config = config
        self._model = None
        self._load_model()

    def _load_model(self) -> None:
        try:
            from faster_whisper import WhisperModel

            for model_name in (self.config.whisper_model, "base", "tiny"):
                try:
                    self._model = WhisperModel(
                        model_name,
                        device=self.config.whisper_device,
                        compute_type=self.config.whisper_compute_type,
                    )
                    logger.info(
                        "Faster-Whisper loaded (%s on %s/%s).",
                        model_name,
                        self.config.whisper_device,
                        self.config.whisper_compute_type,
                    )
                    return
                except Exception as exc:
                    logger.warning("Failed to load Whisper '%s': %s", model_name, exc)
        except ImportError:
            logger.warning("faster-whisper is not installed; using Google STT fallback.")

    def transcribe(self, audio_data, recognizer=None) -> str:
        """Transcribe SpeechRecognition AudioData to normalized text."""
        if self._model is not None:
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
            tmp_path = tmp.name
            tmp.close()
            try:
                raw_pcm_16k = audio_data.get_raw_data(convert_rate=16000, convert_width=2)
                with wave.open(tmp_path, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(16000)
                    wf.writeframes(raw_pcm_16k)

                segments, info = self._model.transcribe(
                    tmp_path,
                    beam_size=self.config.whisper_beam_size,
                    vad_filter=True,
                    vad_parameters={"min_silence_duration_ms": 500},
                )
                text = " ".join(seg.text for seg in segments).strip()
                if text:
                    normalized = normalize_spoken_command(text)
                    logger.info("Whisper (%s): %r", info.language, normalized)
                    return normalized
            except Exception as exc:
                logger.warning("Whisper transcription error: %s", exc)
            finally:
                if os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass

        if recognizer is not None:
            try:
                g_text = recognizer.recognize_google(audio_data, language="en-IN").strip()
                normalized = normalize_spoken_command(g_text)
                logger.info("Google STT: %r", normalized)
                return normalized
            except Exception as exc:
                logger.debug("Google STT failed: %s", exc)

        return ""
