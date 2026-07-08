"""Loads sources.yaml — the single source of truth for what gets ingested."""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from pathlib import Path

import yaml

SOURCE_TYPES = {"web_pdf", "rss", "podcast", "email"}


@dataclass
class Source:
    fund: str
    type: str
    kind: str = "letter"
    url: str | None = None
    link_selector: str | None = None  # web_pdf only; defaults to "a[href$='.pdf']"
    senders: list[str] = field(default_factory=list)  # email only; matched against From:
    adapter: str | None = None  # module name in adapters/ for fund-specific overrides
    enabled: bool = True
    verified: bool = False  # flipped to true after a human confirms the source works


def load_sources(path: str | Path) -> list[Source]:
    data = yaml.safe_load(Path(path).read_text())
    known = {f.name for f in dataclasses.fields(Source)}
    sources = []
    for raw in data["sources"]:
        unknown = set(raw) - known
        if unknown:
            raise ValueError(f"unknown keys {unknown} in source {raw.get('fund')!r}")
        source = Source(**raw)
        if source.type not in SOURCE_TYPES:
            raise ValueError(f"{source.fund}: unknown source type {source.type!r}")
        sources.append(source)
    return sources
