from __future__ import annotations

from abc import ABC, abstractmethod

from models import Document
from registry import Source

USER_AGENT = "brazil-hfs/0.1 (personal fund-letter aggregator)"


class Adapter(ABC):
    """One instance per source. fetch() returns everything currently visible;
    deduplication against already-seen items happens downstream in the store."""

    def __init__(self, source: Source):
        self.source = source

    @abstractmethod
    def fetch(self) -> list[Document]: ...
