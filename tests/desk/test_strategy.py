"""DeskStrategy stop-tag and leverage tests."""

import importlib.util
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
    assert stop == pytest.approx(100.0 * 1.0009)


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
