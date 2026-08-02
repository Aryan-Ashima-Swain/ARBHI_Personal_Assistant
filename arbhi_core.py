import ollama
import subprocess
import os
import pyttsx3  # <-- NEW: Import the voice engine

# Initialize the text-to-speech engine
def arbhi_speak(text: str):
    """Makes ARBHI speak the text out loud."""
    # 1. Start a fresh engine instance
    engine = pyttsx3.init()
    engine.setProperty('rate', 175)
    
    # 2. Speak the text
    engine.say(text)
    engine.runAndWait()
    
    # 3. Destroy the engine completely so it doesn't freeze the next loop
    del engine
# ==========================================
# 1. THE TOOLS 
# ==========================================
def open_system_app(app_name: str) -> str:
    """Opens a specific application natively on this Windows computer. Allowed values: 'calculator', 'notepad', 'mspaint'."""
    print(f"\n[SYSTEM EXECUTION] Physically launching {app_name}...")
    
    app_mapping = {"calculator": "calc.exe", "notepad": "notepad.exe", "mspaint": "mspaint.exe"}
    target = app_mapping.get(app_name.lower())
    
    if target:
        try:
            subprocess.Popen(target)
            return f"Success: {app_name} has been successfully opened."
        except Exception as e:
            return f"Error: Failed to open {app_name}. Reason: {str(e)}"
    else:
        return f"Error: Application '{app_name}' is not in ARBHI's safe mapping list."

def google_chrome_search(search_query: str) -> str:
    """Opens Google Chrome browser on the laptop and searches Google directly for the user's query."""
    print(f"\n[CHROME EXECUTION] Spawning Chrome window for query: '{search_query}'...")
    chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    formatted_query = search_query.replace(" ", "+")
    url = f"https://www.google.com/search?q={formatted_query}"
    
    try:
        if os.path.exists(chrome_path):
            subprocess.Popen([chrome_path, url])
            return f"Success: Opened Google Chrome and searched Google for '{search_query}'."
        else:
            subprocess.Popen(["cmd", "/c", "start", url], shell=True)
            return f"Success: Launched default browser to search Google for '{search_query}'."
    except Exception as e:
        return f"Error launching Chrome: {str(e)}"

# ==========================================
# 2. THE CORE PIPELINE LOOP
# ==========================================
messages = [
    {
        "role": "system", 
        "content": "You are ARBHI, an elite, autonomous system assistant. Keep your verbal responses extremely short and concise."
    }
]

available_tools = [open_system_app, google_chrome_search]

def chat_with_arbhi(user_input: str, model_name: str = "gemma4:e2b"):
    print(f"\nUser: {user_input}")
    messages.append({"role": "user", "content": user_input})

    response = ollama.chat(model=model_name, messages=messages, tools=available_tools)
    messages.append(response.message)

    if response.message.tool_calls:
        for tool in response.message.tool_calls:
            tool_name = tool.function.name
            args = tool.function.arguments
            print(f"[ARBHI LOGIC] Triggering execution for tool: {tool_name}")
            
            if tool_name == 'open_system_app':
                result = open_system_app(args.get('app_name'))
            elif tool_name == 'google_chrome_search':
                result = google_chrome_search(args.get('search_query'))
            else:
                result = "Error: Unknown tool requested."
            
            messages.append({"role": "tool", "content": result, "tool_name": tool_name})
        
        final_response = ollama.chat(model=model_name, messages=messages, tools=available_tools)
        output_text = final_response.message.content
        
        if not output_text or output_text.strip() == "":
            output_text = f"Action executed successfully."
            
        print(f"ARBHI: {output_text}")
        messages.append(final_response.message)
        
        # <-- NEW: ARBHI speaks the outcome!
        arbhi_speak(output_text) 
        
    else:
        output_text = response.message.content
        print(f"ARBHI: {output_text}")
        
        # <-- NEW: ARBHI speaks the conversational reply!
        arbhi_speak(output_text)