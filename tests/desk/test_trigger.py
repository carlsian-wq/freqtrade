"""Deterministic trigger + hotlist queue tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from desk import trigger
from desk.trigger import detect_trigger, drain_hotlist, load_hotlist, save_hotlist, watch


def _rows(break_side: str | None, volume: float = 100.0) -> list[dict]:
    rows = [
        {"date": i, "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0, "volume": 10.0}
        for i in range(21)
    ]
    if break_side == "up":
        rows.append(
            {"date": 21, "open": 100.0, "high": 103.0, "low": 100.0, "close": 102.5, "volume": volume}
        )
    elif break_side == "down":
        rows.append(
            {"date": 21, "open": 100.0, "high": 100.0, "low": 97.0, "close": 97.5, "volume": volume}
        )
    else:
        rows.append(
            {"date": 21, "open": 100.0, "high": 101.0, "low": 99.5, "close": 100.5, "volume": volume}
        )
    return rows


def test_detect_breakout_up_needs_volume():
    assert detect_trigger(_rows("up", volume=100.0)) == {
        "side": "long",
        "trigger": "range_break_up",
        "level": 101.0,
    }
    assert detect_trigger(_rows("up", volume=5.0)) is None


def test_detect_breakout_down():
    assert detect_trigger(_rows("down", volume=100.0)) == {
        "side": "short",
        "trigger": "range_break_down",
        "level": 99.0,
    }


def test_detect_needs_enough_bars():
    assert detect_trigger(_rows("up")[:10]) is None


def test_hotlist_round_trip_and_ttl(tmp_path, monkeypatch):
    monkeypatch.setattr(trigger, "HOTLIST_PATH", tmp_path / "hotlist.json")
    now = datetime.now(timezone.utc)
    fresh = {"pair": "APT/USDC:USDC", "side": "short", "ts": now.isoformat()}
    stale = {
        "pair": "OLD/USDC:USDC",
        "side": "long",
        "ts": (now - timedelta(hours=5)).isoformat(),
    }

    save_hotlist([stale, fresh])

    assert [e["pair"] for e in load_hotlist()] == ["APT/USDC:USDC"]
    assert [e["pair"] for e in drain_hotlist()] == ["APT/USDC:USDC"]
    assert load_hotlist() == []


def test_watch_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("DESK_TRIGGER_ENABLED", raising=False)
    with pytest.raises(SystemExit):
        watch(api=None, pairs=[], once=True)


class FakeAPI:
    def __init__(self, rows):
        self.rows = rows

    def candles(self, pair, timeframe="1h", limit=25):
        return {
            "columns": ["date", "open", "high", "low", "close", "volume"],
            "data": self.rows,
        }


def test_watch_queues_a_trigger_once(tmp_path, monkeypatch):
    monkeypatch.setenv("DESK_TRIGGER_ENABLED", "1")
    monkeypatch.setattr(trigger, "HOTLIST_PATH", tmp_path / "hotlist.json")
    monkeypatch.setattr(trigger, "STATE_PATH", tmp_path / "state.json")
    api = FakeAPI(_rows("up", volume=100.0))

    fired = watch(api, ["APT/USDC:USDC"], once=True)

    assert len(fired) == 1 and fired[0]["side"] == "long"
    assert [e["pair"] for e in load_hotlist()] == ["APT/USDC:USDC"]
    # The same candle does not fire twice.
    assert watch(api, ["APT/USDC:USDC"], once=True) == []
