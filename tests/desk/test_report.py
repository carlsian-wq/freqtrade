"""Report formatter tests for the desk brain."""

from desk.report import cycle_reviews, format_brief, latest_cycle


def _review() -> dict:
    return {
        "cycle_id": "abc",
        "technician": {
            "pair": "BTC/USDC:USDC",
            "side": "long",
            "valid": True,
            "stop_distance": 0.0086,
            "rationale": "pullback shelf",
        },
        "backtest": {
            "trades": 7,
            "win_rate": 0.571,
            "profit_factor": 1.106,
            "expectancy": 0.00043,
            "max_drawdown": 0.00047,
            "sharpe": 2.22,
            "low_sample": True,
            "bars": 4800,
            "timeframe": "1h",
            "history": "archive + hyperliquid 1h fetch",
        },
        "sentiment": {"score": 0.0, "summary": "no news data"},
        "committee": {
            "decision": "veto",
            "confidence": 0.92,
            "reasons": ["only 7 trades", "neutral sentiment"],
            "leverage": 2.0,
            "stop_distance": 0.0086,
            "size_hint": "no position",
        },
    }


def test_format_brief_has_plain_sections():
    text = format_brief(_review())
    assert "BTC/USDC:USDC  LONG" in text
    assert "Decision: VETO by committee (confidence 92%)" in text
    assert "7 trades" in text
    assert "LOW SAMPLE" in text
    assert "only 7 trades" in text
    assert "leverage 2x" in text
    json_like = text.count("{")
    assert json_like == 0


def test_format_brief_handles_early_veto():
    review = {
        "cycle_id": "x",
        "decision": "veto",
        "stage": "technician",
        "technician": {"pair": "ETH/USDC:USDC", "side": "short", "valid": False},
    }
    text = format_brief(review)
    assert "ETH/USDC:USDC  SHORT" in text
    assert "Decision: VETO at the technician stage" in text
    assert "Backtest: not run" in text


def test_format_brief_handles_technician_drop():
    review = {
        "cycle_id": "y",
        "technician": {"pair": "TRUMP/USDC:USDC", "side": "long", "valid": False},
    }
    text = format_brief(review)
    assert "TRUMP/USDC:USDC  LONG" in text
    assert "Decision: DROPPED by technician" in text


def test_format_brief_handles_backtest_drop():
    review = {
        "cycle_id": "z",
        "decision": "veto",
        "stage": "backtester",
        "drop_reason": "only 8 trades, below the 30-trade bar",
        "backtest": {"trades": 8},
    }
    text = format_brief(review)
    assert "Decision: DROPPED at backtest (only 8 trades, below the 30-trade bar)" in text


def test_cycle_reviews_reconstructs_backtest_drop():
    entries = [
        {
            "ts": "2026-12-16T05:31:00+00:00",
            "cycle_id": "d",
            "stage": "technician",
            "status": "ok",
            "payload": {
                "agent": "desk-technician",
                "output": '{"pair": "TRUMP/USDC:USDC", "side": "long", "valid": true}',
            },
        },
        {
            "ts": "2026-12-16T05:32:00+00:00",
            "cycle_id": "d",
            "stage": "backtest",
            "status": "ok",
            "payload": {"agent": "desk-backtester", "output": '{"trades": 10, "low_sample": true}'},
        },
        {
            "ts": "2026-12-16T05:32:25+00:00",
            "cycle_id": "d",
            "stage": "backtest",
            "status": "dropped",
            "payload": {"reason": "only 10 trades, below the 30-trade bar", "backtest": {"trades": 10}},
        },
    ]
    reviews = cycle_reviews(entries)
    assert reviews[0]["decision"] == "dropped"
    assert reviews[0]["drop_reason"] == "only 10 trades, below the 30-trade bar"
    assert "DROPPED at backtest" in format_brief(reviews[0])


def test_latest_cycle_parses_journal_entries():
    entries = [
        {
            "ts": "2026-12-13T20:00:00+00:00",
            "cycle_id": "c0",
            "stage": "committee",
            "status": "agree",
            "payload": {"decision": "agree"},
        },
        {
            "ts": "2026-12-13T20:01:00+00:00",
            "cycle_id": "c1",
            "stage": "technician",
            "status": "ok",
            "payload": {"agent": "desk-technician", "output": '{"valid": true, "pair": "BTC/USDC:USDC", "side": "long"}'},
        },
        {
            "ts": "2026-12-13T20:02:00+00:00",
            "cycle_id": "c1",
            "stage": "committee",
            "status": "veto",
            "payload": {"decision": "veto", "reasons": ["low sample"]},
        },
    ]
    review = latest_cycle(entries)
    assert review["technician"]["valid"] is True
    assert review["committee"]["decision"] == "veto"
    assert review["ts"] == "2026-12-13T20:02:00+00:00"


def test_latest_cycle_empty():
    assert latest_cycle([]) == {}


def test_cycle_reviews_groups_newest_first():
    entries = [
        {"cycle_id": "a", "stage": "committee", "status": "veto", "payload": {"decision": "veto"}},
        {
            "cycle_id": "b",
            "stage": "technician",
            "status": "ok",
            "payload": {"valid": True, "pair": "X/USDC:USDC"},
        },
        {"cycle_id": "b", "stage": "committee", "status": "agree", "payload": {"decision": "agree"}},
    ]
    reviews = cycle_reviews(entries, limit=5)
    assert [review["cycle_id"] for review in reviews] == ["b", "a"]
    assert reviews[0]["committee"]["decision"] == "agree"


def test_cycle_reviews_skips_non_review_cycles():
    entries = [{"cycle_id": "c", "stage": "scan", "status": "ok", "payload": {"agent": "desk-scout"}}]
    assert cycle_reviews(entries) == []
