"""Windows system control tools (time, volume, media keys, process management, lock)."""

from __future__ import annotations

import ctypes
import logging
import subprocess
from datetime import datetime
import psutil

logger = logging.getLogger("arbhi.tools.system")

# Virtual-key codes for Windows media & volume keys
_VK_CODES = {
    "volume_mute": 0xAD,
    "volume_down": 0xAE,
    "volume_up": 0xAF,
    "media_next": 0xB0,
    "media_prev": 0xB1,
    "media_stop": 0xB2,
    "media_play_pause": 0xB3,
}


def _send_vk(vk_code: int, presses: int = 1) -> None:
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    for _ in range(presses):
        user32.keybd_event(vk_code, 0, 0, 0)
        user32.keybd_event(vk_code, 0, 2, 0)


def get_current_time() -> str:
    """Return the current local date and time."""
    now = datetime.now()
    return now.strftime("It is %I:%M %p on %A, %B %d, %Y.")


def control_volume(action: str, steps: int = 5) -> str:
    """Adjust system audio volume on Windows.

    Args:
        action: One of 'up', 'down', or 'mute'.
        steps: Number of volume steps for 'up' or 'down' (default 5).
    """
    act = action.lower().strip()
    steps = max(1, min(int(steps), 25))
    if act == "mute":
        _send_vk(_VK_CODES["volume_mute"], 1)
        return "Toggled mute."
    if act == "up":
        _send_vk(_VK_CODES["volume_up"], steps)
        return f"Increased volume by {steps} steps."
    if act == "down":
        _send_vk(_VK_CODES["volume_down"], steps)
        return f"Decreased volume by {steps} steps."
    return "Unsupported volume action. Use 'up', 'down', or 'mute'."


def control_media(action: str) -> str:
    """Control media playback on Windows.

    Args:
        action: One of 'play_pause', 'next', 'previous', or 'stop'.
    """
    mapping = {
        "play_pause": "media_play_pause",
        "play": "media_play_pause",
        "pause": "media_play_pause",
        "next": "media_next",
        "previous": "media_prev",
        "prev": "media_prev",
        "stop": "media_stop",
    }
    key = mapping.get(action.lower().strip())
    if not key:
        return "Unsupported media action. Use 'play_pause', 'next', 'previous', or 'stop'."
    _send_vk(_VK_CODES[key], 1)
    return f"Sent media command: {action}."


def close_app(process_name: str) -> str:
    """Terminate running processes matching a given executable name (e.g. 'notepad.exe').

    Args:
        process_name: Executable name such as 'notepad.exe' or 'calc.exe'.
    """
    target = process_name.lower().strip()
    if not target.endswith(".exe"):
        target += ".exe"

    closed = 0
    for proc in psutil.process_iter(["name"]):
        try:
            if (proc.info.get("name") or "").lower() == target:
                proc.terminate()
                closed += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    if closed:
        return f"Closed {closed} instance(s) of {target}."
    return f"No running process found matching '{target}'."


def shutdown_or_lock(action: str) -> str:
    """Lock the Windows workstation or initiate shutdown/restart (dangerous tier).

    Args:
        action: One of 'lock', 'shutdown', or 'restart'.
    """
    act = action.lower().strip()
    if act == "lock":
        ctypes.windll.user32.LockWorkStation()  # type: ignore[attr-defined]
        return "Workstation locked."
    if act == "shutdown":
        subprocess.run(["shutdown", "/s", "/t", "10"], check=False, shell=False)
        return "Shutdown scheduled in 10 seconds."
    if act == "restart":
        subprocess.run(["shutdown", "/r", "/t", "10"], check=False, shell=False)
        return "Restart scheduled in 10 seconds."
    return "Unsupported action. Use 'lock', 'shutdown', or 'restart'."
