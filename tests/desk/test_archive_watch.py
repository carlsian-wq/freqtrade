"""Closed-trade archive watcher. The archive script is not invoked."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

from desk.archive_watch import (
    SEEN_LIMIT,
    close_time,
    discover,
    horizon_default,
    load_state,
    plan_jobs,
    run_due,
    save_state,
    watch,
)


NOW = datetime(2026, 12, 25, 18, 0, tzinfo=UTC)


def _trade(
    trade_id,
    tag="desk:abc:sl=0.0200:fd=1",
    open_=False,
    close_offset_min=-12,
    pair="SUPER/USDC:USDC",
):
    closed = NOW + timedelta(minutes=close_offset_min)
    return {
        "trade_id": trade_id,
        "pair": pair,
        "is_open": open_,
        "is_short": True,
        "enter_tag": tag,
        "close_timestamp": int(closed.timestamp() * 1000),
        "close_date": "not-a-date",
    }


def test_close_time_prefers_timestamp():
    closed = close_time(_trade(1, close_offset_min=-12))
    assert closed == NOW - timedelta(minutes=12)


def test_discover_schedules_close_now_and_horizon_later():
    state = {"seen": [], "jobs": []}
    added = discover([_trade(34)], state, NOW, settle_sec=75, horizon_min=30)

    assert [job["kind"] for job in added] == ["close", "horizon"]
    assert added[0]["coin"] == "SUPER"
    assert datetime.fromisoformat(added[0]["due"]) <= NOW
    assert datetime.fromisoformat(added[1]["due"]) > NOW
    assert state["seen"] == [34]
    assert discover([_trade(34)], state, NOW) == []


def test_ignores_open_and_non_desk_trades():
    state = {"seen": [], "jobs": []}
    trades = [_trade(1, open_=True), _trade(2, tag="force_entry"), _trade(3, tag=None)]
    assert discover(trades, state, NOW) == []
    assert state["seen"] == []


def test_old_close_is_seen_without_a_refresh():
    state = {"seen": [], "jobs": []}
    assert discover([_trade(9, close_offset_min=-180)], state, NOW) == []
    assert state["seen"] == [9]
    assert state["jobs"] == []


def test_missed_horizon_within_grace_is_one_catchup():
    state = {"seen": [], "jobs": []}
    added = discover([_trade(8, close_offset_min=-40)], state, NOW)
    assert [job["kind"] for job in added] == ["catchup"]


def test_fresh_close_waits_for_the_exit_minute():
    just_closed = NOW - timedelta(seconds=8)
    trade = _trade(5, close_offset_min=0)
    trade["close_timestamp"] = int(just_closed.timestamp() * 1000)
    jobs = plan_jobs(trade, NOW, settle_sec=75, horizon_min=30)
    assert [job["kind"] for job in jobs] == ["close", "horizon"]
    assert datetime.fromisoformat(jobs[0]["due"]) > NOW


def test_run_due_refreshes_due_coins_and_keeps_the_horizon():
    state = {"seen": [], "jobs": []}
    discover([_trade(34), _trade(35, pair="BTC/USDC:USDC")], state, NOW)
    calls = []

    def runner(coins):
        calls.append(list(coins))
        return {"returncode": 0, "tail": ["ok"]}

    result = run_due(state, NOW, runner)

    assert calls == [["SUPER", "BTC"]]
    assert result["refreshed"] == ["SUPER", "BTC"]
    assert [job["kind"] for job in state["jobs"]] == ["horizon", "horizon"]


def test_run_due_busy_keeps_jobs():
    state = {"seen": [34], "jobs": plan_jobs(_trade(34), NOW)}

    result = run_due(state, NOW, lambda coins: {"returncode": 2, "tail": ["archive busy"]})

    assert result["busy"] is True
    assert len(state["jobs"]) == 2


def test_run_due_drops_a_job_after_three_failures():
    state = {
        "seen": [1],
        "jobs": [
            {
                "trade_id": 1,
                "coin": "SUPER",
                "kind": "close",
                "due": NOW.isoformat(),
                "attempts": 0,
            }
        ],
    }
    def runner(coins):
        return {"returncode": 1, "tail": ["FAIL SUPER"]}

    run_due(state, NOW, runner)
    run_due(state, NOW, runner)
    assert state["jobs"]
    run_due(state, NOW, runner)
    assert state["jobs"] == []


def test_watch_once_persists_the_horizon_job(tmp_path):
    calls = []

    class API:
        def trades(self, limit=100, order_by_id=True):
            assert order_by_id is False
            assert limit == 100
            return {"trades": [_trade(34), _trade(2, tag="force_entry")]}

    def runner(coins):
        calls.append(list(coins))
        return {"returncode": 0}

    summary = watch(
        API(),
        once=True,
        runner=runner,
        now=lambda: NOW,
        state_path=tmp_path / "archive_watch.json",
        settle_sec=75,
        horizon_min=30,
    )

    assert calls == [["SUPER"]]
    assert summary["pending"] == 1
    saved = json.loads((tmp_path / "archive_watch.json").read_text(encoding="utf-8"))
    assert saved["seen"] == [34]
    assert [job["kind"] for job in saved["jobs"]] == ["horizon"]


def test_watch_api_error_still_returns(tmp_path):
    class API:
        def trades(self, limit=100, order_by_id=True):
            raise RuntimeError("down")

    summary = watch(
        API(),
        once=True,
        runner=lambda coins: {"returncode": 0},
        now=lambda: NOW,
        state_path=tmp_path / "archive_watch.json",
    )
    assert summary["added"] == []
    assert summary["result"]["refreshed"] == []


def test_save_trims_seen_but_keeps_a_pending_id(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.archive_watch.SEEN_LIMIT", 5)
    path = tmp_path / "archive_watch.json"
    state = {
        "seen": [1, 2, 3, 4, 5, 6, 7],
        "jobs": [
            {
                "trade_id": 2,
                "coin": "BTC",
                "kind": "horizon",
                "due": NOW.isoformat(),
                "attempts": 0,
            }
        ],
    }
    save_state(state, path)
    loaded = load_state(path)
    assert 2 in loaded["seen"]
    assert 1 not in loaded["seen"]
    assert len(loaded["seen"]) == 5
    assert SEEN_LIMIT == 400


def test_horizon_default_reads_the_environment(monkeypatch):
    monkeypatch.setenv("DESK_ARCHIVE_HORIZON_MINUTES", "15")
    assert horizon_default() == 15
