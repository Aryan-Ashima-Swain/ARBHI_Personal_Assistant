"""Scoped path permissions with expiry and GUI/voice confirmation."""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path
from typing import Callable

logger = logging.getLogger("arbhi.safety.permissions")

DEFAULT_GRANT_TTL_SECONDS = 24 * 3600  # 24 hours


class PermissionManager:
    """Manages scoped, expiring path grants without global allow-all flags."""

    def __init__(
        self,
        permissions_file: Path,
        confirm_fn: Callable[[str, str, bool], str] | None = None,
    ):
        self.permissions_file = Path(permissions_file)
        self.confirm_fn = confirm_fn or self._gui_confirm

    def _load(self) -> dict:
        if not self.permissions_file.exists():
            return {"scoped_grants": []}
        try:
            data = json.loads(self.permissions_file.read_text(encoding="utf-8"))
            # Migrate/drop legacy always_allow_all and unscoped whitelisted_paths
            grants = data.get("scoped_grants", [])
            now = time.time()
            active = [g for g in grants if g.get("expires_at", 0) > now]
            return {"scoped_grants": active}
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Could not read permissions file: %s", exc)
            return {"scoped_grants": []}

    def _save(self, data: dict) -> None:
        try:
            self.permissions_file.parent.mkdir(parents=True, exist_ok=True)
            self.permissions_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError as exc:
            logger.error("Could not save permissions file: %s", exc)

    @staticmethod
    def _resolve(target_path: str) -> str:
        return os.path.realpath(os.path.abspath(target_path))

    def is_path_allowed(self, target_path: str) -> bool:
        target_real = self._resolve(target_path)
        data = self._load()
        for grant in data.get("scoped_grants", []):
            root_real = self._resolve(grant["path"])
            if target_real == root_real or target_real.startswith(root_real + os.sep):
                return True
        return False

    def request_path_permission(self, action: str, target_path: str, high_risk: bool = False) -> bool:
        target_real = self._resolve(target_path)
        if self.is_path_allowed(target_real):
            return True

        choice = self.confirm_fn(action, target_real, high_risk)
        if choice == "yes":
            return True
        if choice == "yes_scoped":
            grant_root = target_real if os.path.isdir(target_real) else os.path.dirname(target_real)
            data = self._load()
            data["scoped_grants"].append(
                {
                    "path": grant_root,
                    "expires_at": time.time() + DEFAULT_GRANT_TTL_SECONDS,
                }
            )
            self._save(data)
            return True
        return False

    @staticmethod
    def _gui_confirm(action: str, target: str, high_risk: bool = False) -> str:
        """Display a topmost Tkinter dialog for explicit user confirmation."""
        import tkinter as tk

        result = {"choice": "no"}
        root = tk.Tk()
        root.title("ARBHI Security Permission Request")
        root.geometry("480x230")
        root.resizable(False, False)
        root.attributes("-topmost", True)

        tk.Label(
            root,
            text="ARBHI Security Prompt",
            font=("Arial", 12, "bold"),
            fg="#d93025" if high_risk else "#1a73e8",
        ).pack(pady=(15, 5))

        tk.Label(
            root,
            text=f"ARBHI is requesting permission to:\n[{action}]\n\nTarget: {target}",
            font=("Arial", 9),
            wraplength=440,
            justify="center",
        ).pack(pady=5)

        btn_frame = tk.Frame(root)
        btn_frame.pack(pady=15)

        def choose(val: str) -> None:
            result["choice"] = val
            root.destroy()

        tk.Button(
            btn_frame, text="Yes (Once)", width=12, bg="#4CAF50", fg="white",
            command=lambda: choose("yes"),
        ).grid(row=0, column=0, padx=5)

        tk.Button(
            btn_frame, text="No", width=10, bg="#f44336", fg="white",
            command=lambda: choose("no"),
        ).grid(row=0, column=1, padx=5)

        if not high_risk:
            tk.Button(
                btn_frame, text="Allow Folder (24h)", width=18, bg="#2196F3", fg="white",
                command=lambda: choose("yes_scoped"),
            ).grid(row=0, column=2, padx=5)

        root.protocol("WM_DELETE_WINDOW", lambda: choose("no"))
        root.mainloop()
        return result["choice"]
