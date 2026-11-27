"""Unit tests for ARBHI safety policy, tools, audio cleaning/detection, and orchestrator."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from arbhi.audio.stt import normalize_spoken_command
from arbhi.audio.tts import clean_text_for_speech, detect_script_lang, split_sentences
from arbhi.audio.wake import is_interruption_word, is_wake_word_detected
from arbhi.brain.memory import VectorMemory
from arbhi.brain.orchestrator import Orchestrator
from arbhi.config import ArbhiConfig
from arbhi.safety.audit import AuditLogger
from arbhi.safety.permissions import PermissionManager
from arbhi.safety.policy import PolicyGate, Tier
from arbhi.tools.apps import open_system_app
from arbhi.tools.mail import get_mail_summary
from arbhi.tools.registry import ToolRegistry
from arbhi.tools.web import open_website_search


class TestSafetyPolicy(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.audit = AuditLogger(self.root / "audit.log")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_tiers_and_audit_logging(self) -> None:
        perms = PermissionManager(self.root / "perms.json", confirm_fn=lambda a, t, h: "no")
        gate = PolicyGate(perms, self.audit)

        allowed, _ = gate.authorize("get_weather", {"city": "Delhi"})
        self.assertTrue(allowed)
        self.assertEqual(gate.get_tier("get_weather"), Tier.SAFE)

        allowed_file, _ = gate.authorize("read_local_file", {"file_path": str(self.root / "a.txt")})
        self.assertFalse(allowed_file)
        self.assertEqual(gate.get_tier("read_local_file"), Tier.ASK_FIRST)

        allowed_danger, _ = gate.authorize("shutdown_or_lock", {"action": "shutdown"})
        self.assertFalse(allowed_danger)
        self.assertEqual(gate.get_tier("shutdown_or_lock"), Tier.DANGEROUS)

        lines = (self.root / "audit.log").read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(len(lines), 3)
        self.assertEqual(json.loads(lines[0])["decision"], "allow")
        self.assertEqual(json.loads(lines[1])["decision"], "deny")

    def test_scoped_permission_grant(self) -> None:
        perms = PermissionManager(self.root / "perms.json", confirm_fn=lambda a, t, h: "yes_scoped")
        target = self.root / "docs" / "note.txt"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("hi", encoding="utf-8")

        self.assertTrue(perms.request_path_permission("Read", str(target)))
        # Second file in same folder is now allowed without prompting
        perms.confirm_fn = lambda a, t, h: "no"
        self.assertTrue(perms.is_path_allowed(str(self.root / "docs" / "other.txt")))
        # Sibling folder is NOT allowed
        self.assertFalse(perms.is_path_allowed(str(self.root / "secret" / "x.txt")))


class TestAudioFixes(unittest.TestCase):
    def test_tts_preserves_indic_vowel_signs_and_symbols(self) -> None:
        hindi = "**नमस्ते बॉस!** मैं अर्भी हूँ। 😊"
        cleaned = clean_text_for_speech(hindi)
        self.assertEqual(cleaned, "नमस्ते बॉस! मैं अर्भी हूँ।")

        weather = "Weather: 28°C, 70% humidity."
        self.assertEqual(clean_text_for_speech(weather), "Weather: 28°C, 70% humidity.")

    def test_script_detection(self) -> None:
        self.assertEqual(detect_script_lang("Hello boss"), "en")
        self.assertEqual(detect_script_lang("नमस्ते बॉस"), "hi")
        self.assertEqual(detect_script_lang("வணக்கம்"), "ta")
        self.assertEqual(detect_script_lang("నమస్కారం"), "te")

    def test_sentence_splitting(self) -> None:
        self.assertEqual(
            split_sentences("First sentence. Second sentence! Third?"),
            ["First sentence.", "Second sentence!", "Third?"],
        )

    def test_stt_does_not_mangle_hindi_abhi(self) -> None:
        self.assertEqual(normalize_spoken_command("abhi chrome kholo"), "abhi chrome kholo")
        self.assertEqual(normalize_spoken_command("search python on yt"), "search python on youtube")

    def test_wake_word_strictness(self) -> None:
        self.assertTrue(is_wake_word_detected("wake up boss here"))
        self.assertTrue(is_wake_word_detected("hey arbhi"))
        self.assertFalse(is_wake_word_detected("I am here boss"))
        self.assertTrue(is_interruption_word("arbhi stop now"))


class TestToolsAndOrchestrator(unittest.TestCase):
    def test_app_allowlist_blocks_injection(self) -> None:
        res = open_system_app("calc & whoami")
        self.assertIn("not in the allow-list", res)

    @patch("arbhi.tools.web.webbrowser.open")
    def test_web_search_url_encodes_safely(self, mock_open: MagicMock) -> None:
        res = open_website_search("google", "cats & dogs")
        self.assertIn("Searching google", res)
        mock_open.assert_called_once_with("https://www.google.com/search?q=cats+%26+dogs")

    def test_mail_unconfigured_does_not_return_fake_inbox(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            res = get_mail_summary(Path(td) / "missing.json")
            self.assertIn("Mail is not configured", res)
            self.assertNotIn("GitHub Notifications", res)

    def test_orchestrator_offline_message(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = ArbhiConfig(
                root_dir=root,
                gemini_api_key="",
                permissions_file=root / "perms.json",
                audit_log_file=root / "audit.log",
                memory_file=root / "mem.json",
                mail_config_file=root / "mail.json",
            )
            audit = AuditLogger(cfg.audit_log_file)
            perms = PermissionManager(cfg.permissions_file, confirm_fn=lambda a, t, h: "no")
            policy = PolicyGate(perms, audit)
            mem = VectorMemory(cfg.memory_file)
            reg = ToolRegistry(cfg, policy, mem)
            orch = Orchestrator(cfg, reg, mem)

            with patch.object(orch, "_run_ollama", return_value=None):
                reply = orch.handle_turn("hello")
            self.assertIn("brain is offline", reply.lower())


if __name__ == "__main__":
    unittest.main()
