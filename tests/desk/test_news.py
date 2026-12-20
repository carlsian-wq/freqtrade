"""Tests for the deterministic RSS headline fetch."""

from __future__ import annotations

import io

from desk import news
from desk.news import fetch_headlines, parse_feed

RSS = """<?xml version="1.0"?>
<rss version="2.0"><channel>
<item><title>Arbitrum   price  dips</title></item>
<item><title>Arbitrum unlock scheduled</title></item>
<item><title>Bitcoin breaks a record</title></item>
</channel></rss>
"""

ATOM = """<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom">
<entry><title>ARB governance vote</title></entry>
<entry><title></title></entry>
</feed>
"""


def test_parse_feed_reads_rss_and_atom_titles():
    assert parse_feed(RSS) == [
        "Arbitrum price dips",
        "Arbitrum unlock scheduled",
        "Bitcoin breaks a record",
    ]
    assert parse_feed(ATOM) == ["ARB governance vote"]


def test_parse_feed_rejects_broken_xml():
    assert parse_feed("<rss><channel>") == []


class _Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_fetch_headlines_filters_dedupes_and_caps(monkeypatch):
    bodies = {
        news.GOOGLE_NEWS.format(coin="ARB"): RSS,
        news.GENERAL_FEEDS[0]: ATOM,
        news.GENERAL_FEEDS[1]: "<not-xml",
    }

    def fake_urlopen(request, timeout):
        return _Response(bodies[request.full_url].encode())

    monkeypatch.setattr("desk.news.urllib.request.urlopen", fake_urlopen)

    headlines = fetch_headlines("ARB/USDC:USDC")

    # Google News keeps all titles; general feeds keep only coin mentions.
    assert headlines == [
        "Arbitrum price dips",
        "Arbitrum unlock scheduled",
        "Bitcoin breaks a record",
        "ARB governance vote",
    ]


def test_google_news_query_quotes_the_ticker():
    # Unquoted "SUPER crypto" matches "super app", "Super PAC" and friends.
    assert "%22SUPER%22" in news.GOOGLE_NEWS.format(coin="SUPER")


def test_fetch_headlines_is_empty_when_everything_fails(monkeypatch):
    def dead(request, timeout):
        raise OSError("no route")

    monkeypatch.setattr("desk.news.urllib.request.urlopen", dead)

    assert fetch_headlines("ARB/USDC:USDC") == []
