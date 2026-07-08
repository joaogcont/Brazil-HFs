"""Telegram notifications. Without TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID set,
messages are logged instead of sent — that's the local dry-run mode."""

from __future__ import annotations

import logging
import os

import httpx

log = logging.getLogger(__name__)

KIND_EMOJI = {"letter": "\U0001f4c4", "podcast": "\U0001f399️", "article": "\U0001f4f0"}


def format_message(doc) -> str:
    emoji = KIND_EMOJI.get(doc.kind, "\U0001f4c4")
    lines = [f"{emoji} {doc.fund}: {doc.title}"]
    if doc.url:
        lines.append(doc.url)
    return "\n".join(lines)


def send(text: str) -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        log.info("[dry-run notify] %s", text.replace("\n", " | "))
        return
    resp = httpx.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
        timeout=30,
    )
    resp.raise_for_status()
