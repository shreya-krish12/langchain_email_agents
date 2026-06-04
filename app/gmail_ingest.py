"""Fetch recent emails from Gmail over IMAP and convert to EmailInput objects."""

import email
import imaplib
import os
import re
from email.header import decode_header

from dotenv import load_dotenv

from app.models import EmailInput

load_dotenv()

_IMAP_HOST = "imap.gmail.com"
_SIG_MARKERS = re.compile(
    r"^(-{2,}|_{2,}|Thanks[\.,]?|Regards[\.,]?|Best[\.,]?|Cheers[\.,]?|Sent from)",
    re.IGNORECASE | re.MULTILINE,
)


def _decode_str(value: str | bytes, charset: str | None = None) -> str:
    if isinstance(value, bytes):
        return value.decode(charset or "utf-8", errors="replace")
    return value


def _decode_header(raw: str) -> str:
    parts = decode_header(raw)
    return "".join(_decode_str(text, enc) for text, enc in parts)


def _plain_body(msg: email.message.Message) -> str:
    """Walk the MIME tree and return the first text/plain part."""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                payload = part.get_payload(decode=True)
                charset = part.get_content_charset() or "utf-8"
                return _decode_str(payload, charset)
        return ""
    payload = msg.get_payload(decode=True)
    charset = msg.get_content_charset() or "utf-8"
    return _decode_str(payload, charset)


def _strip_signature(body: str) -> str:
    """Cut everything from the first signature marker line onward."""
    match = _SIG_MARKERS.search(body)
    if match:
        return body[: match.start()].rstrip()
    return body.strip()


def fetch_recent_emails(n: int = 5) -> list[EmailInput]:
    """Connect to Gmail IMAP and return the N most recent INBOX messages.

    Raises RuntimeError if credentials are missing or the connection fails.
    """
    user = os.getenv("IMAP_USER", "")
    password = os.getenv("IMAP_APP_PASSWORD", "")

    if not user or not password:
        raise RuntimeError(
            "IMAP_USER and IMAP_APP_PASSWORD must be set in .env. "
            "See .env.example for instructions."
        )

    with imaplib.IMAP4_SSL(_IMAP_HOST) as conn:
        conn.login(user, password)
        conn.select("INBOX", readonly=True)

        _, data = conn.search(None, "ALL")
        all_ids = data[0].split()
        recent_ids = all_ids[-n:] if len(all_ids) >= n else all_ids

        results: list[EmailInput] = []
        for msg_id in reversed(recent_ids):
            _, raw = conn.fetch(msg_id, "(RFC822)")
            msg = email.message_from_bytes(raw[0][1])

            subject = _decode_header(msg.get("Subject", ""))
            body = _strip_signature(_plain_body(msg))
            results.append(EmailInput(subject=subject, body=body, thread_context=""))

    return results
