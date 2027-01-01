"""DeskStrategy stop-tag and leverage tests."""

import importlib.util
import json
from datetime import datetime, timezone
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


def _trade(
    open_rate=100.0,
    is_short=False,
    stop="0.02",
    leverage=5.0,
    max_rate=None,
    min_rate=None,
    open_date_utc=None,
    fade=False,
    funding_fees=None,
    amount=None,
):
    if stop:
        tag = f"desk:abc:sl={stop}" + (":fd=1" if fade else "")
    else:
        tag = "desk:abc" + (":fd=1" if fade else "")
    # Freqtrade's Trade object exposes the tag as enter_tag, not entry_tag.
    return SimpleNamespace(
        open_rate=open_rate,
        is_short=is_short,
        enter_tag=tag,
        leverage=leverage,
        max_rate=max_rate,
        min_rate=min_rate,
        open_date_utc=open_date_utc,
        funding_fees=funding_fees,
        amount=amount,
    )


def test_stop_from_tag(strategy_cls):
    assert strategy_cls.stop_from_tag("desk:abc:sl=0.02") == 0.02
    assert strategy_cls.stop_from_tag("desk:abc") is None
    assert strategy_cls.stop_from_tag(None) is None
    assert strategy_cls.stop_from_tag("desk:abc:sl=nope") is None
    assert strategy_cls.stop_from_tag("desk:abc:sl=0.9") is None


def test_fade_from_tag(strategy_cls):
    assert strategy_cls.fade_from_tag("desk:abc:sl=0.02:fd=1") is True
    assert strategy_cls.fade_from_tag("desk:abc:sl=0.02:fd=0") is False
    assert strategy_cls.fade_from_tag("desk:abc:sl=0.02") is False
    assert strategy_cls.fade_from_tag(None) is False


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
    assert stop == pytest.approx(100.0 * (1 + 0.0009 + 0.0015))


def test_breakeven_lock_short_with_slippage_buffer(strategy):
    trade = _trade(is_short=True, max_rate=100.0, min_rate=98.8)
    stop = strategy.managed_stop_price(trade, 98.8, 0.02)
    assert stop == pytest.approx(100.0 * (1 - 0.0009 - 0.0015))


def test_be_lock_short_includes_accrued_funding_super_65(strategy):
    entry = 0.1012
    stop_dist = 0.0570
    amount = 7340.0
    funding = -2.6966045213813823
    trade = _trade(
        open_rate=entry,
        is_short=True,
        stop=str(stop_dist),
        max_rate=entry,
        min_rate=0.097949,
        funding_fees=funding,
        amount=amount,
    )
    stop = strategy.managed_stop_price(trade, 0.10077, stop_dist)
    expected = entry - entry * (0.0009 + 0.0015) - (-funding / amount)
    assert stop == pytest.approx(expected)
    # At this stop the fee-only lock no longer covers funding; the added
    # distance must restore fee+funding parity plus the 0.15% cushion.
    gross = (entry - stop) * amount
    fees = entry * (0.0009) * amount
    assert gross - fees + funding == pytest.approx(entry * 0.0015 * amount)


def test_be_lock_long_includes_accrued_funding_cost(strategy):
    entry = 100.0
    amount = 100.0
    funding = -10.0
    trade = _trade(
        open_rate=entry,
        is_short=False,
        stop="0.02",
        max_rate=101.2,
        min_rate=100.0,
        funding_fees=funding,
        amount=amount,
    )
    stop = strategy.managed_stop_price(trade, 101.2, 0.02)
    expected = entry + entry * (0.0009 + 0.0015) + (-funding / amount)
    assert stop == pytest.approx(expected)


def test_be_lock_funding_rebate_does_not_loosen(strategy):
    base = _trade(is_short=True, max_rate=100.0, min_rate=98.8)
    rebate = _trade(
        is_short=True,
        max_rate=100.0,
        min_rate=98.8,
        funding_fees=5.0,
        amount=100.0,
    )
    base_stop = strategy.managed_stop_price(base, 98.8, 0.02)
    rebate_stop = strategy.managed_stop_price(rebate, 98.8, 0.02)
    assert rebate_stop == pytest.approx(base_stop)


def test_be_lock_funding_capped_inside_half_r(strategy):
    trade = _trade(
        stop="0.002",
        max_rate=100.11,
        min_rate=100.0,
        funding_fees=-100.0,
        amount=10.0,
    )
    stop = strategy.managed_stop_price(trade, 100.11, 0.002)
    assert stop == pytest.approx(100.0 * (1 + 0.001 - 1e-5))


def test_be_lock_tightens_as_funding_builds_and_caps_at_half_r(strategy):
    entry = 100.0
    stop_dist = 0.02
    amount = 100.0
    fee_cushion = entry * (0.0009 + 0.0015)
    max_distance = (0.5 * stop_dist - 1e-5) * entry
    stops = []
    for funding_cost in (0.0, 10.0, 20.0, 30.0, 80.0, 200.0):
        trade = _trade(
            open_rate=entry,
            is_short=True,
            stop=str(stop_dist),
            max_rate=entry,
            min_rate=entry * (1 - 0.5 * stop_dist),
            funding_fees=-funding_cost,
            amount=amount,
        )
        stop = strategy.managed_stop_price(trade, 98.8, stop_dist)
        expected_distance = min(fee_cushion + funding_cost / amount, max_distance)
        assert stop == pytest.approx(entry - expected_distance)
        # Never more than 0.5R into profit from entry.
        assert stop >= entry - max_distance - 1e-12
        stops.append(stop)
    assert stops == sorted(stops, reverse=True)
    assert stops[-2] < stops[-3]
    assert stops[-2] == pytest.approx(stops[-1])
    assert stops[-1] == pytest.approx(entry - max_distance)


def test_be_lock_absorbs_hype_60_stop_overshoot(strategy):
    entry = 65.014
    trade = _trade(open_rate=entry, stop="0.01", max_rate=65.372, min_rate=64.708)
    stop = strategy.managed_stop_price(trade, 65.351, 0.01)
    assert stop == pytest.approx(entry * (1 + 0.0009 + 0.0015))
    # HYPE #60 filled 0.0738% below its old 0.05% cushion stop and closed
    # negative; the 0.15% cushion keeps the same overshoot above fee parity.
    assert stop * (1 - 0.000738) > entry * (1 + 0.0009)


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
    assert stop == pytest.approx(entry * (1 - 0.0009 - 0.0015))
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
        funding_fees=0.0,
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


def test_be_lock_event_records_funding_paid_and_tighter_stop(
    strategy_cls, strategy, tmp_path, monkeypatch
):
    log = tmp_path / "stop_events.jsonl"
    monkeypatch.setattr(strategy_cls, "stop_log", log)
    strategy_cls._last_logged_stop = {}
    trade = SimpleNamespace(
        open_rate=100.0,
        is_short=False,
        enter_tag="desk:abc:sl=0.02",
        leverage=5.0,
        max_rate=101.2,
        min_rate=100.0,
        pair="BTC/USDC:USDC",
        id=12,
        funding_fees=0.0,
        amount=100.0,
    )

    strategy.custom_stoploss("BTC/USDC:USDC", trade, None, 101.2, 0.1, False)
    trade.funding_fees = -10.0
    strategy.custom_stoploss("BTC/USDC:USDC", trade, None, 101.2, 0.1, False)

    rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 2
    assert [row["event"] for row in rows] == ["be_lock", "be_lock"]
    assert rows[0]["funding_fees"] == 0.0
    assert rows[1]["funding_fees"] == -10.0
    assert rows[1]["stop"] == pytest.approx(rows[0]["stop"] + 0.1)
    assert rows[1]["prev_stop"] == pytest.approx(rows[0]["stop"])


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


def test_stale_exit_for_unworked_short(strategy):
    # XRP short 27: peak stayed 0.13R for hours, so stale was due and the
    # original stop was not.
    trade, now = _held_trade(held_minutes=564, peak_r=0.13, is_short=True)
    assert strategy.custom_exit("XRP/USDC:USDC", trade, now, 100.4, -0.02) == "desk_stale"


def test_use_exit_signal_is_required_for_custom_exit(strategy_cls):
    # Freqtrade skips custom_exit entirely when this flag is false.
    assert strategy_cls.use_exit_signal is True
    assert strategy_cls.exit_profit_only is False
    assert strategy_cls.stale_minutes == 90
    assert strategy_cls.stale_min_peak_r == 0.25


# 40 5m closes: flat, pullback, then a sharp rally (bullish flip) or its mirror.
_UP_CLOSES = (
    [100.0] * 28
    + [99.6, 99.2, 98.8, 98.4, 98.0, 97.6]
    + [98.2, 99.5, 101.5, 104.0, 107.0, 110.0]
)
_DOWN_CLOSES = [200.0 - value for value in _UP_CLOSES]


def _set_candles(strategy, closes, last_open):
    import pandas as pd

    dates = pd.date_range(end=last_open, periods=len(closes), freq="5min", tz="UTC")
    frame = pd.DataFrame({"date": dates, "close": closes})
    strategy.dp = SimpleNamespace(
        get_pair_dataframe=lambda pair, timeframe: frame
    )
    return frame


def test_signal_flip_skips_a_faded_trade(strategy):
    entry = datetime(2026, 12, 25, 16, 9, 41, tzinfo=timezone.utc)
    now = datetime(2026, 12, 25, 16, 15, 1, tzinfo=timezone.utc)
    _set_candles(strategy, _UP_CLOSES, datetime(2026, 12, 25, 16, 10, tzinfo=timezone.utc))
    faded = _trade(is_short=True, open_date_utc=entry, fade=True)
    plain = _trade(is_short=True, open_date_utc=entry)

    assert strategy.custom_exit("SUPER/USDC:USDC", faded, now, 100.1, 0.0) is None
    assert (
        strategy.custom_exit("SUPER/USDC:USDC", plain, now, 100.1, 0.0)
        == "desk_signal_flip"
    )


def test_signal_flip_waits_for_a_completed_post_entry_candle(strategy):
    entry = datetime(2026, 12, 25, 16, 9, 41, tzinfo=timezone.utc)
    trade = _trade(is_short=True, open_date_utc=entry)

    # 16:05 candle opened before entry and closed at 16:10; not usable.
    _set_candles(strategy, _UP_CLOSES, datetime(2026, 12, 25, 16, 5, tzinfo=timezone.utc))
    assert (
        strategy.custom_exit(
            "SUPER/USDC:USDC", trade,
            datetime(2026, 12, 25, 16, 10, 13, tzinfo=timezone.utc), 100.1, 0.0,
        )
        is None
    )

    # 16:10 candle opened after entry but is still forming at 16:12.
    _set_candles(strategy, _UP_CLOSES, datetime(2026, 12, 25, 16, 10, tzinfo=timezone.utc))
    assert (
        strategy.custom_exit(
            "SUPER/USDC:USDC", trade,
            datetime(2026, 12, 25, 16, 12, tzinfo=timezone.utc), 100.1, 0.0,
        )
        is None
    )

    # That candle is complete at 16:15:00, so 16:15:01 may flip.
    assert (
        strategy.custom_exit(
            "SUPER/USDC:USDC", trade,
            datetime(2026, 12, 25, 16, 15, 1, tzinfo=timezone.utc), 100.1, 0.0,
        )
        == "desk_signal_flip"
    )


def test_signal_flip_mirrors_for_a_long(strategy):
    entry = datetime(2026, 12, 25, 16, 9, 41, tzinfo=timezone.utc)
    now = datetime(2026, 12, 25, 16, 15, 1, tzinfo=timezone.utc)
    _set_candles(strategy, _DOWN_CLOSES, datetime(2026, 12, 25, 16, 10, tzinfo=timezone.utc))
    trade = _trade(is_short=False, open_date_utc=entry)
    faded = _trade(is_short=False, open_date_utc=entry, fade=True)

    assert strategy.custom_exit("BTC/USDC:USDC", trade, now, 99.9, 0.0) == "desk_signal_flip"
    assert strategy.custom_exit("BTC/USDC:USDC", faded, now, 99.9, 0.0) is None


def test_signal_flip_fails_closed_without_timestamps(strategy):
    import pandas as pd

    entry = datetime(2026, 12, 25, 16, 9, 41, tzinfo=timezone.utc)
    now = datetime(2026, 12, 25, 16, 15, 1, tzinfo=timezone.utc)
    _set_candles(strategy, _UP_CLOSES, datetime(2026, 12, 25, 16, 10, tzinfo=timezone.utc))

    no_entry_time = _trade(is_short=True)
    assert strategy.custom_exit("SUPER/USDC:USDC", no_entry_time, now, 100.1, 0.0) is None

    timed = _trade(is_short=True, open_date_utc=entry)
    assert strategy.custom_exit("SUPER/USDC:USDC", timed, None, 100.1, 0.0) is None

    no_dates = pd.DataFrame({"close": _UP_CLOSES})
    strategy.dp = SimpleNamespace(get_pair_dataframe=lambda pair, timeframe: no_dates)
    assert strategy.custom_exit("SUPER/USDC:USDC", timed, now, 100.1, 0.0) is None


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
