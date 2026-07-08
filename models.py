"""Core data types shared by all ingestion paths."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Document:
    """A single publication from a fund: letter, podcast episode, or article."""

    fund: str
    title: str
    ref: str  # canonical dedup key: URL for web/RSS items, Message-ID for email
    kind: str  # "letter" | "podcast" | "article"
    url: str | None = None
    published_at: datetime | None = None
    text: str | None = None  # extracted plain text, when available
    raw_path: str | None = None  # local path of the downloaded original (e.g. PDF)
