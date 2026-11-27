import ollama
import subprocess
import os
import speech_recognition as sr
from datetime import datetime
from PIL import ImageGrab
import psutil
import re
import threading       
import json
import numpy as np

# Kokoro Audio Imports
from kokoro_onnx import Kokoro
import sounddevice as sd

# ==========================================
# 1. THE VOICE ENGINE & MUTING AUTOMATION
# ==========================================
print("\n[SYSTEM BOOT] Booting Kokoro AI Voice Engine...")
try:
    kokoro = Kokoro("kokoro-v1.0.onnx", "voices-v1.0.bin")
    print("Kokoro Voice Engine initialized successfully.")
except Exception as e:
    print(f"CRITICAL ERROR loading Kokoro: {e}")
    exit(1)

is_speaking = False
interrupt_flag = False

def arbhi_speak_worker(clean_text: str):
    """Background worker that plays audio so the mic doesn't freeze."""
    global is_speaking, interrupt_flag
    is_speaking = True
    interrupt_flag = False
    
    try:
        audio_data, sample_rate = kokoro.create(clean_text, voice="af_bella", speed=1.0, lang="en-us")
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
        print(f"[VOICE ERROR] {e}")
    is_speaking = False

def arbhi_speak(text: str):
    """Spawns a background thread and sanitizes text before speaking."""
    if not text or text.strip() == "":
        return
    
    # Text Sanitizer: removes markdown and emojis so the AI only speaks plain words
    clean_text = re.sub(r'[*_#`~]', '', text)
    clean_text = re.sub(r'[^\w\s.,!?\'"-]', '', clean_text)
    clean_text = clean_text.replace("  ", " ").strip()
    
    threading.Thread(target=arbhi_speak_worker, args=(clean_text,), daemon=True).start()

# ==========================================
# 2. VECTOR MEMORY ENGINE (Ollama + JSON)
# ==========================================
MEMORY_FILE = "arbhi_memory.json"

def get_embedding(text: str, model: str = "gemma4:e2b") -> list:
    """Generates a numerical vector embedding using your local Ollama model."""
    try:
        response = ollama.embeddings(model=model, prompt=text)
        return response['embedding']
    except Exception as e:
        print(f"[MEMORY ERROR] Failed to generate embedding: {e}")
        return []

def memorize_fact(fact: str) -> str:
    """Tool: Saves an important fact or preference permanently to long-term memory."""
    print(f"\n[MEMORY EXECUTION] Committing to long-term database: '{fact}'...")
    embedding = get_embedding(fact)
    if not embedding:
        return "Error: Could not process memory embedding."
        
    memories = []
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, 'r') as f:
                memories = json.load(f)
        except:
            memories = []
            
    memories.append({
        "fact": fact,
        "embedding": embedding,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    
    with open(MEMORY_FILE, 'w') as f:
        json.dump(memories, f)
        
    return f"Success: Permanently memorized: '{fact}'."

def search_memory(query: str, limit: int = 2) -> str:
    """Tool/Internal: Searches the memory database for semantically similar facts."""
    if not os.path.exists(MEMORY_FILE):
        return "No permanent memories found in the database yet."
        
    query_vector = get_embedding(query)
    if not query_vector:
        return "Memory search failed."
        
    with open(MEMORY_FILE, 'r') as f:
        memories = json.load(f)
        
    scored_memories = []
    for item in memories:
        # Cosine similarity math
        vec1 = np.array(query_vector)
        vec2 = np.array(item['embedding'])
        similarity = np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2))
        scored_memories.append((similarity, item['fact']))
        
    # Sort by highest similarity score
    scored_memories.sort(key=lambda x: x[0], reverse=True)
    relevant = [fact for score, fact in scored_memories if score > 0.6][:limit]
    
    if not relevant:
        return "No matching long-term memories found."
    return "Relevant Long-Term Memories Found:\n" + "\n".join([f"- {r}" for r in relevant])

# ==========================================
# 3. ACTION TOOLS REGISTRY
# ==========================================
def open_system_app(app_name: str) -> str:
    print(f"\n[SYSTEM EXECUTION] Launching {app_name}...")
    app_mapping = {"calculator": "calc.exe", "notepad": "notepad.exe", "mspaint": "mspaint.exe"}
    target = app_mapping.get(app_name.lower())
    if target:
        try:
            subprocess.Popen(target)
            return f"Success: {app_name} has been successfully opened."
        except Exception as e:
            return f"Error: Failed to open {app_name}. Reason: {str(e)}"
    return f"Error: Application '{app_name}' is not in Jarvis's safe mapping list."

def check_system_status() -> str:
    battery = psutil.sensors_battery()
    percent = battery.percent if battery else "Unknown"
    plugged = "plugged in" if battery and battery.power_plugged else "on battery power"
    current_time = datetime.now().strftime("%I:%M %p")
    return f"System Status: The time is {current_time}. Laptop is at {percent}% battery and is {plugged}."

def analyze_screen(question: str = "Describe what is on my screen in detail.") -> str:
    print(f"\n[VISION EXECUTION] Scanning screen...")
    try:
        screenshot = ImageGrab.grab()
        filepath = "temp_vision_scan.png"
        screenshot.save(filepath)
        vision_response = ollama.generate(model='llama3.2-vision', prompt=question, images=[filepath])
        if os.path.exists(filepath): os.remove(filepath)
        return f"Vision Analysis Result: {vision_response['response']}"
    except Exception as e:
        return f"Error analyzing screen: {str(e)}"

def open_website_search(website: str, query: str) -> str:
    """Opens Chrome directly to the native search page of specific websites."""
    print(f"\n[CHROME EXECUTION] Opening {website} directly for: '{query}'...")
    chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    
    safe_query = query.replace(' ', '+')
    site = website.lower().strip()
    
    # The Direct URL Master List
    site_routes = {
        "youtube": f"https://www.youtube.com/results?search_query={safe_query}",
        "amazon": f"https://www.amazon.in/s?k={safe_query}",
        "flipkart": f"https://www.flipkart.com/search?q={safe_query}",
        "wikipedia": f"https://en.wikipedia.org/wiki/Special:Search?search={safe_query}",
        "netflix": f"https://www.netflix.com/search?q={safe_query}",
        "reddit": f"https://www.reddit.com/search/?q={safe_query}",
        "google": f"https://www.google.com/search?q={safe_query}"
    }
    
    # Fetch the direct URL. Defaults to Google if site isn't listed.
    url = site_routes.get(site, f"https://www.google.com/search?q={site}+{safe_query}")
        
    try:
        if os.path.exists(chrome_path):
            subprocess.Popen([chrome_path, url])
        else:
            subprocess.Popen(["cmd", "/c", "start", url], shell=True)
        return f"Success: Opened Chrome directly to {website} and searched for '{query}'."
    except Exception as e:
        return f"Error launching Chrome: {str(e)}"

available_tools = [open_system_app, check_system_status, analyze_screen, open_website_search, memorize_fact, search_memory]

# ==========================================
# 4. NLU PIPELINE (The Brain)
# ==========================================
messages = [
    {
        "role": "system", 
        "content": """You are Jarvis, a highly intelligent, fast, and conversational AI assistant. 
        RULES:
        1. Keep responses EXTREMELY short (1 to 2 sentences maximum). 
        2. Never use markdown formatting. Speak in pure, plain conversational English.
        3. ALWAYS remain calm, respectful, and polite.
        4. If the user asks to see a video, buy a product, or look something up online, use the 'open_website_search' tool.
        5. Use 'memorize_fact' if the user explicitly asks you to remember something for the future."""
    }
]

def chat_with_arbhi(user_input: str, model_name: str = "gemma4:e2b"):
    print(f"\nUser: {user_input}")
    
    # Context-Injection: Silently scan memory bank before sending the user query to the LLM
    past_context = search_memory(user_input)
    structured_input = user_input
    if "Relevant Long-Term Memories Found" in past_context:
        structured_input = f"[Context from Memory Bank:\n{past_context}]\n\nUser Question: {user_input}"
        print("[MEMORY MANAGER] Relevant background facts retrieved and injected.")

    messages.append({"role": "user", "content": structured_input})
    print("[JARVIS] Processing intent...")
    
    response = ollama.chat(model=model_name, messages=messages, tools=available_tools)
    messages.append(response.message)

    if response.message.tool_calls:
        for tool in response.message.tool_calls:
            tool_name = tool.function.name
            args = tool.function.arguments
            print(f"[JARVIS LOGIC] Routing to: {tool_name}")
            
            try:
                action_api = globals()[tool_name]
                result = action_api(**args)
            except Exception as e:
                result = f"Error executing API: {str(e)}"
            
            messages.append({"role": "tool", "content": result, "tool_name": tool_name})
            print(f"JARVIS: {result}")
            arbhi_speak(result) 
    else:
        output_text = response.message.content.strip()
        print(f"JARVIS: {output_text}")
        arbhi_speak(output_text)

# ==========================================
# 5. CONTINUOUS CONVERSATION LOOP (The Ears)
# ==========================================
if __name__ == "__main__":
    recognizer = sr.Recognizer()
    recognizer.dynamic_energy_threshold = False 
    is_awake = False
    
    with sr.Microphone() as source:
        print("\n[MIC DIAGNOSTICS] Calibrating microphone... Please stay quiet...")
        recognizer.adjust_for_ambient_noise(source, duration=2)
        
        if recognizer.energy_threshold < 150: recognizer.energy_threshold = 150
        elif recognizer.energy_threshold > 800: recognizer.energy_threshold = 300
            
        print(f"[SYSTEM SUCCESS] Mic calibrated. Sensitivity level: {int(recognizer.energy_threshold)}")
        
        # Pause threshold set to 2.0 so the AI waits patiently for the user to finish speaking
        recognizer.pause_threshold = 2.0 
        
        print("\n=======================================================")
        print("[JARVIS ASLEEP] Say 'Hey wake up Jarvis' to wake the system.")
        print("=======================================================\n")
        
        while True:
            try:
                time_limit = 10 if is_awake else 3
                audio_data = recognizer.listen(source, timeout=2, phrase_time_limit=time_limit)
                
                print("\n[Audio captured! Analyzing...]") 
                user_text = recognizer.recognize_google(audio_data).lower()
                print(f"[Heard]: '{user_text}'")
                
                # Interrupt Logic
                if is_speaking:
                    if any(word in user_text for word in ["stop", "shut up", "jarvis stop", "quiet", "cancel"]):
                        interrupt_flag = True
                        print("\n[INTERRUPTED BY USER]")
                        continue
                
                # Wake Word Logic
                if not is_awake:
                    if any(phrase in user_text for phrase in ["wake up jarvis", "hey wake up jarvis", "wake up travis"]):
                        is_awake = True
                        print("\n[WAKE WORD DETECTED!]")
                        arbhi_speak("Online.")
                else:
                    if any(phrase in user_text for phrase in ["go to sleep", "shut down", "sleep mode"]):
                        is_awake = False
                        print("\n[POWERING DOWN]")
                        arbhi_speak("Going offline. Wake me if you need me.")
                        print("\n[JARVIS ASLEEP] Say 'Hey wake up Jarvis' to wake the system.")
                    else:
                        chat_with_arbhi(user_text)

            except sr.WaitTimeoutError:
                print(".", end="", flush=True) 
            except sr.UnknownValueError:
                pass
            except Exception as e:
                print(f"\n[SYSTEM ERROR] {e}")