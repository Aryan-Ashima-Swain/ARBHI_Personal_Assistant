import os
import io
import re
import wave
import tempfile
import numpy as np

# Faster Whisper AI Import
try:
    from faster_whisper import WhisperModel
    print("[AI STT INITIALIZING] Loading OpenAI Faster-Whisper AI Speech Model...")
    whisper_ai = WhisperModel("tiny", device="cpu", compute_type="int8")
    WHISPER_AVAILABLE = True
    print("[AI STT SUCCESS] OpenAI Faster-Whisper AI Model Ready!")
except Exception as e:
    print(f"[AI STT WARNING] Faster-Whisper initialization failed: {e}")
    WHISPER_AVAILABLE = False
    whisper_ai = None

def transcribe_audio_ai(audio_data, recognizer=None) -> str:
    """
    Transcribes microphone audio using OpenAI Faster-Whisper AI STT.
    Falls back to Google STT if Faster-Whisper is unavailable.
    """
    if WHISPER_AVAILABLE and whisper_ai is not None:
        try:
            # Convert SpeechRecognition AudioData to temporary WAV file
            wav_bytes = audio_data.get_wav_data()
            temp_wav = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
            temp_wav.write(wav_bytes)
            temp_wav_path = temp_wav.name
            temp_wav.close()

            # Run Faster-Whisper AI Transcription
            segments, info = whisper_ai.transcribe(
                temp_wav_path,
                beam_size=5,
                vad_filter=True, # Voice Activity Detection (filters background noise)
                vad_parameters=dict(min_silence_duration_ms=500)
            )

            transcription = " ".join([segment.text for segment in segments]).strip().lower()

            if os.path.exists(temp_wav_path):
                try:
                    os.remove(temp_wav_path)
                except Exception:
                    pass

            if transcription:
                print(f"[AI STT (Whisper)] Transcribed ({info.language}): '{transcription}'")
                return transcription
        except Exception as e:
            print(f"[AI STT NOTICE] Faster-Whisper transcription error: {e}. Falling back to Google STT...")

    # Fallback to Google STT if Whisper fails or is unavailable
    if recognizer is not None:
        try:
            google_text = recognizer.recognize_google(audio_data).strip().lower()
            print(f"[GOOGLE STT] Transcribed: '{google_text}'")
            return google_text
        except Exception:
            pass

    return ""

def is_wake_word_detected(user_text: str) -> bool:
    """
    AI Fuzzy Wake-Word Matching.
    Matches 'wake up boss here' and natural human variations.
    """
    text = re.sub(r'[^\w\s]', '', user_text.lower()).strip()
    if not text:
        return False

    # Exact or substring phrases
    wake_phrases = [
        "wake up boss here",
        "wake up boss hear",
        "wake up boss",
        "wakeup boss",
        "wake up arbhi",
        "wakeup arbhi",
        "hey arbhi",
        "hello arbhi",
        "boss wake up",
        "boss here",
        "wake up"
    ]

    for wp in wake_phrases:
        if wp in text:
            return True

    # Word set fuzzy check
    words = set(text.split())
    wake_words_set = {"wake", "boss", "arbhi", "here"}
    if len(words.intersection(wake_words_set)) >= 2:
        return True

    return False

def is_interruption_word(user_text: str) -> bool:
    """Checks if speech contains explicit user stop commands."""
    text = re.sub(r'[^\w\s]', '', user_text.lower()).strip()
    interrupt_keywords = ["stop", "shut up", "quiet", "cancel", "arbhi stop", "halt", "pause"]
    return any(kw in text for kw in interrupt_keywords)

if __name__ == "__main__":
    print("Testing ARBHI AI Speech Engine...")
    print("Wake word check ('wake up boss'):", is_wake_word_detected("wake up boss"))
    print("Wake word check ('hey arbhi can you hear me'):", is_wake_word_detected("hey arbhi can you hear me"))
