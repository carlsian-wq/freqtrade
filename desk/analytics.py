"""Post-backtest analytics: walk-forward stability, Monte Carlo, regime label.

Pure functions over trade returns and 1h candles - no I/O, no models, so the
results are deterministic and testable. Ideas adapted from MaverickMCP's
backtesting analysis; implemented for this desk.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

DEFAULT_WINDOWS = 4
DEFAULT_ITERATIONS = 2000
DEFAULT_SEED = 42
DEFAULT_RUIN_DRAWDOWN = 0.20
MIN_MONTE_CARLO_TRADES = 5


def _clean(returns) -> list[float]:
    out: list[float] = []
    for value in returns or []:
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(number):
            out.append(number)
    return out


def extract_returns(trades: list[dict]) -> list[float]:
    """Trade profit ratios in chronological order (by close date)."""
    ordered = sorted(
        (t for t in trades or [] if t.get("profit_ratio") is not None),
        key=lambda t: str(t.get("close_date") or ""),
    )
    return _clean(t.get("profit_ratio") for t in ordered)


# -- walk-forward -----------------------------------------------------------
def walk_forward(returns: list[float], windows: int = DEFAULT_WINDOWS) -> dict:
    """Split the trades chronologically and check whether the edge holds.

    There is no parameter optimization to roll here: the setup encoding is
    fixed, so walk-forward means out-of-sample stability - every window must
    stand on its own.
    """
    clean = _clean(returns)
    if windows < 2 or len(clean) < windows:
        return {"windows": [], "consistency": 0.0, "avg_expectancy": 0.0, "verdict": "too few trades"}

    rows = []
    for index, chunk in enumerate(np.array_split(np.array(clean), windows), 1):
        wins = chunk[chunk > 0]
        gross_loss = abs(chunk[chunk < 0].sum())
        rows.append(
            {
                "window": index,
                "trades": int(len(chunk)),
                "expectancy": round(float(chunk.mean()), 6),
                "win_rate": round(float(len(wins) / len(chunk)), 4),
                "profit_factor": round(float(wins.sum() / gross_loss), 4) if gross_loss else None,
            }
        )

    positive = sum(1 for row in rows if row["expectancy"] > 0)
    consistency = positive / len(rows)
    avg_expectancy = float(np.mean([row["expectancy"] for row in rows]))
    if consistency >= 0.75 and avg_expectancy > 0:
        verdict = "stable"
    elif consistency >= 0.5:
        verdict = "mixed"
    else:
        verdict = "fragile"
    return {
        "windows": rows,
        "consistency": round(consistency, 4),
        "avg_expectancy": round(avg_expectancy, 6),
        "verdict": verdict,
    }


# -- Monte Carlo ------------------------------------------------------------
def monte_carlo(
    returns: list[float],
    iterations: int = DEFAULT_ITERATIONS,
    seed: int = DEFAULT_SEED,
    ruin_drawdown: float = DEFAULT_RUIN_DRAWDOWN,
) -> dict:
    """Bootstrap the trade sequence to see how much of the edge is luck.

    Each iteration resamples the trades with replacement and compounds them,
    giving distributions for total return and max drawdown.
    """
    clean = _clean(returns)
    if len(clean) < MIN_MONTE_CARLO_TRADES:
        return {"iterations": 0, "verdict": "too few trades"}

    rng = np.random.default_rng(seed)
    sample = np.array(clean)
    totals = np.empty(iterations)
    drawdowns = np.empty(iterations)
    for index in range(iterations):
        path = rng.choice(sample, size=len(sample), replace=True)
        equity = np.cumprod(1.0 + path)
        totals[index] = equity[-1] - 1.0
        peak = np.maximum.accumulate(equity)
        drawdowns[index] = float(np.max(1.0 - equity / peak))

    prob_positive = float((totals > 0).mean())
    prob_ruin = float((drawdowns > ruin_drawdown).mean())
    if prob_positive >= 0.9:
        verdict = "robust"
    elif prob_positive >= 0.6:
        verdict = "borderline"
    else:
        verdict = "fragile"
    return {
        "iterations": iterations,
        "seed": seed,
        "prob_positive": round(prob_positive, 4),
        "prob_ruin": round(prob_ruin, 4),
        "ruin_drawdown": ruin_drawdown,
        "total_return": {
            "p05": round(float(np.percentile(totals, 5)), 6),
            "p50": round(float(np.percentile(totals, 50)), 6),
            "p95": round(float(np.percentile(totals, 95)), 6),
        },
        "max_drawdown": {
            "p50": round(float(np.percentile(drawdowns, 50)), 6),
            "p95": round(float(np.percentile(drawdowns, 95)), 6),
        },
        "verdict": verdict,
    }


# -- regime -----------------------------------------------------------------
def _atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> float:
    prev_close = close.shift(1)
    true_range = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    return float(true_range.tail(period).mean())


def classify_regime(closes: pd.Series, highs: pd.Series, lows: pd.Series) -> dict:
    """Threshold regime label from 1h bars: trend direction plus volatility.

    trend_up   - EMA20 slope positive and price above EMA50
    trend_down - EMA20 slope negative and price below EMA50
    range      - anything else
    """
    unknown = {"label": "unknown", "slope": 0.0, "atr_pct": 0.0}
    if closes is None or len(closes) < 60:
        return unknown
    close = closes.astype(float).reset_index(drop=True)
    high = highs.astype(float).reset_index(drop=True)
    low = lows.astype(float).reset_index(drop=True)
    if not math.isfinite(float(close.iloc[-1])) or close.iloc[-1] <= 0:
        return unknown

    ema20 = close.ewm(span=20, adjust=False).mean()
    ema50 = close.ewm(span=50, adjust=False).mean()
    base = float(ema20.iloc[-10])
    slope = float(ema20.iloc[-1] / base - 1.0) if base else 0.0
    last = float(close.iloc[-1])
    atr_pct = _atr(high, low, close) / last

    if slope > 0.005 and last > float(ema50.iloc[-1]):
        label = "trend_up"
    elif slope < -0.005 and last < float(ema50.iloc[-1]):
        label = "trend_down"
    else:
        label = "range"
    return {"label": label, "slope": round(slope, 5), "atr_pct": round(atr_pct, 5)}
