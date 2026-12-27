"""Backtest module tests for the desk brain."""

import pandas as pd
import pytest

from desk import backtest as bt


def _frame(rows: int = 5) -> pd.DataFrame:
    index = pd.date_range("2026-12-01 00:00", periods=rows, freq="1min", tz="UTC")
    return pd.DataFrame(
        {
            "open_time": index,
            "open": [100.0 + i for i in range(rows)],
            "high": [101.0 + i for i in range(rows)],
            "low": [99.0 + i for i in range(rows)],
            "close": [100.5 + i for i in range(rows)],
            "volume": [1.0] * rows,
        }
    )


def test_resample_ohlcv():
    out = bt.resample_ohlcv(_frame(5), "5m")
    assert len(out) == 1
    row = out.iloc[0]
    assert row["open"] == 100.0
    assert row["high"] == 105.0
    assert row["low"] == 99.0
    assert row["close"] == 104.5
    assert row["volume"] == 5.0
    assert list(out.columns) == ["date", "open", "high", "low", "close", "volume"]


def test_generate_strategy_compiles(tmp_path, monkeypatch):
    monkeypatch.setattr(bt, "STRATEGY_DIR", tmp_path)
    setup = {
        "pair": "BTC/USDC:USDC",
        "side": "long",
        "stop_distance": 0.02,
        "entry_zone": [100.0, 110.0],
        "targets": [120.0],
    }
    class_name, path = bt.generate_strategy([setup], "5m", "abc123")
    assert class_name == "Desk_BTC_long_abc123"
    assert path.exists()
    source = path.read_text(encoding="utf-8")
    compile(source, str(path), "exec")
    assert "'target': 120.0" in source


def test_generate_strategy_rejects_bad_stop(tmp_path, monkeypatch):
    monkeypatch.setattr(bt, "STRATEGY_DIR", tmp_path)
    with pytest.raises(bt.BacktestError):
        bt.generate_strategy(
            [{"pair": "BTC/USDC:USDC", "side": "long", "stop_distance": 0}], "5m", "x"
        )


def test_setup_levels_disarms_target_inside_zone():
    levels = bt.setup_levels(
        {"pair": "BTC/USDC:USDC", "side": "long", "entry_zone": [100.0, 110.0], "targets": [105.0]}
    )
    assert levels["target"] == 0.0
    assert levels["use_zone"] is True
    assert levels["is_long"] is True


def test_scale_setup_keeps_geometry():
    setup = {
        "pair": "BTC/USDC:USDC",
        "side": "short",
        "stop_distance": 0.02,
        "entry_zone": [100.0, 110.0],
        "targets": [96.0],
    }
    scaled = bt.scale_setup(setup, 200.0)
    mid = 105.0
    assert scaled["entry_zone"][0] == pytest.approx(200.0 * 100.0 / mid)
    assert scaled["entry_zone"][1] == pytest.approx(200.0 * 110.0 / mid)
    assert scaled["targets"][0] == pytest.approx(200.0 * 96.0 / mid)
    assert scaled["stop_distance"] == 0.02
    assert setup["entry_zone"] == [100.0, 110.0]  # original untouched


def test_basket_setups_ranks_by_volume_and_caps(monkeypatch):
    primary = {
        "pair": "BTC/USDC:USDC",
        "side": "long",
        "stop_distance": 0.02,
        "entry_zone": [100.0, 110.0],
        "targets": [120.0],
    }
    watch = ["BTC/USDC:USDC", "ETH/USDC:USDC", "SOL/USDC:USDC", "XRP/USDC:USDC"]
    volumes = {"ETH/USDC:USDC": 5.0, "SOL/USDC:USDC": 9.0}

    def fake_load(pair):
        t0 = pd.Timestamp("2026-12-01", tz="UTC")
        return pd.DataFrame(
            {
                "open_time": [t0],
                "open": [200.0],
                "high": [201.0],
                "low": [199.0],
                "close": [200.0],
                "volume": [volumes[pair]],
            }
        )

    monkeypatch.setattr(bt, "has_archive", lambda pair: pair != "XRP/USDC:USDC")
    monkeypatch.setattr(bt, "load_1m", fake_load)
    setups = bt.basket_setups(primary, 3, watchlist=watch)
    assert [item["pair"] for item in setups] == [
        "BTC/USDC:USDC",
        "SOL/USDC:USDC",
        "ETH/USDC:USDC",
    ]
    assert setups[0] == primary
    assert setups[1]["entry_zone"][0] == pytest.approx(200.0 * 100.0 / 105.0)


def test_basket_setups_single_pair_is_passthrough():
    primary = {"pair": "BTC/USDC:USDC", "side": "long", "stop_distance": 0.02}
    assert bt.basket_setups(primary, 1) == [primary]


def test_pair_metrics_from_results_per_pair():
    stats = {
        "results_per_pair": [
            {"key": "BTC/USDC:USDC", "trades": 6, "winrate": 0.5, "profit_mean": 0.01},
            {"key": "ETH/USDC:USDC", "trades": 30, "winrate": 0.4, "profit_mean": -0.002},
            {"key": "TOTAL", "trades": 36},
        ]
    }
    assert bt.pair_metrics(stats, "BTC/USDC:USDC") == {
        "trades": 6,
        "win_rate": 0.5,
        "expectancy": 0.01,
    }
    assert bt.pair_metrics(stats, "SOL/USDC:USDC") is None


def test_apply_variant_fade_flips_and_mirrors():
    setup = {
        "pair": "BTC/USDC:USDC",
        "side": "long",
        "stop_distance": 0.02,
        "entry_zone": [100.0, 110.0],
        "targets": [120.0],
    }
    faded = bt.apply_variant(setup, fade=True)
    assert faded["side"] == "short"
    assert faded["targets"] == [90.0]  # mirrored across the 105 mid
    assert setup["side"] == "long"


def test_apply_variant_target_r_uses_stop_distance():
    setup = {
        "pair": "BTC/USDC:USDC",
        "side": "short",
        "stop_distance": 0.02,
        "entry_zone": [100.0, 110.0],
        "targets": [96.0],
    }
    variant = bt.apply_variant(setup, target_r=2.5)
    assert variant["targets"][0] == pytest.approx(105.0 - 2.5 * 0.02 * 105.0)


def test_normalize_metrics():
    stats = {
        "total_trades": 12,
        "winrate": 0.5,
        "profit_factor": 1.2,
        "profit_mean": 0.01,
        "max_drawdown_account": 0.05,
        "sharpe": 0.7,
        "holding_avg_s": 3600,
        "profit_total": 0.03,
        "profit_total_abs": 30,
    }
    strategy_file = bt.ROOT / "user_data" / "strategies" / "desk" / "S.py"
    metrics = bt.normalize_metrics(
        stats,
        strategy_name="S",
        strategy_file=strategy_file,
        pair="BTC/USDC:USDC",
        side="long",
        timeframe="5m",
        funding_source="test",
        fee=0.00045,
    )
    assert metrics["trades"] == 12
    assert metrics["low_sample"] is True
    assert metrics["avg_duration_min"] == 60.0
    assert metrics["expectancy"] == 0.01


def test_constant_funding_columns():
    start = pd.Timestamp("2026-12-01 00:10", tz="UTC")
    end = pd.Timestamp("2026-12-01 03:10", tz="UTC")
    frame = bt._constant_funding(start, end, 0.0001)
    assert list(frame.columns) == ["date", "funding_rate"]
    assert (frame["funding_rate"] == 0.0001).all()
    assert len(frame) >= 4


def test_timeframe_ms():
    assert bt._timeframe_ms("5m") == 5 * 60 * 1000
    assert bt._timeframe_ms("1h") == 3_600_000


def _span(days: float) -> pd.DataFrame:
    t0 = pd.Timestamp("2026-01-01", tz="UTC")
    return pd.DataFrame({"open_time": [t0, t0 + pd.Timedelta(days=days)]})


def test_choose_timeframe_escalates_for_thin_archive():
    assert bt.choose_timeframe(_span(3.5)) == "1h"
    assert bt.choose_timeframe(_span(10)) == "15m"
    assert bt.choose_timeframe(_span(45)) == "5m"


def test_choose_timeframe_explicit_wins():
    assert bt.choose_timeframe(_span(3.5), "15m") == "15m"
    assert bt.choose_timeframe(_span(45), "1h") == "1h"


def test_merge_candles_later_wins():
    t0 = pd.Timestamp("2026-12-01 00:00", tz="UTC")
    old = pd.DataFrame(
        {"date": [t0], "open": [1.0], "high": [1.0], "low": [1.0], "close": [1.0], "volume": [1.0]}
    )
    new = pd.DataFrame(
        {"date": [t0], "open": [2.0], "high": [2.0], "low": [2.0], "close": [2.0], "volume": [2.0]}
    )
    merged = bt.merge_candles(old, new)
    assert len(merged) == 1
    assert merged.iloc[0]["close"] == 2.0


def _archive_frame() -> pd.DataFrame:
    t0 = pd.Timestamp("2026-12-01 00:00", tz="UTC")
    return pd.DataFrame(
        {
            "open_time": [t0 + pd.Timedelta(minutes=i) for i in range(5)],
            "open": [100.0] * 5,
            "high": [101.0] * 5,
            "low": [99.0] * 5,
            "close": [100.5] * 5,
            "volume": [1.0] * 5,
        }
    )


def test_history_frame_merges_exchange_fetch(monkeypatch):
    t0 = pd.Timestamp("2026-12-01 00:00", tz="UTC")
    fetched = pd.DataFrame(
        {
            "date": [t0 - pd.Timedelta(hours=1)],
            "open": [90.0],
            "high": [91.0],
            "low": [89.0],
            "close": [90.5],
            "volume": [2.0],
        }
    )
    monkeypatch.setattr(bt, "load_1m", lambda pair: _archive_frame())
    monkeypatch.setattr(bt, "fetch_timeframe_candles", lambda pair, tf: fetched)
    frame, source = bt.history_frame("BTC/USDC:USDC", "5m")
    assert "fetch" in source
    assert frame["date"].min() == t0 - pd.Timedelta(hours=1)
    assert len(frame) == 2


def test_history_frame_falls_back_to_archive(monkeypatch):
    def boom(pair, timeframe):
        raise ValueError("offline")

    monkeypatch.setattr(bt, "load_1m", lambda pair: _archive_frame())
    monkeypatch.setattr(bt, "fetch_timeframe_candles", boom)
    frame, source = bt.history_frame("BTC/USDC:USDC", "5m")
    assert source == "archive only"
    assert len(frame) == 1


def test_fill_funding_fills_missing_hours():
    start = pd.Timestamp("2026-12-01 00:10", tz="UTC")
    end = pd.Timestamp("2026-12-01 03:10", tz="UTC")
    frame = pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-12-01 01:00", "2026-12-01 02:00"], utc=True),
            "funding_rate": [0.0002, 0.0003],
        }
    )
    filled = bt._fill_funding(frame, start, end)
    assert len(filled) >= 4
    assert filled["funding_rate"].notna().all()
    assert 0.0002 in filled["funding_rate"].values


def test_rate_limited_detects_hyperliquid_429():
    assert bt._rate_limited("RateLimitExceeded (HTTP 429) on hyperliquid /info reload_markets")
    assert bt._rate_limited(
        "hyperliquid POST https://api.hyperliquid.xyz/info 429 Too Many Requests"
    )
    assert bt._rate_limited("TemporaryError: rate limit exceeded")


def test_rate_limited_ignores_other_failures():
    assert not bt._rate_limited("no stats for Desk_X in backtest result")
    assert not bt._rate_limited("")


def test_fetch_funding_paginates_and_floors_hours(monkeypatch):
    start = pd.Timestamp("2026-12-01 00:00", tz="UTC")
    end = pd.Timestamp("2026-12-28 00:00", tz="UTC")
    base = int(start.timestamp() * 1000)
    first = [
        {"time": base + index * 3_600_000 + 9, "fundingRate": 0.0001}
        for index in range(bt.FUNDING_PAGE_LIMIT)
    ]
    second = [
        {"time": base + (bt.FUNDING_PAGE_LIMIT + index) * 3_600_000 + 45, "fundingRate": 0.0002}
        for index in range(100)
    ]
    calls: list[dict] = []

    class FakeResponse:
        def __init__(self, payload):
            self.payload = payload

        def raise_for_status(self):
            pass

        def json(self):
            return self.payload

    def fake_post(url, json, timeout):
        calls.append(json)
        return FakeResponse(first if len(calls) == 1 else second)

    monkeypatch.setattr(bt.requests, "post", fake_post)
    frame = bt._fetch_funding("BTC/USDC:USDC", start, end)
    assert len(calls) == 2
    assert calls[0]["startTime"] == base
    assert calls[1]["startTime"] == first[-1]["time"] + 1
    assert len(frame) == 600
    assert frame["date"].dt.minute.eq(0).all()
    assert frame["date"].dt.second.eq(0).all()
    assert frame["date"].dt.microsecond.eq(0).all()
    assert frame.iloc[0]["funding_rate"] == 0.0001
    assert frame.iloc[-1]["funding_rate"] == 0.0002


def test_fill_funding_floors_millisecond_timestamps():
    start = pd.Timestamp("2026-12-01 00:10", tz="UTC")
    end = pd.Timestamp("2026-12-01 03:10", tz="UTC")
    frame = pd.DataFrame(
        {
            "date": pd.to_datetime(
                ["2026-12-01 01:00:00.009", "2026-12-01 02:00:00.045"], utc=True
            ),
            "funding_rate": [0.0002, 0.0003],
        }
    )
    filled = bt._fill_funding(frame, start, end).set_index("date")
    assert filled.loc[pd.Timestamp("2026-12-01 01:00", tz="UTC"), "funding_rate"] == 0.0002
    assert filled.loc[pd.Timestamp("2026-12-01 02:00", tz="UTC"), "funding_rate"] == 0.0003
    assert filled.loc[pd.Timestamp("2026-12-01 00:00", tz="UTC"), "funding_rate"] == bt.DEFAULT_FUNDING_RATE
