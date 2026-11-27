import speech_recognition as sr

# Import the brain we just built!
from arbhi_core import chat_with_arbhi

def listen_for_command():
    # Initialize the microphone recognizer
    recognizer = sr.Recognizer()
    
    with sr.Microphone() as source:
        print("\n[MIC ACTIVE] Adjusting for background noise... Please wait.")
        recognizer.adjust_for_ambient_noise(source, duration=1)
        
        print("\n[READY] Speak your command to ARBHI...")
        
        try:
            # Listen to the user's voice
            audio_data = recognizer.listen(source, timeout=5, phrase_time_limit=10)
            
            print("[PROCESSING] Converting speech to text...")
            # For this prototype, we use Google's free fast STT engine.
            # Later, we can swap this for a fully local model like Faster-Whisper.
            user_text = recognizer.recognize_google(audio_data)
            
            print(f"\nYou said: '{user_text}'")
            
            # Feed the spoken text directly into Gemma's tool-calling loop!
            chat_with_arbhi(user_text)
            
        except sr.WaitTimeoutError:
            print("No speech detected. Timed out.")
        except sr.UnknownValueError:
            print("Sorry, I couldn't understand the audio.")
        except Exception as e:
            print(f"Microphone Error: {str(e)}")

# ==========================================
# Run the continuous voice loop
# ==========================================
if __name__ == "__main__":
    while True:
        # Ask the user if they want to speak
        ready = input("\nPress ENTER to speak to ARBHI (or type 'exit' to quit): ")
        if ready.lower() == 'exit':
            break
            
        listen_for_command()