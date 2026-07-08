"""Email ingestion: one dedicated mailbox subscribed to every fund's list.

Unlike web/RSS sources this is a single pass over the mailbox that maps
messages to funds by sender pattern (the `senders` list on each email-type
source in sources.yaml). Highest coverage of all paths — many funds only
distribute letters by email.

Requires IMAP_HOST / IMAP_USER / IMAP_PASSWORD in the environment. For a
dedicated Gmail account use an app password and host imap.gmail.com.
"""

from __future__ import annotations

import email
import email.policy
import email.utils
import imaplib
import logging
import os
from datetime import UTC, datetime, timedelta

from bs4 import BeautifulSoup

import extract
from models import Document
from registry import Source

log = logging.getLogger(__name__)

ENV_VARS = ("IMAP_HOST", "IMAP_USER", "IMAP_PASSWORD")
LOOKBACK_DAYS = 35  # letters are monthly; one cycle plus slack is enough


def configured() -> bool:
    return all(os.environ.get(v) for v in ENV_VARS)


def _match(sender: str, sources: list[Source]) -> Source | None:
    sender = sender.lower()
    for source in sources:
        if any(pattern.lower() in sender for pattern in source.senders):
            return source
    return None


def _body_text(msg: email.message.EmailMessage) -> str | None:
    body = msg.get_body(preferencelist=("plain", "html"))
    if body is None:
        return None
    content = body.get_content()
    if body.get_content_type() == "text/html":
        content = BeautifulSoup(content, "html.parser").get_text("\n", strip=True)
    return content or None


def _attachment_text(msg: email.message.EmailMessage) -> str | None:
    """Letters frequently arrive as PDF attachments; extract their text too."""
    chunks = []
    for part in msg.iter_attachments():
        if part.get_content_type() == "application/pdf":
            try:
                chunks.append(extract.pdf_text(part.get_content()))
            except Exception:
                log.warning("failed to extract PDF attachment %r", part.get_filename())
    return "\n\n".join(chunks) or None


def fetch_all(sources: list[Source]) -> list[Document]:
    conn = imaplib.IMAP4_SSL(os.environ["IMAP_HOST"])
    try:
        conn.login(os.environ["IMAP_USER"], os.environ["IMAP_PASSWORD"])
        conn.select("INBOX", readonly=True)
        since = (datetime.now(UTC) - timedelta(days=LOOKBACK_DAYS)).strftime("%d-%b-%Y")
        _, data = conn.search(None, f"(SINCE {since})")
        docs = []
        for num in data[0].split():
            _, msg_data = conn.fetch(num, "(RFC822)")
            msg = email.message_from_bytes(msg_data[0][1], policy=email.policy.default)
            source = _match(msg.get("From", ""), sources)
            if source is None:
                continue
            date = msg.get("Date")
            text_parts = [t for t in (_body_text(msg), _attachment_text(msg)) if t]
            docs.append(
                Document(
                    fund=source.fund,
                    title=msg.get("Subject") or "(no subject)",
                    ref=msg.get("Message-ID") or f"imap:{num.decode()}",
                    kind=source.kind,
                    published_at=email.utils.parsedate_to_datetime(date) if date else None,
                    text="\n\n".join(text_parts) or None,
                )
            )
        return docs
    finally:
        conn.logout()
