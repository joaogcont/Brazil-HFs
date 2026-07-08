"""Adapter registry: maps a Source to the fetcher that knows how to read it.

Generic adapters (web_pdf, rss/podcast) cover most funds via sources.yaml
configuration alone. When a fund needs custom logic, add a module under
adapters/ exposing `build(source) -> Adapter` and set `adapter: <module>`
on its sources.yaml entry.
"""

from __future__ import annotations

import importlib

from adapters.base import Adapter
from adapters.web_pdf import WebPdfAdapter
from ingest.rss import RssAdapter
from registry import Source


def build_adapter(source: Source) -> Adapter:
    if source.adapter:
        mod = importlib.import_module(f"adapters.{source.adapter}")
        return mod.build(source)
    if source.type == "web_pdf":
        return WebPdfAdapter(source)
    if source.type in ("rss", "podcast"):
        return RssAdapter(source)
    raise ValueError(f"{source.fund}: no adapter for type {source.type!r}")
