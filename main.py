"""Orchestrator: poll every enabled source, dedup, enrich, notify, and flag
sources that have gone silent (broken adapters rot quietly — see stale check).

Run with: python main.py
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

import httpx

import extract
import notify
from adapters import build_adapter
from adapters.base import USER_AGENT
from ingest import email as email_ingest
from models import Document
from registry import load_sources
from store import Store

log = logging.getLogger("brazil_hfs")

RAW_DIR = Path(os.environ.get("BRAZIL_HFS_RAW_DIR", "data/raw"))


def _safe_filename(url: str) -> str:
    name = urlsplit(url).path.rsplit("/", 1)[-1] or "document.pdf"
    return re.sub(r"[^\w.\-]", "_", name)


def enrich(doc: Document) -> str | None:
    """Download PDF payloads, save the original, extract text.

    Returns a content hash used to catch the same letter republished under a
    different URL. Failures are non-fatal: the item still gets stored and
    notified, just without text.
    """
    if doc.text:
        return hashlib.sha256(doc.text.encode()).hexdigest()
    if doc.url and doc.url.lower().split("?")[0].endswith(".pdf"):
        try:
            resp = httpx.get(
                doc.url, timeout=60, follow_redirects=True, headers={"User-Agent": USER_AGENT}
            )
            resp.raise_for_status()
            data = resp.content
            path = RAW_DIR / doc.fund / _safe_filename(doc.url)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            doc.raw_path = str(path)
            doc.text = extract.pdf_text(data)
            return hashlib.sha256(data).hexdigest()
        except Exception:
            log.warning("enrich failed for %s", doc.url, exc_info=True)
    return None


def process(docs: list[Document], store: Store) -> int:
    """Store and notify whatever is new. Returns the number of new items."""
    new = 0
    for doc in docs:
        if not store.is_new(doc.ref):
            continue
        content_hash = enrich(doc)
        if content_hash and not store.is_new(doc.ref, content_hash):
            continue
        store.add(doc, content_hash)
        notify.send(notify.format_message(doc))
        new += 1
    return new


def run(args: argparse.Namespace) -> None:
    sources = [s for s in load_sources(args.sources) if s.enabled]
    store = Store(args.db)

    for source in sources:
        if source.type == "email":
            continue
        try:
            docs = build_adapter(source).fetch()
        except Exception:
            log.exception("adapter failed: %s", source.fund)
            continue
        store.touch_check(source.fund)
        log.info("%s: %d new item(s)", source.fund, process(docs, store))

    email_sources = [s for s in sources if s.type == "email"]
    if email_sources and not email_ingest.configured():
        log.warning("IMAP not configured; skipping %d email source(s)", len(email_sources))
    elif email_sources:
        try:
            docs = email_ingest.fetch_all(email_sources)
            for source in email_sources:
                store.touch_check(source.fund)
            log.info("email: %d new item(s)", process(docs, store))
        except Exception:
            log.exception("email ingestion failed")

    stale = store.stale_funds(days=args.stale_days)
    if stale:
        notify.send(
            f"⚠️ No new items in {args.stale_days}+ days from: "
            f"{', '.join(stale)}. Adapters may be silently broken — check sources.yaml."
        )
        for fund in stale:
            store.mark_alerted(fund)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", default="sources.yaml")
    parser.add_argument("--db", default=os.environ.get("BRAZIL_HFS_DB", "state/brazil_hfs.db"))
    parser.add_argument("--stale-days", type=int, default=45)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
