"""Hyperliquid per-pair maximum leverage lookup tests."""

import pytest

from desk import exchange_limits
from desk.exchange_limits import exchange_max_leverage, fetch_max_leverage, parse_meta


@pytest.fixture(autouse=True)
def _clear_cache():
    exchange_limits.reset_cache()
    yield
    exchange_limits.reset_cache()


def test_parse_meta_extracts_per_coin_max_leverage():
    payload = {
        "universe": [
            {"name": "SUPER", "maxLeverage": 3},
            {"name": "BTC", "maxLeverage": 40},
            {"name": "ZERO", "maxLeverage": 0},
            {"name": "", "maxLeverage": 10},
            {"name": "BAD", "maxLeverage": "nope"},
        ]
    }

    assert parse_meta(payload) == {"SUPER": 3.0, "BTC": 40.0}


def test_parse_meta_requires_universe():
    with pytest.raises(ValueError):
        parse_meta({})


def test_fetch_max_leverage_posts_meta_request(monkeypatch):
    calls = []

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"universe": [{"name": "SUPER", "maxLeverage": 3}]}

    def fake_post(url, json=None, timeout=None):
        calls.append({"url": url, "json": json, "timeout": timeout})
        return Response()

    monkeypatch.setattr(exchange_limits.requests, "post", fake_post)

    assert fetch_max_leverage() == {"SUPER": 3.0}
    assert calls == [
        {
            "url": exchange_limits.HYPERLIQUID_INFO,
            "json": {"type": "meta"},
            "timeout": exchange_limits.META_TIMEOUT_SEC,
        }
    ]


def test_exchange_max_leverage_caches_meta(monkeypatch):
    fetches = []

    def fake_fetch():
        fetches.append(True)
        return {"SUPER": 3.0, "BTC": 40.0}

    monkeypatch.setattr(exchange_limits, "fetch_max_leverage", fake_fetch)

    assert exchange_max_leverage("SUPER/USDC:USDC") == 3.0
    assert exchange_max_leverage("BTC/USDC:USDC") == 40.0
    assert len(fetches) == 1


def test_exchange_max_leverage_fails_closed_and_keeps_stale_cache(monkeypatch):
    monkeypatch.setattr(
        exchange_limits, "fetch_max_leverage", lambda: {"SUPER": 3.0}
    )
    assert exchange_max_leverage("SUPER/USDC:USDC") == 3.0

    # Expire the cache, then fail the refresh: the stale known cap is still
    # usable, while an uncached pair returns None.
    exchange_limits._meta_cache["ts"] = 0.0

    def fail():
        raise RuntimeError("meta unavailable")

    monkeypatch.setattr(exchange_limits, "fetch_max_leverage", fail)
    assert exchange_max_leverage("SUPER/USDC:USDC") == 3.0
    assert exchange_max_leverage("UNKNOWN/USDC:USDC") is None
