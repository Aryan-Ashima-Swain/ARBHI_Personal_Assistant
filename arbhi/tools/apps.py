"""Safe application launcher using an explicit allow-list (no shell=True)."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess

logger = logging.getLogger("arbhi.tools.apps")

APP_ALLOWLIST: dict[str, list[str]] = {
    "calculator": ["calc.exe"],
    "calc": ["calc.exe"],
    "notepad": ["notepad.exe"],
    "paint": ["mspaint.exe"],
    "mspaint": ["mspaint.exe"],
    "explorer": ["explorer.exe"],
    "file explorer": ["explorer.exe"],
    "cmd": ["cmd.exe"],
    "command prompt": ["cmd.exe"],
    "powershell": ["powershell.exe"],
    "terminal": ["wt.exe", "powershell.exe"],
    "task manager": ["taskmgr.exe"],
    "settings": ["ms-settings:"],
    "chrome": [
        "chrome.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ],
    "edge": [
        "msedge.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ],
}


def open_system_app(app_name: str) -> str:
    """Open an allow-listed Windows application safely without shell execution.

    Args:
        app_name: Common application name such as 'calculator', 'notepad', 'paint', 'chrome', 'edge', or 'explorer'.
    """
    key = app_name.lower().strip()
    candidates = APP_ALLOWLIST.get(key)
    if not candidates:
        supported = ", ".join(sorted(APP_ALLOWLIST.keys()))
        return f"Application '{app_name}' is not in the allow-list. Supported apps: {supported}."

    for target in candidates:
        try:
            if target.endswith(":"):
                os.startfile(target)  # type: ignore[attr-defined]
                return f"Opening {app_name}."
            if os.path.exists(target) or shutil.which(target):
                subprocess.Popen([target], shell=False)
                return f"Opening {app_name}."
        except OSError as exc:
            logger.warning("Failed candidate %s for %s: %s", target, app_name, exc)

    return f"Could not find executable for '{app_name}' on this system."
