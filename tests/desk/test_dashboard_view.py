"""Dashboard view-model tests (no Streamlit runtime or bot API)."""

import json

from desk.dashboard_view import OPEN_COLUMNS, closed_frame, open_frame


def _events(path, rows):
    path.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
    return path


def _trade(trade_id, pair="XPL/USDC:USDC", is_short=True, **extra):
    base = {
        "trade_id": trade_id,
        "pair": pair,
        "is_short": is_short,
        "leverage": 5.0,
        "stake_amount": 250.0,
        "open_rate": 0.024986,
        "current_rate": 0.02498,
        "stop_loss_abs": 0.02495102,
        "enter_tag": "desk:abc:sl=0.0073:fd=1",
        "profit_pct": 0.1,
        "profit_abs": 1.0,
        "open_date": "2026-12-24 00:25:42",
    }
    base.update(extra)
    return base


def test_open_frame_trail_armed_uses_stored_trail_event_only(tmp_path):
    path = _events(
        tmp_path / "stop_events.jsonl",
        [
            {"trade_id": 17, "event": "be_lock"},
            {"trade_id": 16, "event": "be_lock"},
            {"trade_id": 16, "event": "trail"},
        ],
    )
    # freqtrade sets is_stop_loss_trailing for any custom stop change, even
    # when only the BE lock event was stored.
    frame = open_frame(
        [
            _trade(17, is_stop_loss_trailing=True),
            _trade(16, pair="WLD/USDC:USDC", is_stop_loss_trailing=True),
        ],
        path,
    )
    by_id = frame.set_index("pair")
    assert by_id.loc["XPL/USDC:USDC", "Trail armed"] == "off"
    assert by_id.loc["XPL/USDC:USDC", "fee_be_lock"] == "ON"
    assert by_id.loc["WLD/USDC:USDC", "Trail armed"] == "ON"


def test_open_frame_keeps_column_order_and_sorts_profit_descending(tmp_path):
    path = _events(tmp_path / "stop_events.jsonl", [])
    frame = open_frame(
        [
            _trade(1, pair="LOSS/USDC:USDC", profit_abs=-4.06, profit_pct=-1.64),
            _trade(2, pair="WIN/USDC:USDC", profit_abs=2.5, profit_pct=1.0),
            _trade(3, pair="BEST/USDC:USDC", profit_abs=10.25, profit_pct=4.1),
        ],
        path,
    )
    assert tuple(frame.columns) == OPEN_COLUMNS
    assert frame["pair"].tolist() == [
        "BEST/USDC:USDC",
        "WIN/USDC:USDC",
        "LOSS/USDC:USDC",
    ]
    assert frame["profit USDC"].tolist() == [10.25, 2.5, -4.06]


def test_open_frame_empty_keeps_column_order(tmp_path):
    frame = open_frame([], _events(tmp_path / "stop_events.jsonl", []))
    assert tuple(frame.columns) == OPEN_COLUMNS
    assert frame.empty


def test_closed_frame_labels_be_lock_only_exit(tmp_path):
    path = _events(
        tmp_path / "stop_events.jsonl",
        [
            {"trade_id": 17, "event": "initial"},
            {"trade_id": 17, "event": "be_lock"},
            {"trade_id": 2, "event": "be_lock"},
            {"trade_id": 2, "event": "trail"},
        ],
    )
    frame = closed_frame(
        [
            _trade(17, exit_reason="trailing_stop_loss", close_rate=0.024973, close_profit=0.0),
            _trade(2, pair="SOL/USDC:USDC", exit_reason="trailing_stop_loss", close_rate=59.2),
        ],
        path,
    )
    assert frame.loc[0, "exit reason"] == "BE lock (trailing_stop_loss)"
    assert frame.loc[1, "exit reason"] == "trailing_stop_loss"
    assert frame["id"].tolist() == [17, 2]
