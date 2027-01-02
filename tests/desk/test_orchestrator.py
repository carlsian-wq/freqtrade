"""Orchestrator fail-closed tests."""

import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from desk.agent_runner import AgentError
from desk.config import DeskConfig
from desk.journal import DecisionJournal
from desk.orchestrator import BACKTEST_REQUIRED_KEYS, Orchestrator
from desk.report import format_brief


@pytest.fixture(autouse=True)
def _no_news(monkeypatch):
    # Keep the sentiment stage offline and deterministic in these tests.
    monkeypatch.setattr("desk.orchestrator.fetch_headlines", lambda pair: [])


@pytest.fixture(autouse=True)
def _exchange_caps(monkeypatch):
    # Keep exchange metadata deterministic; tests override this per pair.
    monkeypatch.setattr("desk.orchestrator.exchange_max_leverage", lambda pair: 5.0)


def _snap(pair: str, *, last: float = 105.0, atr: float = 2.0, age_min=2.0, **extra) -> dict:
    snap = {
        "pair": pair,
        "last": last,
        "change": 0.0,
        "high": last,
        "low": last,
        "volume": 0.0,
        "atr": atr,
        "age_min": age_min,
        "regime": "range",
        "hourly": [],
    }
    snap.update(extra)
    return snap


@pytest.fixture(autouse=True)
def _fresh_snapshot(monkeypatch):
    # Deterministic fresh 1m snapshot; individual tests override for stale or
    # out-of-zone cases.
    monkeypatch.setattr("desk.orchestrator.snapshot", lambda pair: _snap(pair))


def _backtest_contract(pair: str = "BTC/USDC:USDC", side: str = "short", **overrides) -> dict:
    contract = {
        "pair": pair,
        "side": side,
        "timeframe": "15m",
        "strategy": "Desk_TEST_abc12345",
        "trades": 40,
        "win_rate": 0.5,
        "profit_factor": 1.1,
        "expectancy": 0.001,
        "max_drawdown": 0.01,
        "sharpe": 1.0,
        "avg_duration_min": 10.0,
        "profit_total": 0.04,
        "profit_total_abs": 40.0,
        "low_sample": False,
        "strategy_file": "user_data/strategies/desk/Desk_TEST_abc12345.py",
        "history": "archive",
        "bars": 1000,
        "funding": "hyperliquid funding history",
        "notes": "test",
        "basket": [pair],
        "trades_per_pair": {pair: 40},
        "primary_share": 1.0,
        "primary": {"trades": 40, "win_rate": 0.5, "expectancy": 0.001},
        "walk_forward": {
            "windows": [],
            "consistency": 0.5,
            "avg_expectancy": 0.001,
            "verdict": "stable",
        },
        "monte_carlo": {
            "iterations": 2000,
            "seed": 42,
            "prob_positive": 0.75,
            "prob_ruin": 0.0,
            "ruin_drawdown": 0.2,
            "total_return": {"p05": 0.0, "p50": 0.04, "p95": 0.1},
            "max_drawdown": {"p50": 0.01, "p95": 0.03},
            "verdict": "borderline",
        },
    }
    contract.update(overrides)
    return contract


def _contract_from_prompt(prompt: str) -> str:
    pair_match = re.search(r"--pair\s+(\S+)", prompt)
    side_match = re.search(r"--side\s+(\S+)", prompt)
    return json.dumps(
        _backtest_contract(
            pair=pair_match.group(1) if pair_match else "BTC/USDC:USDC",
            side=side_match.group(1) if side_match else "long",
        )
    )


class StubRunner:
    def __init__(self, outputs: dict):
        self.outputs = outputs
        self.calls: list[str] = []
        self.models: list[str | None] = []
        self.prompts: list[str] = []

    def run(self, agent: str, prompt: str, **kwargs) -> str:
        self.calls.append(agent)
        self.models.append(kwargs.get("model"))
        self.prompts.append(prompt)
        value = self.outputs[agent]
        if callable(value):
            value = value(prompt)
        if isinstance(value, Exception):
            raise value
        return value


def test_review_vetoes_when_backtester_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner(
        {
            "desk-technician": (
                '{"pair": "BTC/USDC:USDC", "side": "long", "valid": true, '
                '"entry_zone": [100.0, 110.0], "stop_distance": 0.02, '
                '"targets": [120.0], "rationale": "test"}'
            ),
            "desk-backtester": AgentError("timed out"),
        }
    )
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    result = desk.review("BTC/USDC:USDC", "long")

    assert result["decision"] == "veto"
    assert result["stage"] == "backtester"
    assert result["pair"] == "BTC/USDC:USDC"
    assert result["side"] == "short"
    assert result["technician"]["faded"] is True
    assert runner.calls == ["desk-technician", "desk-backtester"]

    entries = journal.read()
    assert any(entry["status"] == "error" and entry["stage"] == "backtest" for entry in entries)


def test_review_vetoes_when_technician_is_invalid(tmp_path):
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner({"desk-technician": '{"valid": false, "rationale": "no edge"}'})
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    result = desk.review("ETH/USDC:USDC", "short")

    assert result["decision"] == "veto"
    assert result["stage"] == "technician"
    assert result["pair"] == "ETH/USDC:USDC"
    assert result["side"] == "short"
    assert runner.calls == ["desk-technician"]


def _cycle_runner(committee: str) -> StubRunner:
    return StubRunner(
        {
            "desk-scout": '{"candidates": [{"pair": "BTC/USDC:USDC", "side": "long", "score": 0.8}]}',
            "desk-technician": (
                '{"pair": "BTC/USDC:USDC", "side": "long", "valid": true, '
                '"entry_zone": [100.0, 110.0], "stop_distance": 0.02, '
                '"targets": [120.0], "rationale": "x"}'
            ),
            "desk-backtester": _contract_from_prompt,
            "desk-sentiment": '{"score": 0.0, "summary": "none"}',
            "desk-committee": committee,
        }
    )


def _screen_result(candidates: list[dict] | None = None) -> dict:
    return {"candidates": candidates or [], "passed": []}


_CANDIDATE = {
    "pair": "BTC/USDC:USDC",
    "side": "long",
    "score": 0.8,
    "thesis": "t",
    "invalidation": "i",
}


def test_cycle_reviews_and_vetoes(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.has_archive", lambda pair: True)
    monkeypatch.setattr(
        "desk.orchestrator.screen_pairs", lambda pairs: _screen_result([_CANDIDATE])
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _cycle_runner('{"decision": "veto", "confidence": 0.9, "reasons": ["low sample"]}')
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    result = desk.cycle(["BTC/USDC:USDC"])

    assert result["candidates"] == 1
    assert result["reviewed"] == 1
    assert result["agreed"] == 0
    assert result["submitted"] == 0
    assert result["results"][0]["action"] is None
    starts = [e for e in journal.read() if e["stage"] == "cycle" and e["status"] == "start"]
    assert starts and starts[0]["payload"]["fade_setups"] is True
    assert starts[0]["payload"]["max_snapshot_age_min"] == 2.0
    assert starts[0]["payload"]["max_entry_zone_drift"] == 0.005


def test_cycle_agree_without_submit(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.has_archive", lambda pair: True)
    monkeypatch.setattr(
        "desk.orchestrator.screen_pairs", lambda pairs: _screen_result([_CANDIDATE])
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _cycle_runner(
        '{"decision": "agree", "confidence": 0.8, "reasons": ["ok"], '
        '"leverage": 3.0, "stop_distance": 0.02}'
    )
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    result = desk.cycle(["BTC/USDC:USDC"])

    assert result["agreed"] == 1
    assert result["submitted"] == 0
    assert result["results"][0]["action"] == {"submitted": False, "reason": "submit disabled"}


def test_cycle_with_no_candidates(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.has_archive", lambda pair: True)
    monkeypatch.setattr(
        "desk.orchestrator.screen_pairs", lambda pairs: _screen_result()
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner({"desk-scout": '{"candidates": []}'})
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    result = desk.cycle(["BTC/USDC:USDC"])

    assert result["candidates"] == 0
    assert result["reviewed"] == 0
    assert result["results"] == []


def test_low_sample_backtest_is_dropped_before_sentiment(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.has_archive", lambda pair: True)
    monkeypatch.setattr(
        "desk.orchestrator.screen_pairs", lambda pairs: _screen_result([_CANDIDATE])
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _cycle_runner('{"decision": "agree"}')
    runner.outputs["desk-backtester"] = json.dumps(
        _backtest_contract(pair="BTC/USDC:USDC", side="short", trades=8, low_sample=True)
    )
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    result = desk.cycle(["BTC/USDC:USDC"])

    assert "desk-sentiment" not in runner.calls
    assert "desk-committee" not in runner.calls
    dropped = [e for e in journal.read() if e["status"] == "dropped" and e["stage"] == "backtest"]
    assert dropped and "below the 30-trade bar" in dropped[0]["payload"]["reason"]
    assert result["agreed"] == 0
    review = result["results"][0]["review"]
    assert review["pair"] == "BTC/USDC:USDC"
    assert review["side"] == "short"
    assert review["technician"]["faded"] is True
    brief = format_brief(review)
    assert brief.startswith("BTC/USDC:USDC  SHORT")
    assert "?  ?" not in brief
    assert "DROPPED at backtest (only 8 trades, below the 30-trade bar)" in brief


def test_cycle_pre_entry_drop_result_carries_pair_and_side(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.has_archive", lambda pair: True)
    monkeypatch.setattr(
        "desk.orchestrator.screen_pairs", lambda pairs: _screen_result([_CANDIDATE])
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _cycle_runner('{"decision": "agree"}')
    runner.outputs["desk-technician"] = (
        '{"pair": "BTC/USDC:USDC", "side": "long", "valid": true, '
        '"entry_zone": [100.0, 110.0], "stop_distance": 0.02, '
        '"targets": [106.0], "rationale": "weak first target"}'
    )
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    result = desk.cycle(["BTC/USDC:USDC"])

    review = result["results"][0]["review"]
    assert review["stage"] == "pre_entry"
    assert review["pair"] == "BTC/USDC:USDC"
    assert review["side"] == "short"
    assert review["technician"]["faded"] is True
    assert "desk-backtester" not in runner.calls
    brief = format_brief(review)
    assert brief.startswith("BTC/USDC:USDC  SHORT")
    assert "?  ?" not in brief
    assert "Faded: desk trades SHORT" in brief
    assert "Decision: SKIPPED at pre-entry - first target 104 is 0.48R" in brief
    assert "DROPPED at backtest" not in brief
    assert "Backtest:" not in brief


class FlakyRunner:
    """Fails the first call, succeeds afterwards."""

    def __init__(self):
        self.calls: list[dict] = []

    def run(self, agent: str, prompt: str, **kwargs) -> str:
        self.calls.append({"agent": agent, **kwargs})
        if len(self.calls) == 1:
            raise AgentError("timed out")
        return "ok"


def test_analysis_stage_retries_next_model(tmp_path, monkeypatch):
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = FlakyRunner()
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/a", "model/b"])

    text = desk._agent("desk-sentiment", "prompt", cycle_id="c", stage="sentiment")

    assert text == "ok"
    assert runner.calls[0]["model"] == "model/a"
    assert runner.calls[0]["timeout"] > 0
    assert runner.calls[1]["model"] == "model/b"
    assert runner.calls[1]["timeout"] > 0
    entry = journal.read()[-1]
    assert entry["payload"]["attempts"] == 2
    assert entry["payload"]["model"] == "model/b"


def test_scan_stage_passes_the_assigned_model(tmp_path, monkeypatch):
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner({"desk-scout": "ok"})
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)
    monkeypatch.setattr(
        Orchestrator, "_model_chain", lambda self, agent: ["nvidia/poolside/laguna-xs-2.1"]
    )

    text = desk._agent("desk-scout", "prompt", cycle_id="c", stage="scan")

    assert text == "ok"
    assert runner.models == ["nvidia/poolside/laguna-xs-2.1"]
    assert journal.read()[-1]["payload"]["model"] == "nvidia/poolside/laguna-xs-2.1"


def test_executor_is_never_retried(tmp_path, monkeypatch):
    import pytest

    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = FlakyRunner()
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/a", "model/b"])

    with pytest.raises(AgentError):
        desk._agent("desk-executor", "prompt", cycle_id="c", stage="execute")

    assert len(runner.calls) == 1


def test_model_chain_puts_current_first(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.read_model", lambda path: "model/current")
    monkeypatch.setattr(
        "desk.orchestrator.load_preferences",
        lambda: {"desk-scout": ["model/current", "model/b"]},
    )
    desk = Orchestrator(
        config=DeskConfig(),
        journal=DecisionJournal(tmp_path / "journal.jsonl"),
        runner=StubRunner({}),
    )

    assert desk._model_chain("desk-scout") == ["model/current", "model/b"]


def test_parse_json_skips_broken_object_before_valid_one():
    text = 'notes {"broken": } then the real one {"pair": "BTC/USDC:USDC", "score": 0.5}'
    assert Orchestrator.parse_json(text) == {"pair": "BTC/USDC:USDC", "score": 0.5}


def test_parse_json_reads_fenced_block():
    text = 'Here you go:\n\`\`\`json\n{"decision": "veto", "reasons": ["a"]}\n\`\`\`\nDone.'
    assert Orchestrator.parse_json(text) == {"decision": "veto", "reasons": ["a"]}


def test_parse_json_rejects_text_without_object():
    with pytest.raises(ValueError):
        Orchestrator.parse_json("no json here")


class FakeAPI:
    """Minimal FreqtradeAPI stand-in for execute() tests."""

    def __init__(self, trades: list[dict] | None = None, fill_rate: float | None = None):
        self.entered: list[dict] = []
        self._trades = trades or []
        self.fill_rate = fill_rate

    def balance(self):
        return {"total": 10000.0}

    def open_trades(self):
        return self._trades

    def trades(self, limit=50, order_by_id=True):
        return {"trades": []}

    def forceenter(self, pair, side, stake_amount, leverage, entry_tag):
        self.entered.append(
            {"pair": pair, "side": side, "stake": stake_amount, "leverage": leverage, "tag": entry_tag}
        )
        result = {"trade_id": 42}
        if self.fill_rate is not None:
            result["open_rate"] = self.fill_rate
        return result


class FakeState:
    def roll_day(self, equity):
        pass

    def update_daily_lock(self, equity, cap):
        return False

    def save(self):
        pass


def test_review_skips_a_pair_that_is_already_open(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner({})
    api = FakeAPI(
        trades=[{"pair": "PUMP/USDC:USDC", "is_short": True, "trade_id": 23, "is_open": True}]
    )
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner, api=api)

    result = desk.review("PUMP/USDC:USDC", "long")

    assert result["decision"] == "veto"
    assert result["stage"] == "pre_entry"
    assert result["pair"] == "PUMP/USDC:USDC"
    assert result["side"] == "long"
    assert runner.calls == []
    skipped = [e for e in journal.read() if e["stage"] == "skipped"]
    assert skipped and skipped[0]["status"] == "already_open"
    assert "trade 23" in skipped[0]["payload"]["reason"]


def test_execute_refuses_to_add_to_an_open_pair(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.DeskState.load", lambda: FakeState())
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    api = FakeAPI(
        trades=[{"pair": "PUMP/USDC:USDC", "is_short": True, "trade_id": 23, "is_open": True}]
    )
    desk = Orchestrator(
        config=DeskConfig(), journal=journal, runner=StubRunner({}), api=api
    )

    result = desk.execute("PUMP/USDC:USDC", "short", 0.017, 3.0)

    assert result["submitted"] is False
    assert "already open" in result["reason"]
    assert api.entered == []
    blocked = [e for e in journal.read() if e["status"] == "blocked"]
    assert blocked and "trade 23" in blocked[0]["payload"]["reason"]


def test_execute_stores_fade_state_in_the_entry_tag(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.DeskState.load", lambda: FakeState())
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    api = FakeAPI()
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=StubRunner({}), api=api)

    faded = desk.execute("BTC/USDC:USDC", "short", 0.02, 3.0, cycle_id="cid1", faded=True)
    plain = desk.execute("ETH/USDC:USDC", "long", 0.01, 2.0, cycle_id="cid2")

    assert faded["submitted"] is True
    assert plain["submitted"] is True
    assert [item["tag"] for item in api.entered] == [
        "desk:cid1:sl=0.0200:fd=1",
        "desk:cid2:sl=0.0100:fd=0",
    ]


def test_execute_caps_plan_leverage_at_exchange_max(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.DeskState.load", lambda: FakeState())
    monkeypatch.setattr(
        "desk.orchestrator.exchange_max_leverage",
        lambda pair: 3.0 if pair.startswith("SUPER/") else 40.0,
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    api = FakeAPI()
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=StubRunner({}), api=api)

    result = desk.execute("SUPER/USDC:USDC", "short", 0.015, 5.0, cycle_id="cid-super")

    assert result["submitted"] is True
    assert len(api.entered) == 1
    entered = api.entered[0]
    assert entered["leverage"] == 3.0
    assert entered["stake"] == 250.0
    assert result["decision"]["leverage"] == 3.0
    assert result["decision"]["risk_amount"] == pytest.approx(
        result["decision"]["margin"] * 3.0 * 0.015
    )
    risk_row = next(e for e in journal.read() if e["stage"] == "risk")
    assert risk_row["payload"]["plan"]["leverage"] == 3.0
    assert risk_row["payload"]["requested_leverage"] == 5.0
    assert risk_row["payload"]["exchange_max_leverage"] == 3.0
    assert risk_row["payload"]["decision"]["leverage"] == 3.0


def test_execute_keeps_a_lower_requested_leverage(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.DeskState.load", lambda: FakeState())
    monkeypatch.setattr("desk.orchestrator.exchange_max_leverage", lambda pair: 3.0)
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    api = FakeAPI()
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=StubRunner({}), api=api)

    result = desk.execute("SUPER/USDC:USDC", "short", 0.015, 2.0, cycle_id="cid-low")

    assert result["submitted"] is True
    assert api.entered[0]["leverage"] == 2.0
    assert result["decision"]["leverage"] == 2.0


def test_execute_fails_closed_without_exchange_max(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.DeskState.load", lambda: FakeState())
    monkeypatch.setattr("desk.orchestrator.exchange_max_leverage", lambda pair: None)
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    api = FakeAPI()
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=StubRunner({}), api=api)

    result = desk.execute("SUPER/USDC:USDC", "short", 0.015, 5.0, cycle_id="cid-nocap")

    assert result["submitted"] is False
    assert result["decision"]["approved"] is False
    assert any(
        "exchange max leverage unavailable" in item
        for item in result["decision"]["violations"]
    )
    assert api.entered == []
    risk_row = next(e for e in journal.read() if e["stage"] == "risk")
    assert risk_row["status"] == "rejected"
    assert risk_row["payload"]["exchange_max_leverage"] is None


def test_execute_blocks_when_live_mark_moves_outside_entry_zone(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.DeskState.load", lambda: FakeState())
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: _snap(pair, last=111.0, atr=2.0, age_min=2.0),
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    api = FakeAPI()
    desk = Orchestrator(
        config=DeskConfig(), journal=journal, runner=StubRunner({}), api=api
    )

    result = desk.execute(
        "BTC/USDC:USDC",
        "long",
        0.02,
        3.0,
        cycle_id="live-drift",
        entry_zone=[100.0, 110.0],
        targets=[120.0],
    )

    assert result["submitted"] is False
    assert result["guard_status"] == "mark_outside_entry_zone"
    assert "above the entry zone" in result["reason"]
    assert api.entered == []
    blocked = [
        e for e in journal.read() if e["stage"] == "risk" and e["status"] == "blocked"
    ]
    assert blocked[-1]["payload"]["guard_status"] == "mark_outside_entry_zone"
    assert blocked[-1]["payload"]["check"] == "before_execute"
    assert blocked[-1]["payload"]["mark"] == 111.0


def test_execute_refreshes_a_stale_snapshot_once_before_forceenter(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.DeskState.load", lambda: FakeState())
    state = {"reads": 0, "refreshed": False}
    refresh_calls = []

    def fake_snapshot(pair):
        state["reads"] += 1
        return _snap(pair, age_min=2.0 if state["refreshed"] else 15.0)

    def fake_refresh(self, pairs, cycle_id=None):
        refresh_calls.append((pairs, cycle_id))
        state["refreshed"] = True
        return {"returncode": 0}

    monkeypatch.setattr("desk.orchestrator.snapshot", fake_snapshot)
    monkeypatch.setattr(Orchestrator, "refresh_archive", fake_refresh)
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    api = FakeAPI()
    desk = Orchestrator(
        config=DeskConfig(), journal=journal, runner=StubRunner({}), api=api
    )

    result = desk.execute(
        "BTC/USDC:USDC",
        "long",
        0.02,
        3.0,
        cycle_id="live-refresh",
        entry_zone=[100.0, 110.0],
        targets=[120.0],
    )

    assert result["submitted"] is True
    assert state["reads"] == 2
    assert refresh_calls == [(["BTC/USDC:USDC"], "live-refresh")]
    assert result["market"]["archive_age_min"] == 2.0
    assert len(api.entered) == 1


def test_execute_blocks_when_snapshot_is_still_stale_after_refresh(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.DeskState.load", lambda: FakeState())
    refresh_calls = []

    def fake_refresh(self, pairs, cycle_id=None):
        refresh_calls.append((pairs, cycle_id))
        return {"returncode": 0}

    monkeypatch.setattr(Orchestrator, "refresh_archive", fake_refresh)
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: _snap(pair, age_min=15.0),
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    api = FakeAPI()
    desk = Orchestrator(
        config=DeskConfig(), journal=journal, runner=StubRunner({}), api=api
    )

    result = desk.execute(
        "BTC/USDC:USDC",
        "long",
        0.02,
        3.0,
        cycle_id="live-stale",
        entry_zone=[100.0, 110.0],
        targets=[120.0],
    )

    assert result["submitted"] is False
    assert result["guard_status"] == "stale_snapshot"
    assert "snapshot stale" in result["reason"]
    assert refresh_calls == [(["BTC/USDC:USDC"], "live-stale")]
    assert api.entered == []
    blocked = [
        e for e in journal.read() if e["stage"] == "risk" and e["status"] == "blocked"
    ]
    assert blocked[-1]["payload"]["guard_status"] == "stale_snapshot"
    assert blocked[-1]["payload"]["check"] == "before_execute"
    assert blocked[-1]["payload"]["archive_age_min"] == 15.0


def test_execute_without_a_zone_still_requires_a_fresh_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.DeskState.load", lambda: FakeState())
    refresh_calls = []
    monkeypatch.setattr(
        Orchestrator,
        "refresh_archive",
        lambda self, pairs, cycle_id=None: refresh_calls.append((pairs, cycle_id))
        or {"returncode": 0},
    )
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: _snap(pair, age_min=15.0),
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    api = FakeAPI()
    desk = Orchestrator(
        config=DeskConfig(), journal=journal, runner=StubRunner({}), api=api
    )

    result = desk.execute("BTC/USDC:USDC", "long", 0.02, 3.0)

    assert result["submitted"] is False
    assert result["guard_status"] == "stale_snapshot"
    assert len(refresh_calls) == 1
    assert api.entered == []


def test_execute_blocks_when_live_mark_leaves_under_one_r_to_target(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.DeskState.load", lambda: FakeState())
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: _snap(pair, last=109.0, atr=2.0, age_min=2.0),
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    api = FakeAPI()
    desk = Orchestrator(
        config=DeskConfig(), journal=journal, runner=StubRunner({}), api=api
    )

    result = desk.execute(
        "BTC/USDC:USDC",
        "long",
        0.02,
        3.0,
        cycle_id="live-target",
        entry_zone=[100.0, 110.0],
        targets=[110.5],
    )

    assert result["submitted"] is False
    assert result["guard_status"] == "target_too_close"
    assert result["market"]["target_r"] < 1.0
    assert api.entered == []


def test_cycle_pre_execute_guard_blocks_a_mark_move_after_committee(
    tmp_path, monkeypatch
):
    monkeypatch.setattr("desk.orchestrator.has_archive", lambda pair: True)
    monkeypatch.setattr(
        "desk.orchestrator.screen_pairs", lambda pairs: _screen_result([_CANDIDATE])
    )
    monkeypatch.setattr("desk.orchestrator.DeskState.load", lambda: FakeState())
    state = {"reads": 0}

    def fake_snapshot(pair):
        state["reads"] += 1
        if state["reads"] <= 2:
            return _snap(pair, last=105.0, atr=2.0, age_min=2.0)
        return _snap(pair, last=111.0, atr=2.0, age_min=1.0)

    monkeypatch.setattr("desk.orchestrator.snapshot", fake_snapshot)
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _cycle_runner(
        '{"decision": "agree", "confidence": 0.8, "reasons": ["ok"], '
        '"leverage": 3.0, "stop_distance": 0.02}'
    )
    api = FakeAPI()
    desk = Orchestrator(
        config=DeskConfig(), journal=journal, runner=runner, api=api
    )

    result = desk.cycle(["BTC/USDC:USDC"], submit=True)

    assert state["reads"] == 3
    assert result["agreed"] == 1
    assert result["submitted"] == 0
    action = result["results"][0]["action"]
    assert action["submitted"] is False
    assert action["guard_status"] == "mark_outside_entry_zone"
    assert "above the entry zone" in action["reason"]
    assert api.entered == []
    rows = journal.read()
    blocked = [
        e for e in rows if e["stage"] == "risk" and e["status"] == "blocked"
    ]
    assert blocked[-1]["payload"]["guard_status"] == "mark_outside_entry_zone"
    assert blocked[-1]["payload"]["check"] == "before_execute"
    assert not [e for e in rows if e["stage"] == "trade_context"]


def test_cycle_trade_context_uses_the_live_mark_checked_before_execute(
    tmp_path, monkeypatch
):
    monkeypatch.setattr("desk.orchestrator.has_archive", lambda pair: True)
    monkeypatch.setattr(
        "desk.orchestrator.screen_pairs", lambda pairs: _screen_result([_CANDIDATE])
    )
    monkeypatch.setattr("desk.orchestrator.DeskState.load", lambda: FakeState())
    state = {"reads": 0}

    def fake_snapshot(pair):
        state["reads"] += 1
        if state["reads"] <= 2:
            return _snap(pair, last=105.0, atr=2.0, age_min=2.0)
        return _snap(pair, last=106.0, atr=2.0, age_min=1.5)

    monkeypatch.setattr("desk.orchestrator.snapshot", fake_snapshot)
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _cycle_runner(
        '{"decision": "agree", "confidence": 0.8, "reasons": ["ok"], '
        '"leverage": 3.0, "stop_distance": 0.02}'
    )
    desk = Orchestrator(
        config=DeskConfig(), journal=journal, runner=runner, api=FakeAPI(fill_rate=106.25)
    )

    result = desk.cycle(["BTC/USDC:USDC"], submit=True)

    assert result["submitted"] == 1
    rows = journal.read()
    context = next(e for e in rows if e["stage"] == "trade_context")
    assert context["payload"]["mark"] == 106.0
    assert context["payload"]["archive_age_min"] == 1.5
    assert context["payload"]["open_rate"] == 106.25
    assert context["payload"]["zone_drift"] == 0.0
    executed = next(e for e in rows if e["stage"] == "execute")
    assert executed["payload"]["market"]["mark"] == 106.0
    assert executed["payload"]["result"]["open_rate"] == 106.25


def test_trade_context_records_decision_leverage(tmp_path):
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=StubRunner({}))

    desk.journal_trade_context(
        "cid",
        "SUPER/USDC:USDC",
        "short",
        {"technician": {"side": "short", "faded": True}, "committee": {"leverage": 5.0}},
        {"decision": {"approved": True, "leverage": 3.0}, "result": {"trade_id": 33}},
        0.015,
        5.0,
    )

    row = next(e for e in journal.read() if e["stage"] == "trade_context")
    assert row["payload"]["leverage"] == 3.0


def test_cycle_trade_context_uses_candidate_cycle_id(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.has_archive", lambda pair: True)
    monkeypatch.setattr(
        "desk.orchestrator.screen_pairs", lambda pairs: _screen_result([_CANDIDATE])
    )
    monkeypatch.setattr("desk.orchestrator.DeskState.load", lambda: FakeState())
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _cycle_runner(
        '{"decision": "agree", "confidence": 0.8, "reasons": ["ok"], '
        '"leverage": 3.0, "stop_distance": 0.02}'
    )
    desk = Orchestrator(
        config=DeskConfig(), journal=journal, runner=runner, api=FakeAPI()
    )

    result = desk.cycle(["BTC/USDC:USDC"], submit=True)

    assert result["submitted"] == 1
    rows = journal.read()
    outer = next(e["cycle_id"] for e in rows if e["stage"] == "cycle" and e["status"] == "start")
    execute = next(e for e in rows if e["stage"] == "execute")
    context = next(e for e in rows if e["stage"] == "trade_context")
    assert execute["cycle_id"] != outer
    assert context["cycle_id"] == execute["cycle_id"]
    assert context["payload"]["trade_id"] == 42
    assert context["payload"]["mark"] == 105.0
    assert context["payload"]["archive_age_min"] == 2.0
    assert context["payload"]["entry_zone"] == [100.0, 110.0]
    assert context["payload"]["zone_drift"] == 0.0
    assert execute["payload"]["entry_tag"].startswith(f"desk:{execute['cycle_id']}:")


def test_review_committee_prompt_names_pair_exchange_max(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr("desk.orchestrator.snapshot", lambda pair: _snap(pair))
    monkeypatch.setattr("desk.orchestrator.exchange_max_leverage", lambda pair: 3.0)
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _fade_runner()
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    desk.review("SUPER/USDC:USDC", "long")

    assert "Exchange maximum leverage for SUPER/USDC:USDC: 3x" in runner.prompts[3]


def test_parse_json_required_key_skips_fragment():
    text = '{"pair": "BTC/USDC:USDC"} then {"candidates": [{"pair": "ETH/USDC:USDC"}]}'
    assert Orchestrator.parse_json(text, required="candidates") == {
        "candidates": [{"pair": "ETH/USDC:USDC"}]
    }


def test_scan_caps_candidates_before_prompting_scout(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.has_archive", lambda pair: True)
    many = [{**_CANDIDATE, "pair": f"C{i}/USDC:USDC"} for i in range(8)]
    monkeypatch.setattr(
        "desk.orchestrator.screen_pairs", lambda pairs: _screen_result(many)
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner({"desk-scout": '{"candidates": []}'})
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    result = desk.scan(["C0/USDC:USDC"], limit=6)

    assert len(result["candidates"]) == 6
    prompt = runner.prompts[-1]
    assert "C5/USDC:USDC" in prompt
    assert "C6/USDC:USDC" not in prompt


def test_side_counts_splits_long_and_short():
    trades = [{"is_short": True}, {"is_short": False}, {}, {"is_short": False}]
    assert Orchestrator.side_counts(trades) == (3, 1)


def test_residual_r_counts_scaled_trades_as_half():
    trades = [
        {"is_short": False, "nr_of_successful_exits": 0},
        {"is_short": True, "nr_of_successful_exits": 1},
        {"is_short": True, "nr_of_successful_exits": 0},
    ]
    assert Orchestrator.residual_r(trades, "short") == (2.5, 1.5)


def _fade_runner() -> StubRunner:
    return StubRunner(
        {
            "desk-technician": (
                '{"pair": "BTC/USDC:USDC", "side": "long", "valid": true, '
                '"entry_zone": [100.0, 110.0], "stop_distance": 0.02, '
                '"targets": [120.0], "confidence": 0.6}'
            ),
            "desk-backtester": _contract_from_prompt,
            "desk-sentiment": '{"score": 0.0, "summary": "none"}',
            "desk-committee": '{"decision": "veto", "confidence": 0.9, "reasons": ["x"]}',
        }
    )


def test_review_fades_setup_before_backtest(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr("desk.orchestrator.snapshot", lambda pair: _snap(pair))
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _fade_runner()
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    desk.review("BTC/USDC:USDC", "long")

    assert "--side short" in runner.prompts[1]
    assert "FADED" in runner.prompts[3]
    entries = journal.read()
    fade_entries = [e for e in entries if e["stage"] == "fade"]
    assert fade_entries and fade_entries[0]["payload"]["original_side"] == "long"
    committee_entries = [
        e for e in entries if e["stage"] == "committee" and e["status"] == "veto"
    ]
    assert committee_entries and "account" in committee_entries[0]["payload"]


def test_review_keeps_side_when_fade_disabled(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr("desk.orchestrator.snapshot", lambda pair: _snap(pair))
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _fade_runner()
    desk = Orchestrator(
        config=DeskConfig(fade_setups=False), journal=journal, runner=runner
    )

    desk.review("BTC/USDC:USDC", "long")

    assert "--side long" in runner.prompts[1]


def test_review_drops_when_directional_slots_are_full(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner(
        {
            "desk-technician": (
                '{"pair": "BTC/USDC:USDC", "side": "short", "valid": true, '
                '"stop_distance": 0.02, "rationale": "test"}'
            ),
        }
    )
    api = FakeAPI(trades=[{"is_short": True}, {"is_short": True}])
    desk = Orchestrator(
        config=DeskConfig(fade_setups=False), journal=journal, runner=runner, api=api
    )

    result = desk.review("BTC/USDC:USDC", "short")

    assert result["decision"] == "veto"
    assert result["stage"] == "pre_entry"
    assert result["pair"] == "BTC/USDC:USDC"
    assert result["side"] == "short"
    assert result["technician"]["pair"] == "BTC/USDC:USDC"
    assert runner.calls == ["desk-technician"]
    entries = journal.read()
    skipped = [e for e in entries if e["stage"] == "skipped"]
    assert skipped and skipped[0]["status"] == "side_slots_full"
    assert "short slots full (2/2)" in skipped[0]["payload"]["reason"]


def test_slot_precheck_counts_the_faded_side(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner(
        {
            "desk-technician": (
                '{"pair": "BTC/USDC:USDC", "side": "long", "valid": true, '
                '"stop_distance": 0.02, "rationale": "test"}'
            ),
        }
    )
    api = FakeAPI(trades=[{"is_short": True}, {"is_short": True}])
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner, api=api)

    result = desk.review("BTC/USDC:USDC", "long")

    # The technician said long, but the fade trades short - and shorts are full.
    assert result["stage"] == "pre_entry"
    assert runner.calls == ["desk-technician"]


def test_slot_precheck_allows_a_side_with_room(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr("desk.orchestrator.snapshot", lambda pair: _snap(pair))
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner(
        {
            "desk-technician": (
                '{"pair": "BTC/USDC:USDC", "side": "short", "valid": true, '
                '"entry_zone": [100.0, 110.0], "stop_distance": 0.02, '
                '"targets": [90.0], "rationale": "x"}'
            ),
            "desk-backtester": _contract_from_prompt,
            "desk-sentiment": '{"score": 0.0, "summary": "none"}',
            "desk-committee": '{"decision": "veto", "reasons": ["x"]}',
        }
    )
    api = FakeAPI(trades=[{"is_short": True}])
    desk = Orchestrator(
        config=DeskConfig(fade_setups=False), journal=journal, runner=runner, api=api
    )

    desk.review("BTC/USDC:USDC", "short")

    assert "desk-backtester" in runner.calls


def test_review_drops_stop_under_a_quarter_atr(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: _snap(pair, last=100.0, atr=2.0),
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner(
        {
            "desk-technician": (
                '{"pair": "BTC/USDC:USDC", "side": "short", "valid": true, '
                '"entry_zone": [99.0, 101.0], "stop_distance": 0.004, '
                '"targets": [98.0], "rationale": "test"}'
            ),
        }
    )
    desk = Orchestrator(config=DeskConfig(fade_setups=False), journal=journal, runner=runner)

    result = desk.review("BTC/USDC:USDC", "short")

    assert result["decision"] == "veto"
    assert result["stage"] == "pre_entry"
    assert result["pair"] == "BTC/USDC:USDC"
    assert result["side"] == "short"
    assert result["technician"]["valid"] is True
    assert runner.calls == ["desk-technician"]
    skipped = [e for e in journal.read() if e["stage"] == "skipped"]
    assert skipped and skipped[0]["status"] == "stop_too_tight"
    assert "below 0.25 ATR" in skipped[0]["payload"]["reason"]


def test_review_keeps_stop_at_a_quarter_atr(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: _snap(pair, last=105.0, atr=2.0),
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner(
        {
            "desk-technician": (
                '{"pair": "BTC/USDC:USDC", "side": "short", "valid": true, '
                '"entry_zone": [100.0, 110.0], "stop_distance": 0.005, '
                '"targets": [90.0], "rationale": "x"}'
            ),
            "desk-backtester": _contract_from_prompt,
            "desk-sentiment": '{"score": 0.0, "summary": "none"}',
            "desk-committee": '{"decision": "veto", "reasons": ["x"]}',
        }
    )
    desk = Orchestrator(config=DeskConfig(fade_setups=False), journal=journal, runner=runner)

    desk.review("BTC/USDC:USDC", "short")

    assert "desk-backtester" in runner.calls


def test_sentiment_prompt_carries_prefetched_headlines(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr("desk.orchestrator.snapshot", lambda pair: _snap(pair))
    monkeypatch.setattr(
        "desk.orchestrator.fetch_headlines",
        lambda pair: ["ARB unlock pressure", "Exchange outage denied"],
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _fade_runner()
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    desk.review("BTC/USDC:USDC", "long")

    sent_prompt = runner.prompts[2]
    assert "- ARB unlock pressure" in sent_prompt
    assert "Pre-fetched headlines (2)" in sent_prompt
    assert "Do not fetch anything" in sent_prompt


def test_review_drops_first_target_under_one_r(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: _snap(pair, last=100.0, atr=2.0),
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner(
        {
            "desk-technician": (
                '{"pair": "BTC/USDC:USDC", "side": "short", "valid": true, '
                '"entry_zone": [99.0, 101.0], "stop_distance": 0.01, '
                '"targets": [99.5], "rationale": "test"}'
            ),
        }
    )
    desk = Orchestrator(config=DeskConfig(fade_setups=False), journal=journal, runner=runner)

    result = desk.review("BTC/USDC:USDC", "short")

    assert result["decision"] == "veto"
    assert result["stage"] == "pre_entry"
    assert result["pair"] == "BTC/USDC:USDC"
    assert result["side"] == "short"
    assert result["technician"]["valid"] is True
    assert runner.calls == ["desk-technician"]
    skipped = [e for e in journal.read() if e["stage"] == "skipped"]
    assert skipped and skipped[0]["status"] == "target_too_close"
    assert "0.50R" in skipped[0]["payload"]["reason"]


def test_review_drops_target_on_the_wrong_side_of_the_entry(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: _snap(pair, last=100.0, atr=2.0),
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner(
        {
            "desk-technician": (
                '{"pair": "BTC/USDC:USDC", "side": "short", "valid": true, '
                '"entry_zone": [99.0, 101.0], "stop_distance": 0.01, '
                '"targets": [103.0], "rationale": "test"}'
            ),
        }
    )
    desk = Orchestrator(config=DeskConfig(fade_setups=False), journal=journal, runner=runner)

    result = desk.review("BTC/USDC:USDC", "short")

    assert result["stage"] == "pre_entry"
    assert result["pair"] == "BTC/USDC:USDC"
    assert result["side"] == "short"
    skipped = [e for e in journal.read() if e["stage"] == "skipped"]
    assert skipped and skipped[0]["status"] == "target_too_close"
    assert skipped[0]["payload"]["target_r"] < 0


def test_review_drops_a_faded_setup_whose_target_pays_under_one_r(tmp_path, monkeypatch):
    # The fade mirrors the target, so the distance is unchanged and a sub-1R
    # target must still be caught (the ZEC short, 2026-12-21).
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: _snap(pair, last=100.0, atr=2.0),
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner(
        {
            "desk-technician": (
                '{"pair": "BTC/USDC:USDC", "side": "short", "valid": true, '
                '"entry_zone": [99.0, 101.0], "stop_distance": 0.01, '
                '"targets": [99.5], "rationale": "test"}'
            ),
        }
    )
    desk = Orchestrator(config=DeskConfig(fade_setups=True), journal=journal, runner=runner)

    result = desk.review("BTC/USDC:USDC", "short")

    assert result["stage"] == "pre_entry"
    assert result["pair"] == "BTC/USDC:USDC"
    assert result["side"] == "long"
    assert result["technician"]["side"] == "long"
    assert result["technician"]["faded"] is True
    skipped = [e for e in journal.read() if e["stage"] == "skipped"]
    assert skipped and skipped[0]["status"] == "target_too_close"


def test_review_keeps_first_target_over_one_r(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: _snap(pair, last=100.0, atr=2.0),
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner(
        {
            "desk-technician": (
                '{"pair": "BTC/USDC:USDC", "side": "short", "valid": true, '
                '"entry_zone": [99.0, 101.0], "stop_distance": 0.01, '
                '"targets": [98.0], "rationale": "test"}'
            ),
            "desk-backtester": _contract_from_prompt,
            "desk-sentiment": '{"score": 0.0, "summary": "none"}',
            "desk-committee": '{"decision": "veto", "reasons": ["x"]}',
        }
    )
    desk = Orchestrator(config=DeskConfig(fade_setups=False), journal=journal, runner=runner)

    desk.review("BTC/USDC:USDC", "short")

    assert "desk-backtester" in runner.calls


def test_cycle_skips_when_another_cycle_holds_the_lock(tmp_path):
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    (tmp_path / "cycle.lock").write_text("{}", encoding="utf-8")
    runner = StubRunner({})
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    result = desk.cycle(["BTC/USDC:USDC"])

    assert "another desk cycle" in result["skipped"]
    assert runner.calls == []
    entries = journal.read()
    assert entries and entries[-1]["stage"] == "cycle"
    assert entries[-1]["status"] == "skipped"


def test_cycle_skip_names_the_manual_lock_holder(tmp_path):
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    (tmp_path / "cycle.lock").write_text(
        '{"pid": 4242, "source": "manual", "ts": "2026-12-22T15:25:00+00:00"}',
        encoding="utf-8",
    )
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=StubRunner({}))

    result = desk.cycle(["BTC/USDC:USDC"])

    assert "manual" in result["skipped"]
    assert "4242" in result["skipped"]


def test_cycle_start_records_the_run_source(tmp_path, monkeypatch):
    monkeypatch.setenv("DESK_RUN_SOURCE", "scheduled")
    monkeypatch.setenv("DESK_RUN_WINDOW", "us_post_open")
    monkeypatch.setattr("desk.orchestrator.has_archive", lambda pair: True)
    monkeypatch.setattr(
        "desk.orchestrator.screen_pairs", lambda pairs: _screen_result()
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    desk = Orchestrator(
        config=DeskConfig(),
        journal=journal,
        runner=StubRunner({"desk-scout": '{"candidates": []}'}),
    )

    desk.cycle(["BTC/USDC:USDC"])

    starts = [
        e for e in journal.read() if e["stage"] == "cycle" and e["status"] == "start"
    ]
    assert starts and starts[0]["payload"]["source"] == "scheduled"
    assert starts[0]["payload"]["window"] == "us_post_open"


def test_cycle_replaces_a_stale_lock(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.has_archive", lambda pair: True)
    monkeypatch.setattr(
        "desk.orchestrator.screen_pairs", lambda pairs: _screen_result()
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    lock = tmp_path / "cycle.lock"
    lock.write_text("stale", encoding="utf-8")
    old = time.time() - 4 * 3600
    os.utime(lock, (old, old))
    runner = StubRunner({"desk-scout": '{"candidates": []}'})
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    result = desk.cycle(["BTC/USDC:USDC"])

    assert "cycle_id" in result
    assert not lock.exists()


def test_review_reports_a_failed_backtest_as_error(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: _snap(pair, last=100.0, atr=2.0),
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner(
        {
            "desk-technician": (
                '{"pair": "BTC/USDC:USDC", "side": "short", "valid": true, '
                '"entry_zone": [99.0, 101.0], "stop_distance": 0.01, '
                '"targets": [98.0], "rationale": "test"}'
            ),
            "desk-backtester": '{"error": "freqtrade backtesting failed: 429 Too Many Requests"}',
        }
    )
    desk = Orchestrator(config=DeskConfig(fade_setups=False), journal=journal, runner=runner)

    result = desk.review("BTC/USDC:USDC", "short")

    assert result["stage"] == "backtester"
    assert "429" in result["error"]
    errors = [e for e in journal.read() if e["stage"] == "backtest" and e["status"] == "error"]
    assert errors


def test_scan_prepends_hotlist_candidates(tmp_path, monkeypatch):
    from desk import trigger as trig

    monkeypatch.setattr(trig, "HOTLIST_PATH", tmp_path / "hotlist.json")
    trig.save_hotlist(
        [
            {
                "pair": "APT/USDC:USDC",
                "side": "short",
                "trigger": "range_break_down",
                "level": 0.35,
                "ts": datetime.now(timezone.utc).isoformat(),
            }
        ]
    )
    monkeypatch.setattr("desk.orchestrator.has_archive", lambda pair: True)
    monkeypatch.setattr(
        "desk.orchestrator.screen_pairs", lambda pairs: _screen_result([_CANDIDATE])
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    desk = Orchestrator(
        config=DeskConfig(), journal=journal, runner=StubRunner({"desk-scout": '{"candidates": []}'})
    )

    result = desk.scan(["BTC/USDC:USDC"])

    assert [c["pair"] for c in result["candidates"][:2]] == [
        "APT/USDC:USDC",
        "BTC/USDC:USDC",
    ]
    assert result["candidates"][0]["trigger"]["trigger"] == "range_break_down"


def test_review_fade_override_disables_the_flip(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr("desk.orchestrator.snapshot", lambda pair: _snap(pair))
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=_fade_runner())

    desk.review("BTC/USDC:USDC", "long", fade=False)

    assert not [e for e in journal.read() if e["stage"] == "fade"]

def _write_old_rows(path, rows):
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def test_cycle_auto_rotates_after_completion(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.has_archive", lambda pair: True)
    monkeypatch.setattr("desk.orchestrator.screen_pairs", lambda pairs: _screen_result())
    path = tmp_path / "journal.jsonl"
    old_ts = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    _write_old_rows(
        path,
        [
            {"ts": old_ts, "cycle_id": "old-a", "stage": "scan", "status": "ok", "payload": {}},
            {"ts": old_ts, "cycle_id": "old-b", "stage": "scan", "status": "ok", "payload": {}},
        ],
    )
    journal = DecisionJournal(path, threshold=3)
    desk = Orchestrator(
        config=DeskConfig(),
        journal=journal,
        runner=StubRunner({"desk-scout": '{"candidates": []}'}),
    )

    result = desk.cycle(["BTC/USDC:USDC"])

    assert "journal_rotation" in result
    archives = sorted(journal.archive_dir.glob("journal_*.jsonl"))
    assert len(archives) == 1
    assert journal.check(include_archive=True)["ok"] is True
    assert all(e["cycle_id"] != "old-a" for e in journal.read())


def test_rotation_warning_does_not_fail_completed_cycle(tmp_path, monkeypatch):
    monkeypatch.setattr("desk.orchestrator.has_archive", lambda pair: True)
    monkeypatch.setattr("desk.orchestrator.screen_pairs", lambda pairs: _screen_result())
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    desk = Orchestrator(
        config=DeskConfig(),
        journal=journal,
        runner=StubRunner({"desk-scout": '{"candidates": []}'}),
    )

    def fail_rotation(**kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(journal, "rotate", fail_rotation)
    result = desk.cycle(["BTC/USDC:USDC"])

    assert "cycle_id" in result
    assert "disk full" in result["rotation_warning"]
    assert any(
        e["stage"] == "cycle" and e["status"] == "done" for e in journal.read()
    )


def test_parse_json_repairs_missing_commas_between_fields():
    text = (
        '{"candidates": [{"pair": "ONDO/USDC:USDC", '
        '"thesis": "Trend_down continuation toward recent breakdown." '
        '"invalidation": "Reclaim above 0.16513 invalidates."}, '
        '{"pair": "XPL/USDC:USDC", "thesis": "Failed breakout." '
        '"invalidation": "Hold above 0.03 invalidates."}]}'
    )
    result = Orchestrator.parse_json(text, required="candidates")
    assert [row["pair"] for row in result["candidates"]] == [
        "ONDO/USDC:USDC",
        "XPL/USDC:USDC",
    ]


def test_parse_json_quotes_an_unquoted_technician_rationale():
    text = """{
  "pair": "ONDO/USDC:USDC",
  "side": "short",
  "valid": true,
  "entry_zone": [0.1444, 0.14475],
  "stop_distance": 0.022,
  "targets": [0.1413, 0.1392],
  "confidence": 0.68,
  "rationale": Regime is trend_down with a -6.60% 24h move, so sellers defend 0.147.
}"""
    parsed = Orchestrator.parse_json(text, required="pair")
    assert parsed["pair"] == "ONDO/USDC:USDC"
    assert parsed["side"] == "short"
    assert parsed["valid"] is True
    assert parsed["entry_zone"] == [0.1444, 0.14475]
    assert parsed["stop_distance"] == 0.022
    assert parsed["targets"] == [0.1413, 0.1392]
    assert parsed["confidence"] == 0.68
    assert parsed["rationale"].startswith("Regime is trend_down")


def test_parse_json_quotes_a_bare_value_before_the_next_key():
    parsed = Orchestrator.parse_json('{"side": short, "valid": true}')
    assert parsed == {"side": "short", "valid": True}


def test_parse_json_repairs_missing_closing_brace_between_candidates():
    text = (
        '{"candidates": [{"pair": "ARB/USDC:USDC", "thesis": "Trend_down.", '
        '"invalidation": "Price fails to break below 0.10317 low", '
        '{"pair": "UNI/USDC:USDC", "thesis": "Trend_up.", '
        '"invalidation": "Lose 4.38."}]}'
    )
    result = Orchestrator.parse_json(text, required="candidates")
    assert [row["pair"] for row in result["candidates"]] == [
        "ARB/USDC:USDC",
        "UNI/USDC:USDC",
    ]


def _run_cycle_with_metrics(tmp_path, monkeypatch, metrics: dict, *, complete: bool = True):
    monkeypatch.setattr("desk.orchestrator.has_archive", lambda pair: True)
    monkeypatch.setattr(
        "desk.orchestrator.screen_pairs", lambda pairs: _screen_result([_CANDIDATE])
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _cycle_runner('{"decision": "agree"}')
    payload = (
        _backtest_contract(pair="BTC/USDC:USDC", side="short", **metrics)
        if complete
        else metrics
    )
    runner.outputs["desk-backtester"] = json.dumps(payload)
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)
    result = desk.cycle(["BTC/USDC:USDC"])
    return result, runner, journal


def test_metric_gate_drops_profit_factor_below_one(tmp_path, monkeypatch):
    result, runner, journal = _run_cycle_with_metrics(
        tmp_path,
        monkeypatch,
        {"trades": 40, "profit_factor": 0.737, "sharpe": 4.0},
    )
    assert "desk-sentiment" not in runner.calls
    assert "desk-committee" not in runner.calls
    assert result["agreed"] == 0
    dropped = [
        entry for entry in journal.read()
        if entry["stage"] == "backtest" and entry["status"] == "dropped"
    ]
    assert dropped and "profit factor" in dropped[0]["payload"]["reason"]


def test_metric_gate_drops_non_positive_sharpe(tmp_path, monkeypatch):
    result, runner, journal = _run_cycle_with_metrics(
        tmp_path,
        monkeypatch,
        {"trades": 40, "profit_factor": 1.2, "sharpe": -1.0},
    )
    assert "desk-sentiment" not in runner.calls
    assert "desk-committee" not in runner.calls
    dropped = [
        entry for entry in journal.read()
        if entry["stage"] == "backtest" and entry["status"] == "dropped"
    ]
    assert dropped and "Sharpe" in dropped[0]["payload"]["reason"]


def test_metric_gate_drops_fragile_walk_forward_and_low_mc(tmp_path, monkeypatch):
    result, runner, journal = _run_cycle_with_metrics(
        tmp_path,
        monkeypatch,
        {
            "trades": 40,
            "profit_factor": 1.2,
            "sharpe": 1.0,
            "walk_forward": {
                "windows": [],
                "consistency": 0.0,
                "avg_expectancy": -0.001,
                "verdict": "fragile",
            },
            "monte_carlo": {
                "iterations": 2000,
                "seed": 42,
                "prob_positive": 0.55,
                "prob_ruin": 0.1,
                "ruin_drawdown": 0.2,
                "total_return": {"p05": -0.1, "p50": 0.0, "p95": 0.1},
                "max_drawdown": {"p50": 0.02, "p95": 0.05},
                "verdict": "fragile",
            },
        },
    )
    assert "desk-sentiment" not in runner.calls
    assert "desk-committee" not in runner.calls
    dropped = [
        entry for entry in journal.read()
        if entry["stage"] == "backtest" and entry["status"] == "dropped"
    ]
    reason = dropped[0]["payload"]["reason"]
    assert "walk-forward" in reason
    assert "Monte Carlo" in reason


def test_backtest_contract_rejects_trimmed_output(tmp_path, monkeypatch):
    result, runner, journal = _run_cycle_with_metrics(
        tmp_path,
        monkeypatch,
        {"trades": 40, "expectancy": 0.001},
        complete=False,
    )
    assert "desk-sentiment" not in runner.calls
    errors = [
        entry for entry in journal.read()
        if entry["stage"] == "backtest" and entry["status"] == "error"
    ]
    assert errors and "missing fields" in errors[0]["payload"]["error"]
    assert result["agreed"] == 0


def test_backtest_contract_rejects_wrong_identity_and_nested_fields():
    full = _backtest_contract(pair="BTC/USDC:USDC", side="short")
    assert Orchestrator.backtest_contract_problem(
        full, pair="BTC/USDC:USDC", side="short"
    ) is None
    wrong_side = {**full, "side": "long"}
    assert "does not match" in Orchestrator.backtest_contract_problem(
        wrong_side, pair="BTC/USDC:USDC", side="short"
    )
    missing_metadata = dict(full)
    missing_metadata.pop("primary_share")
    assert "primary_share" in Orchestrator.backtest_contract_problem(
        missing_metadata, pair="BTC/USDC:USDC", side="short"
    )
    partial_mc = {**full, "monte_carlo": {"iterations": 2000, "verdict": "fragile"}}
    assert "monte_carlo missing fields" in Orchestrator.backtest_contract_problem(
        partial_mc, pair="BTC/USDC:USDC", side="short"
    )
    bad_window = {
        **full,
        "walk_forward": {
            **full["walk_forward"],
            "windows": [{"window": 1, "trades": 10}],
        },
    }
    assert "walk_forward window 0 missing fields" in Orchestrator.backtest_contract_problem(
        bad_window, pair="BTC/USDC:USDC", side="short"
    )


def test_backtest_contract_allows_zero_trade_and_too_few_trade_shapes():
    zero = _backtest_contract(
        pair="BTC/USDC:USDC",
        side="short",
        trades=0,
        low_sample=True,
        walk_forward={
            "windows": [],
            "consistency": 0.0,
            "avg_expectancy": 0.0,
            "verdict": "too few trades",
        },
        monte_carlo={"iterations": 0, "verdict": "too few trades"},
    )
    for key in ("trades_per_pair", "primary_share", "primary"):
        zero.pop(key)
    assert Orchestrator.backtest_contract_problem(
        zero, pair="BTC/USDC:USDC", side="short"
    ) is None


def test_desk_prompts_keep_target_and_full_backtest_contract():
    root = Path(__file__).resolve().parents[2]
    technician = (root / ".opencode" / "agents" / "desk-technician.md").read_text(
        encoding="utf-8"
    )
    assert "at least 1R" in technician
    assert "never use" in technician and "glob, grep, read, shell or execute" in technician
    backtester = (root / ".opencode" / "agents" / "desk-backtester.md").read_text(
        encoding="utf-8"
    )
    match = re.search(r'(\{"pair".*\})', backtester, re.S)
    assert match is not None
    example = json.loads(match.group(1))
    assert set(BACKTEST_REQUIRED_KEYS) <= set(example)
    assert len(BACKTEST_REQUIRED_KEYS) == 25


def test_metric_gate_fails_closed_when_pf_or_sharpe_missing():
    reason = Orchestrator.backtest_drop_reason({"trades": 40, "expectancy": 0.001})
    assert "profit_factor missing" in reason
    assert "sharpe missing" in reason


def test_sync_closes_uses_archived_close_entries(tmp_path):
    path = tmp_path / "journal.jsonl"
    journal = DecisionJournal(path, rules_version=2)
    journal.append(
        cycle_id="c1",
        stage="close",
        status="stop_loss",
        pair="BTC/USDC:USDC",
        side="long",
        payload={"trade_id": 7, "profit_abs": -1.0},
    )
    DecisionJournal(path, rules_version=3).rotate(reason="rules")
    assert journal.read() == []

    seen: dict = {}

    class ClosedAPI:
        def trades(self, limit=50, order_by_id=True):
            seen["limit"] = limit
            seen["order_by_id"] = order_by_id
            return {
                "trades": [
                    {
                        "trade_id": 7,
                        "is_open": False,
                        "pair": "BTC/USDC:USDC",
                        "is_short": False,
                        "exit_reason": "stop_loss",
                        "profit_abs": -1.0,
                    }
                ]
            }

    desk = Orchestrator(
        config=DeskConfig(), journal=journal, runner=StubRunner({}), api=ClosedAPI()
    )
    result = desk.sync_closes("c2")
    assert result["synced"] == 0
    assert "error" not in result
    assert seen["order_by_id"] is False
    close_rows = [
        e for e in journal.read(include_archive=True) if e.get("stage") == "close"
    ]
    assert len(close_rows) == 1


def test_loss_cooldown_reads_newest_closes(tmp_path):
    seen: dict = {}

    class RecentLossAPI:
        def trades(self, limit=50, order_by_id=True):
            seen["limit"] = limit
            seen["order_by_id"] = order_by_id
            return {
                "trades": [
                    {
                        "trade_id": 52,
                        "is_open": False,
                        "pair": "SUPER/USDC:USDC",
                        "is_short": False,
                        "close_date": datetime.now(timezone.utc).isoformat(),
                        "close_profit_abs": -11.99,
                    }
                ]
            }

    desk = Orchestrator(
        config=DeskConfig(),
        journal=DecisionJournal(tmp_path / "journal.jsonl"),
        runner=StubRunner({}),
        api=RecentLossAPI(),
    )
    reason = desk.loss_cooldown("SUPER/USDC:USDC", "long")
    assert seen["order_by_id"] is False
    assert reason is not None
    assert "SUPER/USDC:USDC long" in reason


def test_review_rejects_stale_snapshot_after_refresh(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    refresh_calls = []

    def fake_refresh(self, pairs, cycle_id=None):
        refresh_calls.append((pairs, cycle_id))
        return {"returncode": 0}

    monkeypatch.setattr(Orchestrator, "refresh_archive", fake_refresh)
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: _snap(pair, age_min=25.0),
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _fade_runner()
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    result = desk.review("BTC/USDC:USDC", "long", cycle_id="stale1")

    assert result["decision"] == "veto"
    assert result["stage"] == "pre_entry"
    assert result["pair"] == "BTC/USDC:USDC"
    assert result["side"] == "long"
    assert "snapshot stale" in result["drop_reason"]
    assert runner.calls == []
    assert refresh_calls == [(["BTC/USDC:USDC"], "stale1")]
    skipped = [e for e in journal.read() if e["stage"] == "skipped"]
    assert skipped and skipped[0]["status"] == "stale_snapshot"
    payload = skipped[0]["payload"]
    assert payload["check"] == "before_technician"
    assert payload["archive_age_min"] == 25.0
    assert payload["max_snapshot_age_min"] == 2.0


def test_review_rejects_uni68_nine_minute_snapshot_under_two_minute_default(
    tmp_path, monkeypatch
):
    """UNI #68 snapshot was 9.3m old and slipped under the old 10m default."""
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    refresh_calls = []
    monkeypatch.setattr(
        Orchestrator,
        "refresh_archive",
        lambda self, pairs, cycle_id=None: refresh_calls.append((pairs, cycle_id))
        or {"returncode": 0},
    )
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: _snap(pair, age_min=9.3),
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _fade_runner()
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    result = desk.review("UNI/USDC:USDC", "short", cycle_id="uni68")

    assert result["decision"] == "veto"
    assert result["stage"] == "pre_entry"
    assert "archive_age 9.3m exceeds 2m limit" in result["drop_reason"]
    assert runner.calls == []
    assert refresh_calls == [(["UNI/USDC:USDC"], "uni68")]
    skipped = [e for e in journal.read() if e["stage"] == "skipped"]
    assert skipped and skipped[0]["status"] == "stale_snapshot"
    assert skipped[0]["payload"]["check"] == "before_technician"
    assert skipped[0]["payload"]["max_snapshot_age_min"] == 2.0


def test_review_refreshes_stale_snapshot_once_then_continues(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    state = {"refreshed": False}
    refresh_calls = []

    def fake_snapshot(pair):
        return _snap(pair, age_min=2.0 if state["refreshed"] else 20.0)

    def fake_refresh(self, pairs, cycle_id=None):
        refresh_calls.append((pairs, cycle_id))
        state["refreshed"] = True
        return {"returncode": 0}

    monkeypatch.setattr("desk.orchestrator.snapshot", fake_snapshot)
    monkeypatch.setattr(Orchestrator, "refresh_archive", fake_refresh)
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _fade_runner()
    desk = Orchestrator(config=DeskConfig(fade_setups=False), journal=journal, runner=runner)

    result = desk.review("BTC/USDC:USDC", "long", cycle_id="fresh1")

    assert "desk-backtester" in runner.calls
    assert refresh_calls == [(["BTC/USDC:USDC"], "fresh1")]
    assert result["market"]["archive_age_min"] == 2.0
    assert not [
        e for e in journal.read()
        if e["stage"] == "skipped" and e["status"] == "stale_snapshot"
    ]


def test_review_fails_closed_when_snapshot_age_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: {"pair": pair, "last": 105.0},
    )
    monkeypatch.setattr(
        Orchestrator,
        "refresh_archive",
        lambda self, pairs, cycle_id=None: {"returncode": 0},
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _fade_runner()
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    result = desk.review("BTC/USDC:USDC", "long")

    assert result["stage"] == "pre_entry"
    assert "archive age missing" in result["drop_reason"]
    assert runner.calls == []
    skipped = [e for e in journal.read() if e["stage"] == "skipped"]
    assert skipped and skipped[0]["status"] == "stale_snapshot"


def test_review_rechecks_snapshot_after_technician(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    state = {"reads": 0}

    def fake_snapshot(pair):
        state["reads"] += 1
        # Fresh before the technician, stale by the time the technician returns.
        return _snap(pair, age_min=2.0 if state["reads"] == 1 else 18.0)

    refresh_calls = []
    monkeypatch.setattr("desk.orchestrator.snapshot", fake_snapshot)
    monkeypatch.setattr(
        Orchestrator,
        "refresh_archive",
        lambda self, pairs, cycle_id=None: refresh_calls.append((pairs, cycle_id)) or {"returncode": 0},
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _fade_runner()
    desk = Orchestrator(config=DeskConfig(fade_setups=False), journal=journal, runner=runner)

    result = desk.review("BTC/USDC:USDC", "long", cycle_id="late1")

    assert result["stage"] == "pre_entry"
    assert runner.calls == ["desk-technician"]
    assert refresh_calls == [(["BTC/USDC:USDC"], "late1")]
    skipped = [e for e in journal.read() if e["stage"] == "skipped"]
    assert skipped and skipped[0]["status"] == "stale_snapshot"
    assert skipped[0]["payload"]["check"] == "after_technician"
    assert skipped[0]["payload"]["archive_age_min"] == 18.0


def test_review_refreshes_snapshot_that_goes_stale_during_technician(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    state = {"reads": 0, "refreshed": False}

    def fake_snapshot(pair):
        state["reads"] += 1
        if state["reads"] == 1:
            return _snap(pair, age_min=2.0)
        return _snap(pair, age_min=2.0 if state["refreshed"] else 15.0)

    def fake_refresh(self, pairs, cycle_id=None):
        state["refreshed"] = True
        return {"returncode": 0}

    monkeypatch.setattr("desk.orchestrator.snapshot", fake_snapshot)
    monkeypatch.setattr(Orchestrator, "refresh_archive", fake_refresh)
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _fade_runner()
    desk = Orchestrator(config=DeskConfig(fade_setups=False), journal=journal, runner=runner)

    result = desk.review("BTC/USDC:USDC", "long")

    assert "desk-backtester" in runner.calls
    assert result["market"]["archive_age_min"] == 2.0


@pytest.mark.parametrize(
    ("mark", "direction", "expected_drift"),
    [(110.6, "above", 0.6 / 110), (99.4, "below", 0.6 / 100)],
)
def test_review_rejects_mark_outside_entry_zone(
    tmp_path, monkeypatch, mark, direction, expected_drift
):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: _snap(pair, last=mark, atr=2.0),
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _fade_runner()
    desk = Orchestrator(config=DeskConfig(fade_setups=False), journal=journal, runner=runner)

    result = desk.review("BTC/USDC:USDC", "long")

    assert result["decision"] == "veto"
    assert result["stage"] == "pre_entry"
    assert f"{direction} the entry zone" in result["drop_reason"]
    assert runner.calls == ["desk-technician"]
    skipped = [e for e in journal.read() if e["stage"] == "skipped"]
    assert skipped and skipped[0]["status"] == "mark_outside_entry_zone"
    payload = skipped[0]["payload"]
    assert payload["mark"] == mark
    assert payload["entry_zone"] == [100.0, 110.0]
    assert payload["drift_direction"] == direction
    assert payload["drift"] == pytest.approx(expected_drift, abs=1e-6)
    assert payload["max_entry_zone_drift"] == 0.005
    assert payload["archive_age_min"] == 2.0
    assert result["market"]["zone_drift"] == payload["drift"]


def test_review_allows_mark_near_entry_zone_edge_within_tolerance(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: _snap(pair, last=110.54, atr=2.0),
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _fade_runner()
    desk = Orchestrator(config=DeskConfig(fade_setups=False), journal=journal, runner=runner)

    result = desk.review("BTC/USDC:USDC", "long")

    assert "desk-backtester" in runner.calls
    assert result["market"]["zone_drift"] == pytest.approx(0.54 / 110, abs=1e-6)


@pytest.mark.parametrize("bad_zone", [False, True])
def test_review_rejects_missing_or_invalid_entry_zone(tmp_path, monkeypatch, bad_zone):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    zone = '"entry_zone": [110.0, 100.0], ' if bad_zone else ""
    tech = (
        '{"pair": "BTC/USDC:USDC", "side": "long", "valid": true, '
        f'{zone}"stop_distance": 0.02, "targets": [120.0], "rationale": "test"}}'
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner({"desk-technician": tech})
    desk = Orchestrator(config=DeskConfig(fade_setups=False), journal=journal, runner=runner)

    result = desk.review("BTC/USDC:USDC", "long")

    assert result["decision"] == "veto"
    assert result["stage"] == "pre_entry"
    assert runner.calls == ["desk-technician"]
    skipped = [e for e in journal.read() if e["stage"] == "skipped"]
    assert skipped and skipped[0]["status"] == "entry_zone_invalid"


def test_review_committee_prompt_and_journal_carry_market_context(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: _snap(pair, last=105.0, atr=2.0, age_min=1.5),
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = _fade_runner()
    desk = Orchestrator(config=DeskConfig(fade_setups=False), journal=journal, runner=runner)

    result = desk.review("BTC/USDC:USDC", "long")

    prompt = runner.prompts[3]
    assert "Market check: mark=105, snapshot_age=1.5m (max 2m)" in prompt
    assert "entry_zone=[100, 110]" in prompt
    assert "zone_drift=0.00% (max 0.50%)" in prompt
    expected = {
        "mark": 105.0,
        "archive_age_min": 1.5,
        "entry_zone": [100.0, 110.0],
        "zone_drift": 0.0,
    }
    assert result["market"] == expected
    committee_row = next(
        e for e in journal.read()
        if e["stage"] == "committee" and e["status"] == "veto"
    )
    assert committee_row["payload"]["market"] == expected


def test_trade_context_carries_market_context(tmp_path):
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=StubRunner({}))
    review = {
        "technician": {"side": "long", "faded": False},
        "committee": {"decision": "agree", "leverage": 3.0},
        "market": {
            "mark": 105.0,
            "archive_age_min": 1.5,
            "entry_zone": [100.0, 110.0],
            "zone_drift": 0.0,
        },
    }

    desk.journal_trade_context(
        "cid",
        "BTC/USDC:USDC",
        "long",
        review,
        {
            "decision": {"approved": True, "leverage": 3.0},
            "result": {"trade_id": 51, "open_rate": 105.25},
        },
        0.02,
        3.0,
    )

    row = next(e for e in journal.read() if e["stage"] == "trade_context")
    assert row["payload"]["mark"] == 105.0
    assert row["payload"]["archive_age_min"] == 1.5
    assert row["payload"]["open_rate"] == 105.25
    assert row["payload"]["entry_zone"] == [100.0, 110.0]
    assert row["payload"]["zone_drift"] == 0.0


def test_config_default_snapshot_age_is_two_minutes(monkeypatch):
    monkeypatch.delenv("DESK_MAX_SNAPSHOT_AGE_MIN", raising=False)
    assert DeskConfig().max_snapshot_age_min == 2.0
    assert DeskConfig.from_env().max_snapshot_age_min == 2.0


def test_config_reads_entry_guard_env(monkeypatch):
    monkeypatch.setenv("DESK_MAX_SNAPSHOT_AGE_MIN", "7.5")
    monkeypatch.setenv("DESK_MAX_ENTRY_ZONE_DRIFT", "0.0025")
    config = DeskConfig.from_env()
    assert config.max_snapshot_age_min == 7.5
    assert config.max_entry_zone_drift == 0.0025
