"""Local file read/write tools (permission-gated by PolicyGate)."""

from __future__ import annotations

import os


def read_local_file(file_path: str) -> str:
    """Read text content from a local file path (up to 4000 characters).

    Args:
        file_path: Absolute or relative path to the file to read.
    """
    real_path = os.path.realpath(os.path.abspath(file_path))
    try:
        with open(real_path, "r", encoding="utf-8", errors="ignore") as fh:
            content = fh.read(4000)
        return f"Content of {real_path}:\n{content}"
    except OSError as exc:
        return f"Error reading '{real_path}': {exc}"


def write_local_file(file_path: str, content: str) -> str:
    """Write text content to a local file path.

    Args:
        file_path: Destination file path.
        content: Text content to write.
    """
    real_path = os.path.realpath(os.path.abspath(file_path))
    try:
        os.makedirs(os.path.dirname(real_path), exist_ok=True)
        with open(real_path, "w", encoding="utf-8") as fh:
            fh.write(content)
        return f"Successfully wrote {len(content)} characters to {real_path}."
    except OSError as exc:
        return f"Error writing '{real_path}': {exc}"
