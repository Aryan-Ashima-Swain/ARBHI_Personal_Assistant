"""Central configuration, logging setup, and environment loading for ARBHI."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure structured logging to console and rotating/append file."""
    log_path = ROOT_DIR / "arbhi.log"
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_path, encoding="utf-8"),
        ],
        force=True,
    )
    return logging.getLogger("arbhi")


def _load_legacy_api_file(path: Path) -> str:
    """Read legacy ARBHI_API.txt if env vars are not set."""
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _detect_whisper_device(requested: str) -> tuple[str, str]:
    """Resolve Whisper device and compute_type from preference and CUDA availability."""
    pref = requested.lower().strip()
    if pref in ("auto", "cuda"):
        try:
            import torch

            if torch.cuda.is_available():
                return "cuda", "float16"
        except Exception:
            pass
        if pref == "cuda":
            logging.getLogger("arbhi.config").warning(
                "CUDA requested for Whisper but unavailable; falling back to CPU int8."
            )
    return "cpu", "int8"


@dataclass
class ArbhiConfig:
    """Runtime configuration for ARBHI."""

    root_dir: Path = ROOT_DIR
    gemini_api_key: str = ""
    nvidia_api_key: str = ""
    primary_model: str = "gemini"
    gemini_model: str = "gemini-2.5-flash"
    ollama_model: str = "gemma4:e2b"
    ollama_vision_model: str = "llama3.2-vision"
    ollama_embed_model: str = "nomic-embed-text"

    whisper_model: str = "small"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    whisper_beam_size: int = 1

    kokoro_model_path: Path = field(default_factory=lambda: ROOT_DIR / "kokoro-v1.0.onnx")
    kokoro_voices_path: Path = field(default_factory=lambda: ROOT_DIR / "voices-v1.0.bin")

    permissions_file: Path = field(default_factory=lambda: ROOT_DIR / "arbhi_permissions.json")
    audit_log_file: Path = field(default_factory=lambda: ROOT_DIR / "arbhi_audit.log")
    memory_file: Path = field(default_factory=lambda: ROOT_DIR / "arbhi_memory.json")
    mail_config_file: Path = field(default_factory=lambda: ROOT_DIR / "arbhi_mail_config.json")

    history_turns: int = 10

    @classmethod
    def from_env(cls) -> "ArbhiConfig":
        """Build configuration from environment variables and legacy fallback files."""
        gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        nvidia_key = os.getenv("NVIDIA_API_KEY", "").strip()

        if not gemini_key and not nvidia_key:
            legacy_key = _load_legacy_api_file(ROOT_DIR / "ARBHI_API.txt")
            if legacy_key.startswith("nvapi-"):
                nvidia_key = legacy_key
            elif legacy_key:
                gemini_key = legacy_key

        device, compute_type = _detect_whisper_device(os.getenv("ARBHI_WHISPER_DEVICE", "auto"))

        return cls(
            gemini_api_key=gemini_key,
            nvidia_api_key=nvidia_key,
            primary_model=os.getenv("ARBHI_PRIMARY_MODEL", "gemini").lower().strip(),
            gemini_model=os.getenv("ARBHI_GEMINI_MODEL", "gemini-2.5-flash").strip(),
            ollama_model=os.getenv("ARBHI_OLLAMA_MODEL", "gemma4:e2b").strip(),
            ollama_vision_model=os.getenv("ARBHI_OLLAMA_VISION_MODEL", "llama3.2-vision").strip(),
            ollama_embed_model=os.getenv("ARBHI_OLLAMA_EMBED_MODEL", "nomic-embed-text").strip(),
            whisper_model=os.getenv("ARBHI_WHISPER_MODEL", "small").strip(),
            whisper_device=device,
            whisper_compute_type=compute_type,
            whisper_beam_size=int(os.getenv("ARBHI_WHISPER_BEAM_SIZE", "1")),
        )
