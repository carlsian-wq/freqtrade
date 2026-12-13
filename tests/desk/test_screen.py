"""Deterministic screen tests."""

from desk.screen import screen_snapshot


def _snap(**overrides) -> dict:
    base = {
        "pair": "BTC/USDC:USDC",
        "last": 100.0,
        "change": 0.03,
        "high": 104.0,
        "low": 98.0,
        "volume": 1000.0,
        "atr": 2.0,
        "age_min": 10.0,
    }
    base.update(overrides)
    return base


def test_strong_move_is_candidate():
    result = screen_snapshot(_snap())
    assert result.is_candidate
    assert result.side == "long"
    assert 0 < result.score <= 1


def test_negative_move_is_short():
    result = screen_snapshot(_snap(change=-0.04))
    assert result.is_candidate
    assert result.side == "short"


def test_flat_is_passed():
    result = screen_snapshot(_snap(change=0.001))
    assert not result.is_candidate
    assert result.reason and "change" in result.reason


def test_stale_archive_is_passed():
    result = screen_snapshot(_snap(age_min=2000))
    assert not result.is_candidate
    assert result.reason and "stale" in result.reason


def test_low_range_is_passed():
    result = screen_snapshot(_snap(high=100.5, low=99.5, atr=2.0))
    assert not result.is_candidate
    assert result.reason and "range" in result.reason


def test_no_atr_is_passed():
    result = screen_snapshot(_snap(atr=0.0))
    assert not result.is_candidate
    assert result.reason and "ATR" in result.reason


def test_no_data_error():
    result = screen_snapshot({"pair": "X/USDC:USDC", "error": "no archive data"})
    assert not result.is_candidate
    assert result.reason == "no archive data"


def test_same_snapshot_same_result():
    first = screen_snapshot(_snap())
    second = screen_snapshot(_snap())
    assert first == second
