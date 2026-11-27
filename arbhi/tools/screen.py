"""Live screen capture and vision analysis tool."""

from __future__ import annotations

import logging
import os
import tempfile
from PIL import ImageGrab

from arbhi.config import ArbhiConfig

logger = logging.getLogger("arbhi.tools.screen")


def analyze_live_screen(question: str, config: ArbhiConfig) -> str:
    """Capture the current screen and answer a question about it using Gemini or Ollama vision.

    Args:
        question: What to inspect or describe on the screen.
        config: ARBHI runtime configuration.
    """
    prompt = question.strip() or "Describe what is currently on my screen."
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
    tmp_path = tmp.name
    tmp.close()

    try:
        screenshot = ImageGrab.grab()
        screenshot.save(tmp_path)

        if config.gemini_api_key:
            try:
                from google import genai
                from google.genai import types

                client = genai.Client(api_key=config.gemini_api_key)
                with open(tmp_path, "rb") as fh:
                    img_bytes = fh.read()
                resp = client.models.generate_content(
                    model=config.gemini_model,
                    contents=[
                        types.Part.from_bytes(data=img_bytes, mime_type="image/png"),
                        prompt,
                    ],
                )
                if resp and resp.text:
                    return f"Screen analysis: {resp.text.strip()}"
            except Exception as exc:
                logger.warning("Gemini vision failed, trying Ollama fallback: %s", exc)

        try:
            import ollama

            res = ollama.generate(
                model=config.ollama_vision_model,
                prompt=prompt,
                images=[tmp_path],
            )
            return f"Screen analysis: {res['response'].strip()}"
        except Exception as exc:
            logger.warning("Ollama vision failed: %s", exc)
            return "Vision engine is currently unavailable."
    except Exception as exc:
        logger.error("Screen capture failed: %s", exc)
        return f"Error capturing screen: {exc}"
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
