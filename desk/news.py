"""Deterministic RSS headline fetch for the sentiment stage.

The desk pulls the news itself (bounded, no model loop) and hands the
sentiment agent a plain title list to score. Every failure is a soft one:
a dead feed just contributes no headlines, and the agent scores 0.
"""

from __future__ import annotations

import urllib.request
import xml.etree.ElementTree as ET

GOOGLE_NEWS = (
    "https://news.google.com/rss/search?q=%22{coin}%22+crypto&hl=en-US&gl=US&ceid=US:en"
)
# General crypto feeds: only titles that name the coin are relevant.
GENERAL_FEEDS = (
    "https://cointelegraph.com/rss",
    "https://feeds.feedburner.com/CoinDesk",
)
TIMEOUT_SEC = 6.0
MAX_HEADLINES = 12
USER_AGENT = "desk-news-fetcher/1.0"


def parse_feed(xml_text: str) -> list[str]:
    """Item titles from an RSS or Atom document, whitespace-normalized."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    titles: list[str] = []
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] not in ("item", "entry"):
            continue
        for child in node:
            if child.tag.rsplit("}", 1)[-1] == "title":
                title = " ".join((child.text or "").split())
                if title:
                    titles.append(title)
                break
    return titles


def _fetch(url: str, timeout: float) -> list[str]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return parse_feed(response.read().decode("utf-8", errors="replace"))


def fetch_headlines(
    pair: str, timeout: float = TIMEOUT_SEC, limit: int = MAX_HEADLINES
) -> list[str]:
    """Coin-targeted headlines, deduped and capped. Empty on total failure."""
    coin = pair.split("/")[0].strip().upper()
    sources = [(GOOGLE_NEWS.format(coin=coin), False)]
    sources += [(url, True) for url in GENERAL_FEEDS]
    seen: set[str] = set()
    headlines: list[str] = []
    for url, needs_coin in sources:
        try:
            titles = _fetch(url, timeout)
        except Exception:
            continue
        for title in titles:
            key = title.lower()
            if needs_coin and coin.lower() not in key:
                continue
            if key in seen:
                continue
            seen.add(key)
            headlines.append(title[:180])
            if len(headlines) >= limit:
                return headlines
    return headlines
