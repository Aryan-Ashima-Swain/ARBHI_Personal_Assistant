import os
import io
import re
import wave
import tempfile
import numpy as np

# Faster Whisper AI Import
try:
    from faster_whisper import WhisperModel
    print("[AI STT INITIALIZING] Loading OpenAI Faster-Whisper AI Speech Model ('base')...")
    # Upgrade to 'base' model for superior accent accuracy & phonetic precision
    whisper_ai = WhisperModel("base", device="cpu", compute_type="int8")
    WHISPER_AVAILABLE = True
    print("[AI STT SUCCESS] OpenAI Faster-Whisper AI Model ('base') Ready!")
except Exception as e:
    print(f"[AI STT WARNING] Faster-Whisper base model failed, trying tiny: {e}")
    try:
        from faster_whisper import WhisperModel
        whisper_ai = WhisperModel("tiny", device="cpu", compute_type="int8")
        WHISPER_AVAILABLE = True
    except Exception:
        WHISPER_AVAILABLE = False
        whisper_ai = None

INITIAL_PROMPT = "Arbhi, wake up boss here, YouTube, Google, Chrome, Amazon, Flipkart, Wikipedia, Calculator, Notepad, Chennai, News, Stock market, Weather."

def normalize_spoken_command(user_text: str) -> str:
    """Normalizes phonetic mishearing of common voice commands and regions."""
    text = user_text.lower().strip()
    
    replacements = {
        r"\b(u tube|utube|you tube|yt)\b": "youtube",
        r"\b(chrom|gogle|googl)\b": "google",
        r"\b(calc|calculator|calculater)\b": "calculator",
        r"\b(note pad|notpad)\b": "notepad",
        r"\b(wether|weathr)\b": "weather",
        r"\b(stok|stoks)\b": "stock",
        r"\b(hard ware|hardwere|scan pc|scan laptop)\b": "scan laptop hardware",
        r"\b(arbi|abhi|arvi|rv|rvhi)\b": "arbhi",
        r"\b(haryanan|harana|harayana)\b": "haryana",
        r"\b(delhi|dilli)\b": "delhi",
    }
    
    for pat, rep in replacements.items():
        text = re.sub(pat, rep, text)
        
    return text

def transcribe_audio_ai(audio_data, recognizer=None) -> str:
    """
    Transcribes microphone audio using OpenAI Faster-Whisper AI STT.
    Resamples audio to 16,000 Hz Mono PCM 16-bit WAV for exact Whisper acoustic alignment.
    Falls back to Google STT if Faster-Whisper is unavailable.
    """
    if WHISPER_AVAILABLE and whisper_ai is not None:
        try:
            # Force conversion to exact 16,000 Hz 16-bit Mono PCM WAV
            raw_pcm_16k = audio_data.get_raw_data(convert_rate=16000, convert_width=2)
            
            temp_wav = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
            temp_wav_path = temp_wav.name
            temp_wav.close()

            with wave.open(temp_wav_path, "wb") as wf:
                wf.setnchannels(1)     # Mono
                wf.setsampwidth(2)     # 16-bit PCM
                wf.setframerate(16000) # 16 kHz
                wf.writeframes(raw_pcm_16k)

            # Run Faster-Whisper AI Transcription with initial prompt
            segments, info = whisper_ai.transcribe(
                temp_wav_path,
                beam_size=5,
                initial_prompt=INITIAL_PROMPT,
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
                normalized = normalize_spoken_command(transcription)
                print(f"[AI STT (Whisper)] Transcribed ({info.language}): '{normalized}'")
                return normalized
        except Exception as e:
            print(f"[AI STT NOTICE] Faster-Whisper transcription error: {e}. Falling back to Google STT...")

    # Fallback to Google STT with Indian English language code
    if recognizer is not None:
        try:
            google_text = recognizer.recognize_google(audio_data, language="en-IN").strip().lower()
            normalized_g = normalize_spoken_command(google_text)
            print(f"[GOOGLE STT] Transcribed: '{normalized_g}'")
            return normalized_g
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
    print("Command normalization ('yt python tutorial'):", normalize_spoken_command("search python tutorial on yt"))
