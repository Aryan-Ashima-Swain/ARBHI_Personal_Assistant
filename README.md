# ARBHI - Next-Gen AI Personal Assistant

**ARBHI** is a local-first, voice-powered AI personal assistant for Windows built with **LLM tool calling** (Gemini 2.5 Flash primary, Ollama fallback), **Faster-Whisper** (CUDA/CPU), **Kokoro ONNX & Edge-TTS**, **three-tier policy enforcement**, and **Windows diagnostics & system controls**.

---

## Key Features

1. **LLM Tool-Calling Orchestrator**: Uses Gemini (`google-genai`) or Ollama (`ollama`) with 10-turn conversation history and semantic vector memory (`nomic-embed-text`).
2. **Three-Tier Safety Gate (`arbhi/safety/`)**:
   - **Safe**: Time, weather, news, stocks, hardware diagnostics, volume/media controls, allow-listed apps & web search.
   - **Ask First**: File read/write (scoped 24h folder grants), cloud screen vision, IMAP mail, closing apps.
   - **Dangerous**: Shutdown/restart/lock (explicit confirmation required). Every action is logged to `arbhi_audit.log`.
3. **Multilingual Voice Pipeline**:
   - **STT**: Faster-Whisper (auto-detects NVIDIA CUDA GPU or falls back to CPU `int8`) with Silero VAD.
   - **TTS**: Kokoro ONNX for English + Edge-TTS with Unicode script detection for Hindi, Tamil, Telugu, Bengali, Marathi, Gujarati, Kannada, Malayalam, and Punjabi.
4. **Windows Hardware & System Control**: Uses `psutil` and PowerShell `Get-CimInstance` (no deprecated `wmic`), plus volume, media keys, and process management.

---

## Setup & Installation

### 1. Prerequisites
- Python 3.10+
- Git

### 2. Clone Repository
```bash
git clone https://github.com/Aryan-Ashima-Swain/ARBHI_Personal_Assistant.git
cd ARBHI_Personal_Assistant
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Download Kokoro Voice Models (for offline English TTS)
Download `kokoro-v1.0.onnx` and `voices-v1.0.bin` from the [kokoro-onnx releases](https://github.com/thewh1teagle/kokoro-onnx/releases) and place them in the project root directory. (If omitted, ARBHI automatically falls back to Edge-TTS / `pyttsx3`.)

### 5. Configure Credentials
Copy `.env.example` to `.env` and set your API key:
```ini
GEMINI_API_KEY=AIzaSyYourGeminiApiKeyHere
ARBHI_PRIMARY_MODEL=gemini
```
*(For IMAP mail, set `ARBHI_MAIL_EMAIL` and `ARBHI_MAIL_PASSWORD` or store your app password in system `keyring` under service `arbhi_mail_imap`.)*

---

## Running ARBHI

**Voice mode:**
```bash
python -m arbhi
```
*(or `python arbhi_master.py`)*

**Text mode (no microphone required):**
```bash
python -m arbhi --text
```

**Run tests:**
```bash
pytest
```
