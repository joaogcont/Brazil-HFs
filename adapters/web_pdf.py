"""Generic scraper for funds that list their letters as links on a static page.

Configured entirely from sources.yaml (url + link_selector). Only write a
fund-specific adapter when this isn't enough (JS-rendered pages need
Playwright — keep that in the fund's own module, not here).
"""

from __future__ import annotations

from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from adapters.base import USER_AGENT, Adapter
from models import Document

DEFAULT_SELECTOR = "a[href$='.pdf']"


def parse_links(html: str, base_url: str, selector: str) -> list[tuple[str, str]]:
    """Extract (title, absolute_url) pairs for every link matching the selector."""
    soup = BeautifulSoup(html, "html.parser")
    seen: set[str] = set()
    out = []
    for a in soup.select(selector):
        href = a.get("href")
        if not href:
            continue
        url = urljoin(base_url, href)
        if url in seen:
            continue
        seen.add(url)
        title = a.get_text(strip=True) or url.rsplit("/", 1)[-1]
        out.append((title, url))
    return out


class WebPdfAdapter(Adapter):
    def fetch(self) -> list[Document]:
        resp = httpx.get(
            self.source.url,
            timeout=30,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT},
        )
        resp.raise_for_status()
        selector = self.source.link_selector or DEFAULT_SELECTOR
        return [
            Document(fund=self.source.fund, title=title, ref=url, url=url, kind=self.source.kind)
            for title, url in parse_links(resp.text, str(resp.url), selector)
        ]
