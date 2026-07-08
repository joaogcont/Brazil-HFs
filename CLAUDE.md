# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A Python app that aggregates monthly letters, podcasts, and articles from
Brazilian hedge funds. It polls sources defined in `sources.yaml`, dedups
against SQLite, extracts PDF text, and notifies via Telegram. Flat module
layout at the repo root (no package/src directory).

## Commands

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt   # runtime deps are in requirements.txt

pytest                                # all tests
pytest tests/test_store.py::test_ref_dedup   # single test
ruff check .                          # lint (config in pyproject.toml)

python main.py                        # run the pipeline; without TELEGRAM_*/IMAP_*
                                      # env vars it's a safe dry run (logs only)
```

## Architecture

Data flow: `sources.yaml` → adapter `fetch()` → `store.py` dedup → `enrich()`
(PDF download + text extraction) → `notify.py` (Telegram).

Three ingestion paths with different shapes:

- **Per-source adapters** (`adapters/web_pdf.py`, `ingest/rss.py`): one
  `Adapter` instance per sources.yaml entry, built by
  `adapters.build_adapter()`. All implement `fetch() -> list[Document]`
  (`adapters/base.py`).
- **Email** (`ingest/email.py`) is deliberately different: one IMAP pass over
  a single dedicated mailbox, mapping messages to funds via each email-type
  source's `senders` patterns. It is invoked separately in `main.py`, not
  through `build_adapter()`.
- Adapters return *everything currently visible*; dedup happens downstream in
  `store.py` (unique `ref` — URL or Message-ID — plus a content hash to catch
  the same PDF republished at a new URL).

`store.py` also tracks per-fund health (`fund_status` table). `main.py` uses
it to alert when a fund has produced nothing for 45+ days — this staleness
monitor exists because scrapers break silently; don't remove it.

## Conventions

- `sources.yaml` is the single source of truth. Adding a fund starts there,
  with the generic `web_pdf`/`rss` adapters; only write a fund-specific module
  (`adapters/<fund>.py` exposing `build(source) -> Adapter`, referenced by the
  entry's `adapter:` field) when generic config can't cope. `registry.py`
  rejects unknown YAML keys, so new config fields must be added to `Source`.
- `verified: false` on a source means no human has confirmed the URL/selector/
  sender works. Never flip it to true yourself — that requires manual checking
  by the owner. Podcast entries are `enabled: false` until real feed URLs are
  pasted in.
- One failing adapter must never abort the run: `main.py` catches per-source
  exceptions and continues. Preserve this when refactoring.
- Fund names in `sources.yaml` are dedup and health-tracking keys — renaming
  one orphans its history in the DB.
- `ingest/email.py` shadows the stdlib `email` module name inside the package;
  its internal `import email` resolves to the stdlib (absolute imports), but
  import it from elsewhere as `from ingest import email as email_ingest`.
- State lives in `state/` (SQLite) and `data/raw/` (downloaded PDFs), both
  gitignored. In CI the state is persisted via the actions cache
  (`.github/workflows/ingest.yml`).
- Tests run offline: network fetch and parsing are separated (e.g.
  `parse_links()` in `adapters/web_pdf.py`) so parsers are testable with
  fixture strings. Keep that separation for new adapters.
