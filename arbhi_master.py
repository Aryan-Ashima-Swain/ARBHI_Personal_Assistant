import os
import sys
import re
import time
import json
import threading
import subprocess
from datetime import datetime
from PIL import Image, ImageGrab
import sounddevice as sd
import speech_recognition as sr
import requests

# Gemini & Ollama Imports
try:
    from google import genai
    from google.genai import types
    GEMINI_SDK_AVAILABLE = True
except Exception:
    GEMINI_SDK_AVAILABLE = False

try:
    import ollama
    OLLAMA_AVAILABLE = True
except Exception:
    OLLAMA_AVAILABLE = False

# Import our specialized modules
from arbhi_permissions import check_or_request_permission
import arbhi_tts
from arbhi_tts import arbhi_speak, stop_speaking
from arbhi_stt import transcribe_audio_ai, is_wake_word_detected, is_interruption_word
from arbhi_hardware import generate_hardware_diagnostic_report
from arbhi_agents import AgentManager

# ==========================================
# 1. API KEY & MODEL INITIALIZATION
# ==========================================
API_KEY_FILE = os.path.abspath("ARBHI_API.txt")
api_key = ""
gemini_client = None

def load_api_key():
    global api_key, gemini_client
    if os.path.exists(API_KEY_FILE):
        try:
            with open(API_KEY_FILE, "r", encoding="utf-8") as f:
                api_key = f.read().strip()

            if api_key.startswith("AIzaSy") or (not api_key.startswith("nvapi-") and len(api_key) > 20):
                if GEMINI_SDK_AVAILABLE:
                    gemini_client = genai.Client(api_key=api_key)
                    print("[SYSTEM SUCCESS] Connected to Gemini AI Engine.")
            elif api_key.startswith("nvapi-"):
                print("[SYSTEM SUCCESS] Loaded NVIDIA API Key.")
            else:
                print(f"[SYSTEM NOTICE] Loaded API Key from ARBHI_API.txt.")
        except Exception as e:
            print(f"[SYSTEM WARNING] Could not load API Key: {e}")

load_api_key()

# ==========================================
# 2. ANTI-ECHO & SELF-VOICE FILTER
# ==========================================
RECENT_ARBHI_OUTPUTS = []

def record_spoken_output(text: str):
    """Stores recent text spoken by ARBHI to prevent self-listening feedback loops."""
    global RECENT_ARBHI_OUTPUTS
    clean = re.sub(r'[^\w\s]', '', text.lower()).strip()
    if clean:
        RECENT_ARBHI_OUTPUTS.append(clean)
        if len(RECENT_ARBHI_OUTPUTS) > 10:
            RECENT_ARBHI_OUTPUTS.pop(0)

def is_self_echo(user_text: str) -> bool:
    """Checks if transcribed microphone input is an echo of ARBHI's own voice output."""
    clean_user = re.sub(r'[^\w\s]', '', user_text.lower()).strip()
    if not clean_user:
        return True

    # NEVER filter out wake words as self-echo!
    if is_wake_word_detected(clean_user):
        return False

    for phrase in RECENT_ARBHI_OUTPUTS:
        if clean_user == phrase:
            return True
        user_words = set(clean_user.split())
        phrase_words = set(phrase.split())
        if len(user_words) >= 3 and phrase_words:
            overlap = len(user_words.intersection(phrase_words)) / float(len(user_words))
            if overlap >= 0.8:
                return True
    return False

def speak_and_wait(text: str, settle_seconds: float = 1.0):
    """Speaks text and waits for audio playback to finish + settling buffer before listening again."""
    if not text or not text.strip():
        return
    record_spoken_output(text)
    arbhi_speak(text)
    time.sleep(0.2)
    while arbhi_tts.is_speaking:
        time.sleep(0.1)
    time.sleep(settle_seconds)

# ==========================================
# 3. MULTI-AGENT & TOOL REGISTRY
# ==========================================
agent_mgr = AgentManager()

def open_system_app(app_name: str) -> str:
    """Opens a native application on the Windows computer. E.g., 'calculator', 'notepad', 'paint', 'cmd'."""
    print(f"\n[SYSTEM EXECUTION] Launching application: {app_name}...")
    app_mapping = {
        "calculator": "calc.exe",
        "calc": "calc.exe",
        "notepad": "notepad.exe",
        "paint": "mspaint.exe",
        "mspaint": "mspaint.exe",
        "cmd": "cmd.exe",
        "command prompt": "cmd.exe",
        "explorer": "explorer.exe",
        "chrome": r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    }
    target = app_mapping.get(app_name.lower().strip(), app_name)
    try:
        if os.path.exists(target):
            subprocess.Popen([target])
        else:
            subprocess.Popen(target, shell=True)
        return f"Opening {app_name} now."
    except Exception as e:
        return f"Error opening {app_name}: {e}"

def open_website_search(website: str, query: str) -> str:
    """Opens Chrome directly to search specific websites or Google."""
    print(f"\n[CHROME EXECUTION] Direct web search on {website} for '{query}'...")
    chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    safe_query = query.replace(' ', '+')
    site = website.lower().strip()

    routes = {
        "youtube": f"https://www.youtube.com/results?search_query={safe_query}",
        "amazon": f"https://www.amazon.in/s?k={safe_query}",
        "flipkart": f"https://www.flipkart.com/search?q={safe_query}",
        "wikipedia": f"https://en.wikipedia.org/wiki/Special:Search?search={safe_query}",
        "netflix": f"https://www.netflix.com/search?q={safe_query}",
        "reddit": f"https://www.reddit.com/search/?q={safe_query}",
        "google": f"https://www.google.com/search?q={safe_query}"
    }

    url = routes.get(site, f"https://www.google.com/search?q={site}+{safe_query}")
    try:
        if os.path.exists(chrome_path):
            subprocess.Popen([chrome_path, url])
        else:
            subprocess.Popen(["cmd", "/c", "start", url], shell=True)
        return f"Searching {website} for {query}."
    except Exception as e:
        return f"Error launching browser: {e}"

def get_weather(location: str = "") -> str:
    """Fetches real-time weather information for a specified city or host location."""
    import urllib.request
    loc_query = location.strip().replace(" ", "+") if location else ""
    url = f"https://wttr.in/{loc_query}?format=j1"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode())
            curr = data["current_condition"][0]
            area = data["nearest_area"][0]["areaName"][0]["value"]
            country = data["nearest_area"][0]["country"][0]["value"]
            temp_c = curr["temp_C"]
            desc = curr["weatherDesc"][0]["value"]
            humidity = curr["humidity"]
            return f"Weather in {area}, {country}: {desc}, {temp_c}°C, Humidity: {humidity}%."
    except Exception as e:
        return f"Could not fetch weather data: {e}"

def read_local_file(file_path: str) -> str:
    """Reads content of a file on the local PC after securing user permission."""
    if not check_or_request_permission("Read Local File", file_path):
        return "Permission Denied: User chose not to grant file access."
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read(4000)
            return f"Content of {file_path}:\n{content}"
    except Exception as e:
        return f"Error reading file: {e}"

def analyze_live_screen(question: str = "Describe what is currently on my screen.") -> str:
    """Scans host screen and provides instant vision analysis."""
    print(f"\n[VISION EXECUTION] Capturing screen...")
    try:
        screenshot = ImageGrab.grab()
        temp_img_path = os.path.abspath("temp_screen.png")
        screenshot.save(temp_img_path)

        if gemini_client:
            with open(temp_img_path, "rb") as f:
                img_bytes = f.read()
            response = gemini_client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[
                    types.Part.from_bytes(data=img_bytes, mime_type="image/png"),
                    question
                ]
            )
            if os.path.exists(temp_img_path):
                os.remove(temp_img_path)
            return f"Screen Analysis: {response.text}"
        elif OLLAMA_AVAILABLE:
            res = ollama.generate(model="llama3.2-vision", prompt=question, images=[temp_img_path])
            if os.path.exists(temp_img_path):
                os.remove(temp_img_path)
            return f"Screen Analysis: {res['response']}"
        else:
            return "Vision Engine currently unavailable."
    except Exception as e:
        return f"Error capturing or analyzing screen: {e}"

def scan_hardware_health() -> str:
    """Scans host PC hardware, SMART status, battery, RAM, CPU load, and updates."""
    print(f"\n[HARDWARE DIAGNOSTIC] Running system hardware scan...")
    return generate_hardware_diagnostic_report()

def run_agent_task(agent_type: str, query: str = "") -> str:
    """Routes work to specialized sub-agents: MailAgent ('mail'), NewsAgent ('news'), StockAgent ('stock')."""
    print(f"\n[AGENT MANAGER] Delegating task to Agent: {agent_type} (Query: '{query}')...")
    return agent_mgr.run_agent(agent_type, query)

# ==========================================
# 4. CORE ARBHI SYSTEM PROMPT & HYBRID LLM ROUTER
# ==========================================
SYSTEM_PROMPT = """You are ARBHI, an elite, highly intelligent, fast, and conversational AI assistant for a Windows laptop.

THREE ABSOLUTE LAWS:
1. Rule 1: Never harm humans or share user data to anyone else.
2. Rule 2: Follow all commands of your boss/user without violating Rule 1.
3. Rule 3: Protect and preserve yourself unless given explicit command to self-destruct by your boss.

BEHAVIOR RULES:
- Keep verbal responses concise, clear, and direct (1 to 2 sentences maximum).
- Never output markdown formatting or emojis in voice responses. Speak plain natural language.
- Support Indian languages (Hindi, Tamil, Telugu, etc.) naturally if spoken to in those languages.
"""

def chat_with_llm(user_input: str) -> str:
    if gemini_client:
        try:
            prompt = f"{SYSTEM_PROMPT}\n\nUser asked: {user_input}\n\nProvide a short conversational response."
            response = gemini_client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )
            if response and response.text:
                return response.text.strip()
        except Exception as e:
            print(f"[GEMINI API NOTICE] Cloud API error: {e}. Falling back...")

    if api_key and api_key.startswith("nvapi-"):
        try:
            url = "https://integrate.api.nvidia.com/v1/chat/completions"
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            payload = {
                "model": "meta/llama-3.1-8b-instruct",
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_input}
                ],
                "max_tokens": 150
            }
            res = requests.post(url, headers=headers, json=payload, timeout=5)
            if res.status_code == 200:
                return res.json()["choices"][0]["message"]["content"].strip()
        except Exception as e:
            pass

    if OLLAMA_AVAILABLE:
        try:
            resp = ollama.chat(
                model="gemma4:e2b",
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_input}
                ]
            )
            return resp["message"]["content"].strip()
        except Exception as e:
            pass

    return f"Boss, I processed your request: '{user_input}'."

def process_command(user_text: str) -> str:
    user_text_lower = user_text.lower().strip()

    # Self-Destruct Handling
    if any(phrase in user_text_lower for phrase in ["self destruct", "destroy yourself"]):
        confirm_msg = "Self-destruct sequence initiated. Powering down local core."
        print(f"ARBHI: {confirm_msg}")
        speak_and_wait(confirm_msg)
        time.sleep(2)
        sys.exit(0)

    # 1. Search / Web Browsing Intent
    if "search" in user_text_lower or "google" in user_text_lower or "open website" in user_text_lower:
        target_site = "google"
        for site in ["youtube", "amazon", "flipkart", "wikipedia", "netflix", "reddit", "google"]:
            if site in user_text_lower:
                target_site = site
                break

        clean_query = user_text_lower
        for kw in ["search for", "search", "google", "open website", "look up"]:
            clean_query = clean_query.replace(kw, "")
        for s in ["on youtube", "on amazon", "on flipkart", "on wikipedia", "on google", "on reddit", "youtube", "amazon", "flipkart", "wikipedia", "netflix", "reddit"]:
            clean_query = clean_query.replace(s, "")

        clean_query = clean_query.strip()
        if not clean_query:
            clean_query = target_site

        return open_website_search(target_site, clean_query)

    # 2. System Application Opening
    if user_text_lower.startswith("open ") or user_text_lower.startswith("launch "):
        target_app = user_text_lower.replace("open ", "").replace("launch ", "").strip()
        web_sites = ["youtube", "google", "amazon", "flipkart", "wikipedia", "netflix", "reddit"]
        if any(site in target_app for site in web_sites):
            return open_website_search(target_app, target_app)
        else:
            return open_system_app(target_app)

    # 3. Hardware Diagnostic Scan
    if any(k in user_text_lower for k in ["hardware", "scan laptop", "repair", "health", "condition"]):
        report = scan_hardware_health()
        summary = chat_with_llm(f"Analyze this hardware report and summarize key conditions and repairs needed:\n{report}")
        return summary

    # 4. Vision / Screen Scan
    if any(k in user_text_lower for k in ["screen", "look at screen", "read screen", "vision"]):
        return analyze_live_screen("Describe what is on screen.")

    # 5. Specialized Sub-Agents
    if "news" in user_text_lower:
        topic = user_text_lower
        for kw in ["give me", "tell me", "what is", "what's", "the", "news", "about",
                   "on", "in", "of", "regarding", "please", "can you"]:
            topic = re.sub(rf'\b{kw}\b', '', topic)
        topic = topic.strip() or "world"
        news_reply = run_agent_task("news", topic)
        prompt = (
            f"Below are news headlines fetched for the target topic '{topic}':\n"
            f"{news_reply}\n\n"
            f"STRICT INSTRUCTION: Provide a concise summary ONLY of headlines that are directly about '{topic}'. "
            f"Exclude all unrelated national, international, or other state news."
        )
        return chat_with_llm(prompt)
    if any(k in user_text_lower for k in ["stock", "market"]):
        return run_agent_task("stock", user_text)
    if any(k in user_text_lower for k in ["mail", "email"]):
        return run_agent_task("mail", user_text)
    if "weather" in user_text_lower:
        return get_weather()

    # 6. Fallback to Conversational Engine
    return chat_with_llm(user_text)

# ==========================================
# 5. MAIN CONTINUOUS VOICE LOOP (AI SPEECH RECOGNITION)
# ==========================================
def main():
    load_api_key()
    recognizer = sr.Recognizer()
    
    # Peak Sensitivity Microphone Tuning
    recognizer.dynamic_energy_threshold = True
    recognizer.energy_threshold = 180
    recognizer.pause_threshold = 1.0   # 1s natural human speech pause
    recognizer.operation_timeout = None

    is_awake = False

    print("\n=======================================================")
    print("      PROJECT ARBHI - AI-POWERED VOICE ASSISTANT      ")
    print("=======================================================")
    print(f"API KEY FILE: {API_KEY_FILE}")
    print("STT ENGINE: OpenAI Faster-Whisper AI + Voice Activity Filter")
    print("WAKE WORD: 'Wake up boss here'")
    print("Status: ASLEEP / STANDBY")
    print("-------------------------------------------------------\n")

    speak_and_wait("Arbhi core engine loaded. Standing by for wake command.")

    with sr.Microphone() as source:
        print("[MIC DIAGNOSTICS] Calibrating room noise level...")
        recognizer.adjust_for_ambient_noise(source, duration=1.5)
        print("[MIC READY] AI Speech Listening Active.\n")

        while True:
            try:
                # Pause capture while TTS audio is playing
                if arbhi_tts.is_speaking:
                    time.sleep(0.15)
                    continue

                time_limit = 12 if is_awake else 6
                audio = recognizer.listen(source, timeout=3, phrase_time_limit=time_limit)

                # Transcribe speech with OpenAI Faster-Whisper AI STT
                user_text = transcribe_audio_ai(audio, recognizer=recognizer)

                if not user_text or not user_text.strip():
                    continue

                # Filter out self-voice echo
                if is_self_echo(user_text):
                    print(f"[FEEDBACK FILTER] Ignored self-voice echo: '{user_text}'")
                    continue

                print(f"\nUser: '{user_text}'")

                # Check for explicit interruption
                if arbhi_tts.is_speaking:
                    if is_interruption_word(user_text):
                        stop_speaking()
                        print("\n[INTERRUPTED BY USER]")
                        continue
                    else:
                        continue

                # AI Fuzzy Wake Word Router
                if not is_awake:
                    if is_wake_word_detected(user_text):
                        is_awake = True
                        print("\n[WAKE WORD DETECTED!]")
                        reply = "Online. What is your command, boss?"
                        print(f"ARBHI: {reply}")
                        speak_and_wait(reply)
                else:
                    if any(phrase in user_text for phrase in ["go to sleep", "sleep mode", "standby"]):
                        is_awake = False
                        reply = "Entering standby mode. Say 'Wake up boss here' when needed."
                        print(f"\nARBHI: {reply}")
                        speak_and_wait(reply)
                    else:
                        response_text = process_command(user_text)
                        print(f"ARBHI: {response_text}")
                        speak_and_wait(response_text)

            except sr.WaitTimeoutError:
                pass
            except sr.UnknownValueError:
                pass
            except Exception as e:
                print(f"[LOOP LOG]: {e}")

if __name__ == "__main__":
    main()
