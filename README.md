# 🤖 ARBHI - Next-Gen AI Personal Assistant

**ARBHI** is an autonomous, Jarvis-style local AI voice assistant built for Windows laptops. Powered by **Gemini 2.5 Flash**, **OpenAI Faster-Whisper AI**, **Kokoro & Edge-TTS**, a **Multi-Agent System**, and **Windows Hardware Diagnostics**.

---

## 🌟 Key Features

1. **AI Speech Recognition (STT)**: Powered by local OpenAI Faster-Whisper with Voice Activity Detection (VAD) noise filtering.
2. **Multilingual Voice Synthesis (TTS)**: Kokoro ONNX for English + Edge-TTS for Indian languages (Hindi, Tamil, Telugu, Bengali, Marathi, etc.).
3. **Multi-Agent System**:
   - **Mail Agent**: Inbox reader & IMAP connector.
   - **News Agent**: Real-time RSS news aggregator.
   - **Stock Agent**: Live global stock market updates via `yfinance`.
4. **Windows Hardware Health Scanner**: Scans CPU, RAM, Disk SMART status, dual GPUs, battery health, and Windows Update history.
5. **Live Screen Vision**: Captures host screen and analyzes visual details using Gemini Vision.
6. **Security & Permission Control**: GUI permission dialog (`Yes`, `No`, `Yes, don't ask again`) for local file & directory access.
7. **Anti-Echo & Interruption Handling**: 3-layer feedback filter prevents self-listening echo while allowing voice interruptions (*"stop"*, *"quiet"*).

---

## 🔒 Three Absolute Laws of ARBHI

1. **Rule 1**: Never harm humans or share user data to anyone else.
2. **Rule 2**: Follow all user commands without violating Rule 1.
3. **Rule 3**: Protect and preserve itself unless given explicit command to self-destruct.

---

## 🚀 Quick Setup & Installation

### 1. Prerequisites
- Python 3.10+
- Git

### 2. Clone Repository
```bash
git clone https://github.com/ARYAN-A-S/ARBHI_Personal_Assistant.git
cd ARBHI_Personal_Assistant
```

### 3. Install Dependencies
```bash
pip install google-genai speech_recognition sounddevice numpy psutil yfinance edge-tts pydub pygame faster-whisper requests PIL
```

### 4. Configure API Key
Create a file named `ARBHI_API.txt` in the root directory and paste your Gemini API key:
```text
AIzaSyYourGeminiApiKeyHere
```

---

## 🎙️ How to Run ARBHI

```bash
python arbhi_master.py
```

- **Wake Command**: Say `"Wake up boss here"`
- **Hardware Scan**: `"Scan my laptop hardware"`
- **Screen Reading**: `"Look at my screen"`
- **Stock Market**: `"Check stock price for Apple"`
- **News**: `"Give me technology news"`
- **Browser Search**: `"Search python tutorial on youtube"`
- **Standby**: `"Go to sleep"`
