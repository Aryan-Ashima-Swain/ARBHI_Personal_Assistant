"""IMAP mail reader using keyring (no plaintext password storage, no fake inbox)."""

from __future__ import annotations

import email
import imaplib
import json
import logging
import os
from pathlib import Path

logger = logging.getLogger("arbhi.tools.mail")

KEYRING_SERVICE = "arbhi_mail_imap"


def _get_mail_credentials(config_path: Path) -> tuple[str, str, str] | None:
    """Return (imap_server, email_addr, password) from env/keyring/config, or None."""
    env_email = os.getenv("ARBHI_MAIL_EMAIL", "").strip()
    env_pass = os.getenv("ARBHI_MAIL_PASSWORD", "").strip()
    env_server = os.getenv("ARBHI_MAIL_IMAP", "imap.gmail.com").strip()
    if env_email and env_pass:
        return env_server, env_email, env_pass

    if not config_path.exists():
        return None

    try:
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Could not parse mail config: %s", exc)
        return None

    addr = cfg.get("email", "").strip()
    server = cfg.get("imap_server", "imap.gmail.com").strip()
    if not addr:
        return None

    password = ""
    try:
        import keyring

        password = keyring.get_password(KEYRING_SERVICE, addr) or ""
    except Exception:
        pass

    if not password:
        password = cfg.get("password", "")
        if password:
            logger.warning(
                "Mail password found in plaintext JSON; please store it in keyring or ARBHI_MAIL_PASSWORD."
            )

    if not password:
        return None
    return server, addr, password


def get_mail_summary(config_path: Path, limit: int = 5) -> str:
    """Fetch recent unread email subjects and senders from configured IMAP inbox.

    Args:
        config_path: Path to mail configuration JSON.
        limit: Maximum number of unread emails to summarize.
    """
    creds = _get_mail_credentials(config_path)
    if not creds:
        return (
            "Mail is not configured. Set ARBHI_MAIL_EMAIL and ARBHI_MAIL_PASSWORD "
            "(or store your app password in system keyring for service 'arbhi_mail_imap')."
        )

    server, addr, password = creds
    try:
        mail = imaplib.IMAP4_SSL(server)
        mail.login(addr, password)
        mail.select("inbox")
        _, data = mail.search(None, "UNSEEN")
        mail_ids = data[0].split()[-max(1, min(limit, 10)):]

        summaries = []
        for m_id in mail_ids:
            _, msg_data = mail.fetch(m_id, "(RFC822)")
            for part in msg_data:
                if isinstance(part, tuple):
                    msg = email.message_from_bytes(part[1])
                    summaries.append(f"From: {msg.get('from', '?')} | Subject: {msg.get('subject', '(no subject)')}")
        mail.logout()
        if summaries:
            return "Unread emails:\n" + "\n".join(summaries)
        return "No unread emails in your inbox."
    except Exception as exc:
        logger.error("IMAP connection failed: %s", exc)
        return f"Failed to connect to IMAP server: {exc}"
