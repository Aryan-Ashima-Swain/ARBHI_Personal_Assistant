"""Microphone listener configuration with tuned VAD pause threshold."""

from __future__ import annotations

import speech_recognition as sr


def create_recognizer(pause_threshold: float = 0.7, energy_threshold: int = 180) -> sr.Recognizer:
    """Create a tuned SpeechRecognition Recognizer for fast end-of-speech detection."""
    recognizer = sr.Recognizer()
    recognizer.dynamic_energy_threshold = True
    recognizer.energy_threshold = energy_threshold
    recognizer.pause_threshold = pause_threshold
    recognizer.operation_timeout = None
    return recognizer
