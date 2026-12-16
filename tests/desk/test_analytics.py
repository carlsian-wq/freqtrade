"""Tests for post-backtest analytics (walk-forward, Monte Carlo, regime)."""

import numpy as np
import pandas as pd

from desk.analytics import classify_regime, extract_returns, monte_carlo, walk_forward


def test_extract_returns_orders_by_close_date():
    trades = [
        {"close_date": "2026-12-02", "profit_ratio": 0.02},
        {"close_date": "2026-12-01", "profit_ratio": -0.01},
        {"close_date": "2026-12-03", "profit_ratio": None},
        {"close_date": "2026-12-04", "profit_ratio": float("nan")},
    ]
    assert extract_returns(trades) == [-0.01, 0.02]


def test_walk_forward_all_positive_is_stable():
    result = walk_forward([0.01, 0.02, 0.01, 0.03, 0.02, 0.01, 0.02, 0.01])
    assert result["verdict"] == "stable"
    assert result["consistency"] == 1.0
    assert len(result["windows"]) == 4
    assert all(row["trades"] == 2 for row in result["windows"])


def test_walk_forward_mixed_windows():
    result = walk_forward([0.01, 0.01, -0.01, -0.01])
    assert result["consistency"] == 0.5
    assert result["verdict"] == "mixed"


def test_walk_forward_too_few_trades():
    result = walk_forward([0.01])
    assert result["verdict"] == "too few trades"
    assert result["windows"] == []


def test_monte_carlo_is_deterministic_with_seed():
    returns = [0.02, -0.01, 0.03, -0.02, 0.01, 0.015, -0.005]
    first = monte_carlo(returns, iterations=500, seed=7)
    second = monte_carlo(returns, iterations=500, seed=7)
    assert first == second
    assert 0.0 <= first["prob_positive"] <= 1.0
    assert first["total_return"]["p05"] <= first["total_return"]["p50"] <= first["total_return"]["p95"]
    assert first["max_drawdown"]["p50"] <= first["max_drawdown"]["p95"]


def test_monte_carlo_too_few_trades():
    assert monte_carlo([0.01])["verdict"] == "too few trades"


def _series(values):
    closes = pd.Series(values, dtype=float)
    return closes, closes + 0.5, closes - 0.5


def test_classify_regime_trend_up():
    values = np.linspace(100, 130, 120) + np.sin(np.arange(120)) * 0.2
    result = classify_regime(*_series(values))
    assert result["label"] == "trend_up"
    assert result["slope"] > 0
    assert result["atr_pct"] > 0


def test_classify_regime_trend_down():
    values = np.linspace(130, 100, 120) + np.sin(np.arange(120)) * 0.2
    assert classify_regime(*_series(values))["label"] == "trend_down"


def test_classify_regime_range():
    values = 100 + np.sin(np.arange(120)) * 0.5
    assert classify_regime(*_series(values))["label"] == "range"


def test_classify_regime_unknown_when_short():
    assert classify_regime(*_series([100.0] * 10))["label"] == "unknown"
