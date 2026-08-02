import re
import os
import sys
import time
import threading
import sounddevice as sd
import numpy as np

# Kokoro Voice Engine
try:
    from kokoro_onnx import Kokoro
    kokoro_engine = Kokoro("kokoro-v1.0.onnx", "voices-v1.0.bin")
    KOKORO_AVAILABLE = True
except Exception as e:
    print(f"[TTS WARNING] Kokoro ONNX failed to load: {e}")
    KOKORO_AVAILABLE = False

is_speaking = False
interrupt_flag = False

# Voice mappings for edge-tts Indian languages
INDIAN_VOICES = {
    "hi": "hi-IN-MadhurNeural",       # Hindi
    "ta": "ta-IN-ValluvarNeural",     # Tamil
    "te": "te-IN-MohanNeural",        # Telugu
    "bn": "bn-IN-BashkarNeural",      # Bengali
    "mr": "mr-IN-AarohiNeural",       # Marathi
    "gu": "gu-IN-NiranjanNeural",     # Gujarati
    "kn": "kn-IN-GaganNeural",        # Kannada
    "ml": "ml-IN-MidhunNeural",       # Malayalam
    "pa": "pa-IN-GurpreetNeural",     # Punjabi
    "en": "en-IN-NeerjaNeural"        # Indian English
}

def stop_speaking():
    global interrupt_flag, is_speaking
    interrupt_flag = True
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
    is_speaking = False

def clean_text_for_speech(text: str) -> str:
    """Removes markdown symbols, emojis, and unnecessary punctuation."""
    clean_text = re.sub(r'[*_#`~]', '', text)
    clean_text = re.sub(r'[^\w\s.,!?\'"-]', '', clean_text)
    clean_text = clean_text.replace("  ", " ").strip()
    return clean_text

def speak_kokoro(text: str):
    global is_speaking, interrupt_flag
    is_speaking = True
    interrupt_flag = False

    try:
        audio_data, sample_rate = kokoro_engine.create(text, voice="af_bella", speed=1.0, lang="en-us")
        if interrupt_flag:
            is_speaking = False
            return

        sd.play(audio_data, sample_rate)
        while sd.get_stream() is not None and sd.get_stream().active:
            if interrupt_flag:
                sd.stop()
                break
            sd.sleep(100)
    except Exception as e:
        print(f"[TTS KOKORO ERROR] {e}")
    finally:
        is_speaking = False

def speak_edge_tts(text: str, lang_code: str = "hi"):
    global is_speaking, interrupt_flag
    is_speaking = True
    interrupt_flag = False

    import asyncio
    import edge_tts
    import tempfile
    import pygame

    voice = INDIAN_VOICES.get(lang_code, "hi-IN-MadhurNeural")
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
    temp_mp3 = temp_file.name
    temp_file.close()

    async def _generate_audio():
        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(temp_mp3)

    try:
        asyncio.run(_generate_audio())

        try:
            pygame.mixer.init()
        except Exception:
            pass

        pygame.mixer.music.load(temp_mp3)
        pygame.mixer.music.play()

        while pygame.mixer.music.get_busy():
            if interrupt_flag:
                pygame.mixer.music.stop()
                break
            time.sleep(0.05)

    except Exception as e:
        print(f"[TTS EDGE-TTS FALLBACK] Falling back to system voice: {e}")
        try:
            import pyttsx3
            engine = pyttsx3.init()
            engine.say(text)
            engine.runAndWait()
        except Exception:
            pass
    finally:
        if os.path.exists(temp_mp3):
            try:
                import pygame
                if pygame.mixer.get_init():
                    pygame.mixer.music.unload()
            except Exception:
                pass
            try:
                os.remove(temp_mp3)
            except Exception:
                pass
        is_speaking = False

def arbhi_speak(text: str, lang: str = "en"):
    """Spawns background thread for speaking text so microphone remains responsive."""
    if not text or not text.strip():
        return

    clean_text = clean_text_for_speech(text)

    # Detect if text contains non-ASCII (e.g. Devanagari script for Hindi)
    has_non_ascii = any(ord(char) > 127 for char in clean_text)
    if has_non_ascii or lang in INDIAN_VOICES:
        target_lang = lang if lang != "en" else ("hi" if has_non_ascii else "en")
        threading.Thread(target=speak_edge_tts, args=(clean_text, target_lang), daemon=True).start()
    else:
        if KOKORO_AVAILABLE:
            threading.Thread(target=speak_kokoro, args=(clean_text,), daemon=True).start()
        else:
            threading.Thread(target=speak_edge_tts, args=(clean_text, "en"), daemon=True).start()

if __name__ == "__main__":
    print("Testing ARBHI TTS Engine with Pygame MP3 Player...")
    arbhi_speak("Hello Boss, ARBHI voice engine is online and fully functional.")
    time.sleep(4)
    arbhi_speak("नमस्ते बॉस! मैं अर्भी हूँ। आपकी क्या सेवा कर सकता हूँ?", lang="hi")
    time.sleep(5)
