"""Text extraction from downloaded originals."""

from __future__ import annotations

import pymupdf


def pdf_text(data: bytes) -> str:
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        return "\n".join(page.get_text() for page in doc)
