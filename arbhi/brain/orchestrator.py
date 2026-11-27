"""LLM Orchestrator: tool-calling loop with conversation history and Gemini/Ollama fallback."""

from __future__ import annotations

import logging
from collections import deque
from typing import Any

from arbhi.brain.memory import VectorMemory
from arbhi.brain.prompts import SYSTEM_PROMPT
from arbhi.config import ArbhiConfig
from arbhi.tools.registry import ToolRegistry

logger = logging.getLogger("arbhi.brain.orchestrator")


class Orchestrator:
    """Routes user utterances through an LLM with tool calling and turn history."""

    def __init__(self, config: ArbhiConfig, registry: ToolRegistry, memory: VectorMemory):
        self.config = config
        self.registry = registry
        self.memory = memory
        self.history: deque[dict[str, str]] = deque(maxlen=config.history_turns * 2)
        self._gemini_client = None
        self._gemini_chat = None
        self._init_gemini()

    def _init_gemini(self) -> None:
        if not self.config.gemini_api_key:
            return
        try:
            from google import genai
            from google.genai import types

            self._gemini_client = genai.Client(api_key=self.config.gemini_api_key)
            self._gemini_chat = self._gemini_client.chats.create(
                model=self.config.gemini_model,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    tools=self.registry.callables,
                ),
            )
            logger.info("Gemini orchestrator initialized (%s).", self.config.gemini_model)
        except Exception as exc:
            logger.warning("Failed to initialize Gemini client: %s", exc)
            self._gemini_client = None
            self._gemini_chat = None

    def reset_history(self) -> None:
        self.history.clear()
        self._init_gemini()

    def handle_turn(self, user_text: str) -> str:
        """Process one user turn through the primary LLM (with fallback) and return the reply."""
        text = user_text.strip()
        if not text:
            return ""

        reply = None
        if self.config.primary_model == "ollama":
            reply = self._run_ollama(text) or self._run_gemini(text)
        else:
            reply = self._run_gemini(text) or self._run_ollama(text)

        if not reply:
            return "My brain is offline right now. Please check your API key or Ollama service."

        self.history.append({"role": "user", "content": text})
        self.history.append({"role": "assistant", "content": reply})
        return reply

    def _run_gemini(self, user_text: str) -> str | None:
        if not self._gemini_chat:
            return None
        try:
            response = self._gemini_chat.send_message(user_text)
            if response and response.text:
                return response.text.strip()
        except Exception as exc:
            logger.warning("Gemini turn failed: %s", exc)
        return None

    def _run_ollama(self, user_text: str) -> str | None:
        try:
            import ollama
        except ImportError:
            return None

        messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(self.history)
        messages.append({"role": "user", "content": user_text})

        try:
            for _ in range(5):  # max tool-call iterations per turn
                resp = ollama.chat(
                    model=self.config.ollama_model,
                    messages=messages,
                    tools=self.registry.callables,
                )
                msg = resp.get("message", {})
                tool_calls = msg.get("tool_calls") or []
                if not tool_calls:
                    content = (msg.get("content") or "").strip()
                    return content or None

                messages.append(msg)
                for call in tool_calls:
                    fn_info = call.get("function", {})
                    name = fn_info.get("name", "")
                    args = fn_info.get("arguments") or {}
                    result = self.registry.execute_by_name(name, args)
                    messages.append({"role": "tool", "content": result})
        except Exception as exc:
            logger.warning("Ollama turn failed: %s", exc)
        return None
