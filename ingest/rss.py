"""RSS/Atom ingestion — the most reliable path. Covers podcasts and fund blogs."""

from __future__ import annotations

from datetime import UTC, datetime

import feedparser

from adapters.base import Adapter
from models import Document


def _entry_date(entry) -> datetime | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed:
        return None
    return datetime(*parsed[:6], tzinfo=UTC)


class RssAdapter(Adapter):
    def fetch(self) -> list[Document]:
        feed = feedparser.parse(self.source.url)
        if feed.bozo and not feed.entries:
            raise RuntimeError(f"{self.source.fund}: feed unreadable: {feed.bozo_exception}")
        docs = []
        for entry in feed.entries:
            link = entry.get("link") or entry.get("id")
            if not link:
                continue
            docs.append(
                Document(
                    fund=self.source.fund,
                    title=entry.get("title") or link,
                    ref=link,
                    url=link,
                    kind=self.source.kind,
                    published_at=_entry_date(entry),
                    text=entry.get("summary"),
                )
            )
        return docs
