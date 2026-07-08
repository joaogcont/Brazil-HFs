"""SQLite-backed dedup state and per-fund health tracking."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

from models import Document

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY,
    fund TEXT NOT NULL,
    title TEXT NOT NULL,
    ref TEXT NOT NULL UNIQUE,
    content_hash TEXT,
    kind TEXT NOT NULL,
    published_at TEXT,
    first_seen TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fund_status (
    fund TEXT PRIMARY KEY,
    first_checked_at TEXT,
    last_checked_at TEXT,
    last_item_at TEXT,
    last_stale_alert_at TEXT
);
"""


def utcnow() -> datetime:
    return datetime.now(UTC)


class Store:
    def __init__(self, path: str | Path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.executescript(SCHEMA)

    def is_new(self, ref: str, content_hash: str | None = None) -> bool:
        """True if neither this ref nor this content hash has been seen before."""
        if self.conn.execute("SELECT 1 FROM items WHERE ref = ?", (ref,)).fetchone():
            return False
        if content_hash and self.conn.execute(
            "SELECT 1 FROM items WHERE content_hash = ?", (content_hash,)
        ).fetchone():
            return False
        return True

    def add(self, doc: Document, content_hash: str | None = None) -> None:
        now = utcnow().isoformat()
        self.conn.execute(
            "INSERT OR IGNORE INTO items"
            " (fund, title, ref, content_hash, kind, published_at, first_seen)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                doc.fund,
                doc.title,
                doc.ref,
                content_hash,
                doc.kind,
                doc.published_at.isoformat() if doc.published_at else None,
                now,
            ),
        )
        self.conn.execute(
            "INSERT INTO fund_status (fund, last_item_at) VALUES (?, ?)"
            " ON CONFLICT(fund) DO UPDATE SET last_item_at = excluded.last_item_at",
            (doc.fund, now),
        )
        self.conn.commit()

    def touch_check(self, fund: str) -> None:
        """Record that this fund's source was successfully polled just now."""
        now = utcnow().isoformat()
        self.conn.execute(
            "INSERT INTO fund_status (fund, first_checked_at, last_checked_at) VALUES (?, ?, ?)"
            " ON CONFLICT(fund) DO UPDATE SET"
            "  first_checked_at ="
            "   COALESCE(fund_status.first_checked_at, excluded.first_checked_at),"
            "  last_checked_at = excluded.last_checked_at",
            (fund, now, now),
        )
        self.conn.commit()

    def stale_funds(self, days: int = 45, realert_days: int = 7) -> list[str]:
        """Funds tracked for `days`+ with no new items — likely broken adapters.

        Funds already alerted within `realert_days` are excluded to avoid spam.
        """
        cutoff = (utcnow() - timedelta(days=days)).isoformat()
        realert_cutoff = (utcnow() - timedelta(days=realert_days)).isoformat()
        rows = self.conn.execute(
            "SELECT fund FROM fund_status"
            " WHERE COALESCE(last_item_at, first_checked_at) < ?"
            "  AND (last_stale_alert_at IS NULL OR last_stale_alert_at < ?)"
            " ORDER BY fund",
            (cutoff, realert_cutoff),
        ).fetchall()
        return [r[0] for r in rows]

    def mark_alerted(self, fund: str) -> None:
        self.conn.execute(
            "UPDATE fund_status SET last_stale_alert_at = ? WHERE fund = ?",
            (utcnow().isoformat(), fund),
        )
        self.conn.commit()
