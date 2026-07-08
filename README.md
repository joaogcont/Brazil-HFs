# Brazil-HFs

Aggregator for monthly letters, podcasts, and articles from Brazilian hedge
funds and asset managers. Polls each source on a schedule, dedups against a
SQLite store, extracts text from PDFs, and pushes new items to Telegram.

## How it works

```
sources.yaml ──► adapters (web_pdf / rss / podcast, per source)
             ──► ingest/email.py (one mailbox pass, mapped to funds by sender)
                        │
                        ▼
                 store.py (SQLite dedup by URL/Message-ID + content hash)
                        │ new items only
                        ▼
        enrich (download PDF, pymupdf text) ──► notify.py (Telegram)
```

A staleness monitor alerts when a fund produces no items for 45+ days —
scrapers break silently, and this is how you find out.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
```

Run locally (no Telegram/IMAP env vars = dry run, notifications logged to stdout):

```bash
python main.py
```

## Configuration (environment variables)

| Variable | Purpose |
| --- | --- |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | where notifications go; unset = dry run |
| `IMAP_HOST`, `IMAP_USER`, `IMAP_PASSWORD` | dedicated ingestion mailbox (Gmail: use an app password) |
| `BRAZIL_HFS_DB` | SQLite path (default `state/brazil_hfs.db`) |
| `BRAZIL_HFS_RAW_DIR` | where downloaded PDFs land (default `data/raw`) |

## The important caveat

**No source in `sources.yaml` has been verified yet.** The required first step
is manual: open each URL, confirm the CSS selector matches the letter links,
create the dedicated mailbox and subscribe it to each fund's mailing list, and
paste the real podcast RSS feed URLs. Flip `verified: true` (and `enabled:
true` for the podcasts) as you go. Only then does the pipeline produce anything.

## Adding a fund

1. Add an entry to `sources.yaml`. For most funds the generic `web_pdf` or
   `rss` adapter plus a CSS selector is enough — try that first.
2. If the page is JS-rendered or otherwise weird, create
   `adapters/<fundname>.py` exposing `build(source) -> Adapter` and set
   `adapter: <fundname>` on the entry.
3. Verify manually, flip `verified: true`.

## Scheduling

`.github/workflows/ingest.yml` runs the pipeline every 12h on GitHub Actions
(free), persisting the SQLite state via the actions cache. Set the env vars
above as repository secrets. Alternatively run it under cron on Fly.io next to
the Telegram bot.
