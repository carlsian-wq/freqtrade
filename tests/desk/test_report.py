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


def test_in_flight_cycle_reads_pending_with_last_stage():
    entries = [
        {
            "cycle_id": "p",
            "stage": "technician",
            "status": "ok",
            "payload": {"output": '{"pair": "FIL/USDC:USDC", "side": "short", "valid": true}'},
        },
        {"cycle_id": "p", "stage": "backtest", "status": "ok", "payload": {}},
        {"cycle_id": "p", "stage": "sentiment", "status": "ok", "payload": {}},
        {"cycle_id": "p", "stage": "committee", "status": "ok", "payload": {}},
    ]
    review = latest_cycle(entries)
    assert review["last_stage"] == "committee"
    text = format_brief(review)
    assert "Decision: PENDING at the committee stage" in text
    assert "Decision: ?" not in text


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


def test_format_brief_pre_entry_drop_shows_pair_side_and_stage():
    review = {
        "cycle_id": "p",
        "decision": "veto",
        "stage": "pre_entry",
        "pair": "DOGE/USDC:USDC",
        "side": "long",
        "drop_reason": (
            "first target 0.705 is 0.56R from entry "
            "(reward 0.01 vs risk 0.0180005), below 1R"
        ),
        "technician": {
            "pair": "DOGE/USDC:USDC",
            "side": "long",
            "valid": True,
            "faded": True,
            "rationale": "breakdown continuation",
        },
    }
    text = format_brief(review)
    assert text.startswith("DOGE/USDC:USDC  LONG")
    assert "?  ?" not in text
    assert "Faded: desk trades LONG" in text
    assert "Decision: SKIPPED at pre-entry - first target 0.705 is 0.56R" in text
    assert "DROPPED at backtest" not in text
    assert "Backtest:" not in text


def test_format_brief_backtest_drop_shows_pair_side():
    review = {
        "cycle_id": "b",
        "decision": "veto",
        "stage": "backtester",
        "pair": "TAO/USDC:USDC",
        "side": "long",
        "drop_reason": "Monte Carlo P(profit) 51% is below 60%",
        "technician": {
            "pair": "TAO/USDC:USDC",
            "side": "long",
            "valid": True,
            "rationale": "range fade",
        },
        "backtest": {
            "trades": 106,
            "win_rate": 0.4151,
            "profit_factor": 1.03,
            "expectancy": 0.0003,
            "max_drawdown": 0.0035,
            "sharpe": 0.55,
        },
    }
    text = format_brief(review)
    assert text.startswith("TAO/USDC:USDC  LONG")
    assert "?  ?" not in text
    assert "Decision: DROPPED at backtest (Monte Carlo P(profit) 51% is below 60%)" in text
    assert "Backtest: 106 trades" in text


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


def test_cycle_reviews_keeps_a_technician_json_error():
    entries = [
        {
            "ts": "2026-12-28T16:21:31+00:00",
            "cycle_id": "ondo",
            "stage": "technician",
            "status": "ok",
            "pair": "ONDO/USDC:USDC",
            "side": "short",
            "payload": {"output": '{ "pair": "ONDO/USDC:USDC", "rationale": not json }'},
        },
        {
            "ts": "2026-12-28T16:21:31+00:00",
            "cycle_id": "ondo",
            "stage": "technician",
            "status": "error",
            "pair": "ONDO/USDC:USDC",
            "side": "short",
            "payload": {"error": "agent output has no valid JSON object"},
        },
    ]
    reviews = cycle_reviews(entries)
    assert len(reviews) == 1
    brief = format_brief(reviews[0])
    assert "ONDO/USDC:USDC  SHORT" in brief
    assert "Decision: ERROR at the technician stage" in brief
    assert "no valid JSON object" in brief


def test_brief_shows_risk_rejection():
    review = {
        **_review(),
        "committee": {"decision": "agree", "confidence": 0.8},
        "risk": {
            "status": "rejected",
            "decision": {"approved": False, "violations": ["short position cap reached (2/2)"]},
        },
    }
    text = format_brief(review)
    assert "Execution: RISK REJECTED - short position cap reached (2/2)" in text


def test_brief_shows_submitted_execution():
    review = {
        **_review(),
        "committee": {"decision": "agree", "confidence": 0.8},
        "risk": {
            "status": "approved",
            "decision": {"approved": True, "margin": 250.0, "leverage": 3.0},
        },
        "execute": {"status": "submitted", "trade_id": 5},
    }
    text = format_brief(review)
    assert "Execution: SUBMITTED trade 5 (margin 250.00, 3x)" in text


def test_latest_cycle_captures_risk_and_execute():
    entries = [
        {"cycle_id": "e", "stage": "committee", "status": "agree", "payload": {"decision": "agree"}},
        {
            "cycle_id": "e",
            "stage": "risk",
            "status": "rejected",
            "payload": {"decision": {"approved": False, "violations": ["x"]}},
        },
        {"cycle_id": "e", "stage": "execute", "status": "submitted", "payload": {"result": {"trade_id": 7}}},
    ]
    review = latest_cycle(entries)
    assert review["risk"]["status"] == "rejected"
    assert review["execute"]["trade_id"] == 7


def test_close_only_cycle_gets_its_own_brief():
    entries = [
        {
            "cycle_id": "f",
            "stage": "close",
            "status": "stop_loss",
            "pair": "SOL/USDC:USDC",
            "side": "short",
            "payload": {
                "trade_id": 2,
                "open_rate": 60.178,
                "close_rate": 61.4,
                "profit_abs": -12.34,
                "profit_ratio": -0.021,
                "funding_fees": -0.42,
                "close_date": "2026-12-20 03:12:00",
            },
        }
    ]
    reviews = cycle_reviews(entries)
    assert reviews and reviews[0]["closed"][0]["trade_id"] == 2
    text = format_brief(reviews[0])
    assert "CLOSED SOL/USDC:USDC SHORT: stop_loss" in text
    assert "P/L -12.34 USDC (-2.10%)" in text
    assert "funding -0.42" in text
    assert "60.178 -> 61.4" in text


def test_review_with_close_shows_both():
    entries = [
        {"cycle_id": "g", "stage": "technician", "status": "ok", "payload": {"output": '{"pair": "BTC/USDC:USDC", "side": "long", "valid": true}'}},
        {"cycle_id": "g", "stage": "committee", "status": "veto", "payload": {"decision": "veto", "reasons": ["x"]}},
        {
            "cycle_id": "g",
            "stage": "close",
            "status": "exit_signal",
            "pair": "TAO/USDC:USDC",
            "side": "short",
            "payload": {"trade_id": 3, "profit_abs": 5.0, "profit_ratio": 0.01},
        },
    ]
    text = format_brief(latest_cycle(entries))
    assert "Decision: VETO by committee" in text
    assert "CLOSED TAO/USDC:USDC SHORT: exit_signal" in text
    assert "P/L +5.00 USDC" in text


def test_brief_explains_mark_through_stop_skip():
    entries = [
        {
            "cycle_id": "h",
            "stage": "technician",
            "status": "ok",
            "payload": {"output": '{"pair": "TRUMP/USDC:USDC", "side": "long", "valid": true}'},
        },
        {"cycle_id": "h", "stage": "fade", "status": "applied", "pair": "TRUMP/USDC:USDC", "side": "short", "payload": {}},
        {
            "cycle_id": "h",
            "stage": "skipped",
            "status": "mark_through_stop",
            "pair": "TRUMP/USDC:USDC",
            "side": "short",
            "payload": {"mark": 10.1, "zone_mid": 10.38, "stop": 0.011},
        },
    ]
    review = latest_cycle(entries)
    assert review["skip_reason"].startswith("mark 10.1 already through the stop")
    assert review["technician"]["side"] == "short"
    text = format_brief(review)
    assert "TRUMP/USDC:USDC  SHORT" in text
    assert "SKIPPED at pre-entry" in text


def test_brief_explains_entry_guard_skips():
    entries = [
        {
            "cycle_id": "g",
            "stage": "technician",
            "status": "ok",
            "pair": "KAITO/USDC:USDC",
            "payload": {
                "output": '{"pair": "KAITO/USDC:USDC", "side": "long", "valid": true}'
            },
        },
        {
            "cycle_id": "g",
            "stage": "skipped",
            "status": "mark_outside_entry_zone",
            "pair": "KAITO/USDC:USDC",
            "side": "long",
            "payload": {
                "reason": (
                    "mark 0.11054 is 0.78% above the entry zone "
                    "[0.10962, 0.10968] (max drift 0.50%)"
                )
            },
        },
        {
            "cycle_id": "s",
            "stage": "skipped",
            "status": "stale_snapshot",
            "pair": "KAITO/USDC:USDC",
            "side": "long",
            "payload": {
                "reason": "snapshot stale: archive_age 19.0m exceeds 2m limit",
                "archive_age_min": 19.0,
            },
        },
    ]
    text = format_brief(latest_cycle([entries[0], entries[1]]))
    assert "SKIPPED at pre-entry" in text
    assert "0.78% above the entry zone" in text
    stale = latest_cycle([entries[2]])
    assert stale["skip_reason"].startswith("snapshot stale: archive_age 19.0m")
    assert "SKIPPED at pre-entry" in format_brief(stale)


def test_already_open_skip_is_a_dashboard_card():
    entries = [
        {
            "ts": "2026-12-24T21:05:11+00:00",
            "cycle_id": "guard",
            "stage": "skipped",
            "status": "already_open",
            "pair": "PUMP/USDC:USDC",
            "side": "long",
            "payload": {"reason": "already open: PUMP/USDC:USDC short trade 23", "trade_id": 23},
        }
    ]
    reviews = cycle_reviews(entries)
    assert len(reviews) == 1
    text = format_brief(reviews[0])
    assert text.startswith("PUMP/USDC:USDC  LONG")
    assert "Decision: SKIPPED at pre-fade - already open: PUMP/USDC:USDC short trade 23" in text
    assert "Backtest:" not in text


def test_faded_agreement_shows_traded_side_and_orphan_submit():
    entries = [
        {
            "ts": "2026-12-24T15:22:57+00:00",
            "cycle_id": "review",
            "stage": "technician",
            "status": "ok",
            "pair": "JUP/USDC:USDC",
            "side": "long",
            "payload": {
                "output": '{"pair": "JUP/USDC:USDC", "side": "long", "valid": true}'
            },
        },
        {
            "ts": "2026-12-24T15:22:57+00:00",
            "cycle_id": "review",
            "stage": "fade",
            "status": "applied",
            "pair": "JUP/USDC:USDC",
            "side": "short",
            "payload": {
                "original_side": "long",
                "faded_setup": {
                    "pair": "JUP/USDC:USDC",
                    "side": "short",
                    "valid": True,
                    "faded": True,
                },
            },
        },
        {
            "ts": "2026-12-24T15:26:30+00:00",
            "cycle_id": "review",
            "stage": "committee",
            "status": "agree",
            "pair": "JUP/USDC:USDC",
            "side": "short",
            "payload": {"decision": "agree", "confidence": 0.72, "reasons": ["faded short"]},
        },
        {
            "ts": "2026-12-24T15:26:30+00:00",
            "cycle_id": "execute-id",
            "stage": "risk",
            "status": "approved",
            "pair": "JUP/USDC:USDC",
            "side": "short",
            "payload": {"decision": {"approved": True, "margin": 248.0, "leverage": 3}},
        },
        {
            "ts": "2026-12-24T15:26:32+00:00",
            "cycle_id": "execute-id",
            "stage": "execute",
            "status": "submitted",
            "pair": "JUP/USDC:USDC",
            "side": "short",
            "payload": {"result": {"trade_id": 21}},
        },
    ]
    review = cycle_reviews(entries)[0]
    text = format_brief(review)
    assert text.startswith("JUP/USDC:USDC  SHORT")
    assert "Faded: technician said LONG, desk trades SHORT" in text
    assert "Execution: SUBMITTED trade 21" in text
