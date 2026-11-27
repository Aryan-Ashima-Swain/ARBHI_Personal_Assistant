"""Main entry point for ARBHI Personal Assistant (voice mode and --text CLI mode)."""

from __future__ import annotations

import argparse
import logging
import sys
import time

from arbhi.audio.stt import STTEngine
from arbhi.audio.tts import TTSEngine
from arbhi.audio.vad import create_recognizer
from arbhi.audio.wake import is_interruption_word, is_wake_word_detected
from arbhi.brain.memory import VectorMemory
from arbhi.brain.orchestrator import Orchestrator
from arbhi.config import ArbhiConfig, setup_logging
from arbhi.safety.audit import AuditLogger
from arbhi.safety.permissions import PermissionManager
from arbhi.safety.policy import PolicyGate
from arbhi.tools.registry import ToolRegistry

logger = logging.getLogger("arbhi.main")


def build_assistant(config: ArbhiConfig | None = None) -> tuple[ArbhiConfig, Orchestrator, TTSEngine]:
    """Wire together config, safety layer, memory, tools, orchestrator, and TTS."""
    cfg = config or ArbhiConfig.from_env()
    audit = AuditLogger(cfg.audit_log_file)
    perms = PermissionManager(cfg.permissions_file)
    policy = PolicyGate(permissions=perms, audit=audit)
    memory = VectorMemory(cfg.memory_file, embed_model=cfg.ollama_embed_model)
    registry = ToolRegistry(cfg, policy, memory)
    orchestrator = Orchestrator(cfg, registry, memory)
    tts = TTSEngine(cfg.kokoro_model_path, cfg.kokoro_voices_path)
    return cfg, orchestrator, tts


def run_text_mode(orchestrator: Orchestrator) -> None:
    """Interactive text REPL for testing without a microphone."""
    print("ARBHI Text Mode ready. Type 'exit' or 'quit' to stop.")
    while True:
        try:
            user_text = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting ARBHI.")
            break
        if not user_text:
            continue
        if user_text.lower() in ("exit", "quit"):
            break
        reply = orchestrator.handle_turn(user_text)
        print(f"ARBHI: {reply}")


def run_voice_mode(cfg: ArbhiConfig, orchestrator: Orchestrator, tts: TTSEngine) -> None:
    """Continuous half-duplex voice loop with wake/sleep and LLM tool calling."""
    import speech_recognition as sr

    stt = STTEngine(cfg)
    recognizer = create_recognizer(pause_threshold=0.7)
    is_awake = False

    print("\n=======================================================")
    print("      PROJECT ARBHI 2.0 - AI PERSONAL ASSISTANT        ")
    print("=======================================================")
    print(f"Primary LLM : {cfg.primary_model} ({cfg.gemini_model} / {cfg.ollama_model})")
    print(f"Whisper STT : {cfg.whisper_model} on {cfg.whisper_device}/{cfg.whisper_compute_type}")
    print("Wake Command: 'Wake up boss here' or 'Hey ARBHI'")
    print("Status      : STANDBY")
    print("-------------------------------------------------------\n")

    tts.speak_blocking("Arbhi core engine loaded. Standing by for wake command.")

    with sr.Microphone() as source:
        logger.info("Calibrating ambient noise...")
        recognizer.adjust_for_ambient_noise(source, duration=1.0)
        logger.info("Microphone ready.")

        while True:
            try:
                if tts.is_speaking:
                    time.sleep(0.1)
                    continue

                time_limit = 12 if is_awake else 6
                audio = recognizer.listen(source, timeout=3, phrase_time_limit=time_limit)
                user_text = stt.transcribe(audio, recognizer=recognizer)
                if not user_text:
                    continue

                print(f"\nUser: {user_text}")

                if is_interruption_word(user_text) and tts.is_speaking:
                    tts.stop()
                    continue

                if not is_awake:
                    if is_wake_word_detected(user_text):
                        is_awake = True
                        reply = "Online. How can I help?"
                        print(f"ARBHI: {reply}")
                        tts.speak_blocking(reply)
                    continue

                if any(p in user_text for p in ("go to sleep", "sleep mode", "standby")):
                    is_awake = False
                    reply = "Entering standby mode."
                    print(f"ARBHI: {reply}")
                    tts.speak_blocking(reply)
                    continue

                reply = orchestrator.handle_turn(user_text)
                print(f"ARBHI: {reply}")
                tts.speak_blocking(reply)

            except sr.WaitTimeoutError:
                continue
            except sr.UnknownValueError:
                continue
            except KeyboardInterrupt:
                tts.stop()
                print("\nShutting down ARBHI.")
                break
            except Exception as exc:
                logger.exception("Voice loop error: %s", exc)
                time.sleep(0.5)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ARBHI Personal Assistant")
    parser.add_argument("--text", action="store_true", help="Run in interactive text mode without mic")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")
    args = parser.parse_args(argv)

    setup_logging(logging.DEBUG if args.debug else logging.INFO)
    cfg, orchestrator, tts = build_assistant()

    if args.text:
        run_text_mode(orchestrator)
    else:
        run_voice_mode(cfg, orchestrator, tts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
