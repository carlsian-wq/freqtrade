"""Orchestrator fail-closed tests."""

import os
import time
from datetime import datetime, timezone

import pytest

from desk.agent_runner import AgentError
from desk.config import DeskConfig
from desk.journal import DecisionJournal
from desk.orchestrator import Orchestrator


@pytest.fixture(autouse=True)
def _no_news(monkeypatch):
    # Keep the sentiment stage offline and deterministic in these tests.
    monkeypatch.setattr("desk.orchestrator.fetch_headlines", lambda pair: [])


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
                '"stop_distance": 0.02, "rationale": "test"}'
            ),
            "desk-backtester": AgentError("timed out"),
        }
    )
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    result = desk.review("BTC/USDC:USDC", "long")

    assert result["decision"] == "veto"
    assert result["stage"] == "backtester"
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
    assert runner.calls == ["desk-technician"]


def _cycle_runner(committee: str) -> StubRunner:
    return StubRunner(
        {
            "desk-scout": '{"candidates": [{"pair": "BTC/USDC:USDC", "side": "long", "score": 0.8}]}',
            "desk-technician": (
                '{"pair": "BTC/USDC:USDC", "side": "long", "valid": true, '
                '"stop_distance": 0.02, "rationale": "x"}'
            ),
            "desk-backtester": (
                '{"trades": 40, "win_rate": 0.5, "profit_factor": 1.1, '
                '"expectancy": 0.001, "max_drawdown": 0.01, "sharpe": 1.0, '
                '"avg_duration_min": 10, "low_sample": false}'
            ),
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
    runner.outputs["desk-backtester"] = '{"trades": 8, "low_sample": true, "expectancy": 0.001}'
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=runner)

    result = desk.cycle(["BTC/USDC:USDC"])

    assert "desk-sentiment" not in runner.calls
    assert "desk-committee" not in runner.calls
    dropped = [e for e in journal.read() if e["status"] == "dropped" and e["stage"] == "backtest"]
    assert dropped and "below the 30-trade bar" in dropped[0]["payload"]["reason"]
    assert result["agreed"] == 0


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

    def __init__(self, trades: list[dict] | None = None):
        self.entered: list[dict] = []
        self._trades = trades or []

    def balance(self):
        return {"total": 10000.0}

    def open_trades(self):
        return self._trades

    def trades(self, limit=50):
        return {"trades": []}

    def forceenter(self, pair, side, stake_amount, leverage, entry_tag):
        self.entered.append(
            {"pair": pair, "side": side, "stake": stake_amount, "leverage": leverage, "tag": entry_tag}
        )
        return {"trade_id": 42}


class FakeState:
    def roll_day(self, equity):
        pass

    def update_daily_lock(self, equity, cap):
        return False

    def save(self):
        pass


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
            "desk-backtester": '{"trades": 40, "expectancy": 0.001}',
            "desk-sentiment": '{"score": 0.0, "summary": "none"}',
            "desk-committee": '{"decision": "veto", "confidence": 0.9, "reasons": ["x"]}',
        }
    )


def test_review_fades_setup_before_backtest(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr("desk.orchestrator.snapshot", lambda pair: {"pair": pair, "last": 105.0})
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
    monkeypatch.setattr("desk.orchestrator.snapshot", lambda pair: {"pair": pair, "last": 105.0})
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
    monkeypatch.setattr("desk.orchestrator.snapshot", lambda pair: {"pair": pair, "last": 105.0})
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner(
        {
            "desk-technician": (
                '{"pair": "BTC/USDC:USDC", "side": "short", "valid": true, '
                '"entry_zone": [100.0, 110.0], "stop_distance": 0.02, '
                '"targets": [90.0], "rationale": "x"}'
            ),
            "desk-backtester": '{"trades": 40, "expectancy": 0.001}',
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
        lambda pair: {"pair": pair, "last": 100.0, "atr": 2.0},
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
    assert runner.calls == ["desk-technician"]
    skipped = [e for e in journal.read() if e["stage"] == "skipped"]
    assert skipped and skipped[0]["status"] == "stop_too_tight"
    assert "below 0.25 ATR" in skipped[0]["payload"]["reason"]


def test_review_keeps_stop_at_a_quarter_atr(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: {"pair": pair, "last": 105.0, "atr": 2.0},
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner(
        {
            "desk-technician": (
                '{"pair": "BTC/USDC:USDC", "side": "short", "valid": true, '
                '"entry_zone": [100.0, 110.0], "stop_distance": 0.005, '
                '"targets": [90.0], "rationale": "x"}'
            ),
            "desk-backtester": '{"trades": 40, "expectancy": 0.001}',
            "desk-sentiment": '{"score": 0.0, "summary": "none"}',
            "desk-committee": '{"decision": "veto", "reasons": ["x"]}',
        }
    )
    desk = Orchestrator(config=DeskConfig(fade_setups=False), journal=journal, runner=runner)

    desk.review("BTC/USDC:USDC", "short")

    assert "desk-backtester" in runner.calls


def test_sentiment_prompt_carries_prefetched_headlines(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr("desk.orchestrator.snapshot", lambda pair: {"pair": pair, "last": 105.0})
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
        lambda pair: {"pair": pair, "last": 100.0, "atr": 2.0},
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
    assert runner.calls == ["desk-technician"]
    skipped = [e for e in journal.read() if e["stage"] == "skipped"]
    assert skipped and skipped[0]["status"] == "target_too_close"
    assert "0.50R" in skipped[0]["payload"]["reason"]


def test_review_drops_target_on_the_wrong_side_of_the_entry(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: {"pair": pair, "last": 100.0, "atr": 2.0},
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
    skipped = [e for e in journal.read() if e["stage"] == "skipped"]
    assert skipped and skipped[0]["status"] == "target_too_close"
    assert skipped[0]["payload"]["target_r"] < 0


def test_review_drops_a_faded_setup_whose_target_pays_under_one_r(tmp_path, monkeypatch):
    # The fade mirrors the target, so the distance is unchanged and a sub-1R
    # target must still be caught (the ZEC short, 2026-12-21).
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: {"pair": pair, "last": 100.0, "atr": 2.0},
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
    skipped = [e for e in journal.read() if e["stage"] == "skipped"]
    assert skipped and skipped[0]["status"] == "target_too_close"


def test_review_keeps_first_target_over_one_r(tmp_path, monkeypatch):
    monkeypatch.setattr(Orchestrator, "_model_chain", lambda self, agent: ["model/only"])
    monkeypatch.setattr(
        "desk.orchestrator.snapshot",
        lambda pair: {"pair": pair, "last": 100.0, "atr": 2.0},
    )
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    runner = StubRunner(
        {
            "desk-technician": (
                '{"pair": "BTC/USDC:USDC", "side": "short", "valid": true, '
                '"entry_zone": [99.0, 101.0], "stop_distance": 0.01, '
                '"targets": [98.0], "rationale": "test"}'
            ),
            "desk-backtester": '{"trades": 40, "expectancy": 0.001}',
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
        lambda pair: {"pair": pair, "last": 100.0, "atr": 2.0},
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
    monkeypatch.setattr("desk.orchestrator.snapshot", lambda pair: {"pair": pair, "last": 105.0})
    journal = DecisionJournal(tmp_path / "journal.jsonl")
    desk = Orchestrator(config=DeskConfig(), journal=journal, runner=_fade_runner())

    desk.review("BTC/USDC:USDC", "long", fade=False)

    assert not [e for e in journal.read() if e["stage"] == "fade"]
