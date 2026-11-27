"""Append-only JSONL audit logger for every tool call and policy decision."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger("arbhi.safety.audit")


class AuditLogger:
    """Records tool executions and authorization outcomes to a JSONL file."""

    def __init__(self, log_path: Path):
        self.log_path = Path(log_path)

    def record(
        self,
        tool_name: str,
        tier: str,
        decision: str,
        args: dict[str, Any] | None = None,
        detail: str = "",
    ) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tool": tool_name,
            "tier": tier,
            "decision": decision,
            "args": self._redact(args or {}),
            "detail": detail,
        }
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError as exc:
            logger.error("Failed to write audit log: %s", exc)

    @staticmethod
    def _redact(args: dict[str, Any]) -> dict[str, Any]:
        sensitive_keys = {"password", "token", "api_key", "secret"}
        return {
            k: ("***" if k.lower() in sensitive_keys else v)
            for k, v in args.items()
        }
