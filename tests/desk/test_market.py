"""Market snapshot prompt formatting tests."""

from __future__ import annotations

from desk.market import format_snapshot


def test_format_snapshot_renders_header_and_bars():
    snap = {
        "pair": "BTC/USDC:USDC",
        "last": 105.0,
        "change": 0.0125,
        "high": 108.0,
        "low": 100.0,
        "volume": 1000.0,
        "atr": 2.0,
        "age_min": 3.0,
        "regime": "trend_up",
        "hourly": ["12-27 15h O104 H106 L103 C105 V100"],
    }

    text = format_snapshot(snap)

    assert "BTC/USDC:USDC last=105" in text
    assert "archive_age=3m" in text
    assert "regime=trend_up" in text
    assert "recent 1h bars:" in text
    assert "  12-27 15h O104 H106 L103 C105 V100" in text


def test_format_snapshot_handles_error_and_missing_age():
    assert (
        format_snapshot({"pair": "BTC/USDC:USDC", "error": "no archive data"})
        == "BTC/USDC:USDC: no archive data"
    )
    text = format_snapshot({"pair": "BTC/USDC:USDC", "last": 105.0})
    assert "archive_age=unknown" in text
