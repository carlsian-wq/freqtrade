"""DeskStrategy stop-tag and leverage tests."""

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

STRATEGY_PATH = (
    Path(__file__).resolve().parents[2] / "user_data" / "strategies" / "DeskStrategy.py"
)


@pytest.fixture(scope="module")
def strategy_cls():
    spec = importlib.util.spec_from_file_location("DeskStrategyUnderTest", STRATEGY_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.DeskStrategy


@pytest.fixture()
def strategy(strategy_cls):
    return object.__new__(strategy_cls)


def _trade(open_rate=100.0, is_short=False, stop="0.02", leverage=5.0, max_rate=None, min_rate=None):
    tag = f"desk:abc:sl={stop}" if stop else "desk:abc"
    # Freqtrade's Trade object exposes the tag as enter_tag, not entry_tag.
    return SimpleNamespace(
        open_rate=open_rate,
        is_short=is_short,
        enter_tag=tag,
        leverage=leverage,
        max_rate=max_rate,
        min_rate=min_rate,
    )


def test_stop_from_tag(strategy_cls):
    assert strategy_cls.stop_from_tag("desk:abc:sl=0.02") == 0.02
    assert strategy_cls.stop_from_tag("desk:abc") is None
    assert strategy_cls.stop_from_tag(None) is None
    assert strategy_cls.stop_from_tag("desk:abc:sl=nope") is None
    assert strategy_cls.stop_from_tag("desk:abc:sl=0.9") is None


def test_custom_stoploss_long(strategy):
    result = strategy.custom_stoploss(
        pair="BTC/USDC:USDC",
        trade=_trade(),
        current_time=None,
        current_rate=100.0,
        current_profit=0.0,
        after_fill=False,
    )
    # 2% price stop at 5x = 10% of margin.
    assert result == pytest.approx(0.10)


def test_custom_stoploss_short(strategy):
    result = strategy.custom_stoploss(
        pair="BTC/USDC:USDC",
        trade=_trade(is_short=True),
        current_time=None,
        current_rate=100.0,
        current_profit=0.0,
        after_fill=False,
    )
    assert result == pytest.approx(0.10)


def test_custom_stoploss_without_tag(strategy):
    result = strategy.custom_stoploss(
        pair="BTC/USDC:USDC",
        trade=_trade(stop=None),
        current_time=None,
        current_rate=100.0,
        current_profit=0.0,
        after_fill=False,
    )
    assert result is None


def test_leverage_capped(strategy):
    assert strategy.leverage("BTC/USDC:USDC", None, 100.0, 2.0, 10.0, None, "long") == 5.0
    assert strategy.leverage("BTC/USDC:USDC", None, 100.0, 3.0, 3.0, None, "long") == 3.0


def test_breakeven_lock_at_half_r(strategy):
    trade = _trade(max_rate=101.2, min_rate=100.0)
    stop = strategy.managed_stop_price(trade, 101.2, 0.02)
    assert stop == pytest.approx(100.0 * (1 + 0.0009 + 0.0005))


def test_breakeven_lock_short_with_slippage_buffer(strategy):
    trade = _trade(is_short=True, max_rate=100.0, min_rate=98.8)
    stop = strategy.managed_stop_price(trade, 98.8, 0.02)
    assert stop == pytest.approx(100.0 * (1 - 0.0009 - 0.0005))


def test_breakeven_buffer_capped_inside_half_r(strategy):
    trade = _trade(stop="0.002", max_rate=100.11, min_rate=100.0)
    stop = strategy.managed_stop_price(trade, 100.11, 0.002)
    assert stop == pytest.approx(100.0 * (1 + 0.001 - 1e-5))
    assert stop < 100.11


def test_be_lock_absorbs_normal_stop_slippage(strategy):
    entry = 0.024986
    stop_dist = 0.0073
    # XPL #17: peak 0.724R; the 0.45% trail candidate is looser than the BE
    # lock, so the BE lock is the resting stop.
    trade = _trade(
        open_rate=entry,
        is_short=True,
        stop="0.0073",
        min_rate=0.024854,
        max_rate=entry,
    )
    stop = strategy.managed_stop_price(trade, 0.024966, stop_dist)
    assert stop == pytest.approx(entry * (1 - 0.0009 - 0.0005))
    # The observed 0.038% stop-market overshoot still fills below fee parity.
    assert stop * 1.00038 < entry * (1 - 0.0009)


def test_trail_arms_from_peak_r(strategy):
    trade = _trade(max_rate=101.6, min_rate=100.0)
    stop = strategy.managed_stop_price(trade, 101.4, 0.02)
    assert stop == pytest.approx(101.6 * (1 - 0.0045))


def test_short_management_mirrors_long(strategy):
    trade = _trade(is_short=True, max_rate=100.0, min_rate=98.2)
    stop = strategy.managed_stop_price(trade, 98.4, 0.02)
    assert stop == pytest.approx(98.2 * (1 + 0.0045))


def test_trail_never_through_mark(strategy):
    trade = _trade(max_rate=101.6, min_rate=100.0)
    stop = strategy.managed_stop_price(trade, 100.5, 0.02)
    assert stop < 100.5
    assert stop == pytest.approx(100.5 - 100.5 * 1e-5)


def test_take_profit_at_7r(strategy):
    trade = _trade(stop="0.02")
    assert strategy.custom_exit("BTC/USDC:USDC", trade, None, 114.1, 0.1) == "desk_tp_7R"
    assert strategy.custom_exit("BTC/USDC:USDC", trade, None, 113.9, 0.1) is None


def test_stop_event_log_records_only_changes(strategy_cls, strategy, tmp_path, monkeypatch):
    log = tmp_path / "stop_events.jsonl"
    monkeypatch.setattr(strategy_cls, "stop_log", log)
    strategy_cls._last_logged_stop = {}
    trade = SimpleNamespace(
        open_rate=100.0,
        is_short=False,
        enter_tag="desk:abc:sl=0.02",
        leverage=5.0,
        max_rate=101.6,
        min_rate=100.0,
        pair="BTC/USDC:USDC",
        id=1,
    )

    strategy.custom_stoploss("BTC/USDC:USDC", trade, None, 101.4, 0.1, False)
    strategy.custom_stoploss("BTC/USDC:USDC", trade, None, 101.4, 0.1, False)  # unchanged
    trade.max_rate = 102.0
    strategy.custom_stoploss("BTC/USDC:USDC", trade, None, 101.9, 0.2, False)

    lines = log.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    row = json.loads(lines[0])
    assert row["pair"] == "BTC/USDC:USDC"
    assert row["peak_r"] == pytest.approx(0.8)
    assert row["event"] == "trail"
    assert row["mae_r"] == 0.0


def _held_trade(held_minutes, peak_r, is_short=False):
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    entry = 100.0
    risk = entry * 0.02
    extreme = entry + (peak_r * risk if not is_short else -peak_r * risk)
    return (
        SimpleNamespace(
            open_rate=entry,
            is_short=is_short,
            enter_tag="desk:abc:sl=0.02",
            leverage=5.0,
            max_rate=extreme if not is_short else entry,
            min_rate=extreme if is_short else entry,
            pair="BTC/USDC:USDC",
            id=7,
            open_date_utc=now - timedelta(minutes=held_minutes),
            nr_of_successful_exits=0,
        ),
        now,
    )


def test_stale_exit_for_unworked_trade(strategy):
    trade, now = _held_trade(held_minutes=100, peak_r=0.1)
    assert strategy.custom_exit("BTC/USDC:USDC", trade, now, 100.05, 0.0) == "desk_stale"


def test_max_hold_only_when_unworked(strategy):
    trade, now = _held_trade(held_minutes=49 * 60, peak_r=0.3)
    assert strategy.custom_exit("BTC/USDC:USDC", trade, now, 100.05, 0.0) == "desk_max_hold"
    trade, now = _held_trade(held_minutes=49 * 60, peak_r=0.6)
    assert strategy.custom_exit("BTC/USDC:USDC", trade, now, 100.05, 0.0) is None


def test_max_loss_backstop(strategy):
    trade, now = _held_trade(held_minutes=10, peak_r=0.0)
    assert strategy.custom_exit("BTC/USDC:USDC", trade, now, 97.5, -0.1) == "desk_max_loss"


def test_scale_out_half_at_1r(strategy):
    trade = SimpleNamespace(
        open_rate=100.0,
        is_short=False,
        enter_tag="desk:abc:sl=0.02",
        leverage=5.0,
        max_rate=102.1,
        min_rate=100.0,
        pair="BTC/USDC:USDC",
        id=9,
        stake_amount=250.0,
        nr_of_successful_exits=0,
    )
    amount = strategy.adjust_trade_position(
        trade,
        current_time=None,
        current_rate=102.1,
        current_profit=0.1,
        min_stake=10.0,
        max_stake=1000.0,
        current_entry_rate=100.0,
        current_exit_rate=102.1,
        current_entry_profit=0.0,
        current_exit_profit=0.1,
    )
    assert amount == pytest.approx(-125.0)


def test_scale_out_once_only(strategy):
    trade = SimpleNamespace(
        open_rate=100.0,
        is_short=False,
        enter_tag="desk:abc:sl=0.02",
        leverage=5.0,
        max_rate=102.1,
        min_rate=100.0,
        pair="BTC/USDC:USDC",
        id=9,
        stake_amount=250.0,
        nr_of_successful_exits=1,
    )
    assert (
        strategy.adjust_trade_position(
            trade,
            current_time=None,
            current_rate=102.1,
            current_profit=0.1,
            min_stake=10.0,
            max_stake=1000.0,
            current_entry_rate=100.0,
            current_exit_rate=102.1,
            current_entry_profit=0.0,
            current_exit_profit=0.1,
        )
        is None
    )
