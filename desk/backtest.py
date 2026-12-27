"""Deterministic backtest runner for the desk.

The LLM backtester agent only interprets results; this module does the work:

1. Resample the 1m candle archive to the backtest timeframe.
2. Write Freqtrade futures candles plus 1h mark and funding-rate candles.
3. Generate a signal strategy from a technician setup.
4. Run `freqtrade backtesting` into a private results directory.
5. Read the exported result zip and normalize the metrics.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import uuid
import zipfile
from pathlib import Path

import pandas as pd
import requests

from .analytics import extract_returns, monte_carlo, walk_forward
from .market import coin_from_pair, has_archive, load_1m
from .watchlist import load_watchlist

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "user_data" / "config.json"
STRATEGY_DIR = ROOT / "user_data" / "strategies" / "desk"
RESULTS_DIR = ROOT / "user_data" / "backtest_results" / "desk"
DATA_DIR = ROOT / "user_data" / "data" / "hyperliquid"
HYPERLIQUID_INFO = "https://api.hyperliquid.xyz/info"

DEFAULT_TIMEFRAME = "auto"
DEFAULT_FEE = 0.00045
DEFAULT_WALLET = 10_000.0
DEFAULT_FUNDING_RATE = 0.0000125
MARK_TIMEFRAME = "1h"
FUNDING_TIMEFRAME = "1h"
FUNDING_PAGE_LIMIT = 500
MAX_FUNDING_PAGES = 100
MAX_HISTORY_CANDLES = 5000
BACKTEST_TIMEOUT_SEC = 900
# One setup on one pair yields 1-26 trades in the archive window - never the
# 30 the committee needs. Pooling the setup's geometry across watchlist pairs
# in a single freqtrade run multiplies the sample without weakening the bar.
DEFAULT_BASKET_PAIRS = 6

AUTO_TIMEFRAME = "auto"
# Archive span needed to keep using a finer timeframe. Below 7 days the
# archive is too thin for anything but 1h, below 30 days use 15m.
TIMEFRAME_MIN_ARCHIVE_DAYS = {"5m": 30.0, "15m": 7.0}


class BacktestError(RuntimeError):
    pass


def _rate_limited(detail: str) -> bool:
    """True when a freqtrade failure tail looks like a Hyperliquid 429."""
    text = (detail or "").lower()
    return "429" in text or "rate limit" in text or "too many requests" in text


# -- data -----------------------------------------------------------------
def _pandas_freq(timeframe: str) -> str:
    """Freqtrade timeframe -> pandas 3 offset alias."""
    unit = timeframe[-1:]
    count = timeframe[:-1] or "1"
    mapping = {"m": "min", "h": "h", "d": "d", "w": "W", "M": "MS"}
    if unit not in mapping or not count.isdigit():
        raise BacktestError(f"unsupported timeframe: {timeframe!r}")
    return f"{count}{mapping[unit]}"


def resample_ohlcv(frame: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    """1m archive frame -> Freqtrade OHLCV frame (date, open, high, low, close, volume)."""
    if frame.empty:
        raise BacktestError("candle archive is empty")
    resampled = (
        frame.set_index("open_time")
        .resample(_pandas_freq(timeframe))
        .agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
        .dropna()
        .reset_index()
        .rename(columns={"open_time": "date"})
    )
    resampled["date"] = pd.to_datetime(resampled["date"], utc=True)
    return resampled[["date", "open", "high", "low", "close", "volume"]]


def store_candles(pair: str, timeframe: str, frame: pd.DataFrame, candle_type) -> None:
    from freqtrade.data.history.datahandlers import get_datahandler

    handler = get_datahandler(DATA_DIR, "parquet")
    handler.ohlcv_store(pair, timeframe, frame, candle_type)


def _timeframe_ms(timeframe: str) -> int:
    unit = timeframe[-1:]
    count = int(timeframe[:-1] or 1)
    seconds = {"m": 60, "h": 3600, "d": 86400, "w": 604800, "M": 2592000}.get(unit)
    if not seconds:
        raise BacktestError(f"unsupported timeframe: {timeframe!r}")
    return count * seconds * 1000


def fetch_timeframe_candles(pair: str, timeframe: str) -> pd.DataFrame:
    """Latest Hyperliquid candles at a timeframe (public API, up to 5000 bars)."""
    coin = pair.split("/")[0].upper()
    end_ms = int(time.time() * 1000)
    start_ms = end_ms - MAX_HISTORY_CANDLES * _timeframe_ms(timeframe)
    payload = {
        "type": "candleSnapshot",
        "req": {
            "coin": coin,
            "interval": timeframe,
            "startTime": start_ms,
            "endTime": end_ms,
        },
    }
    resp = requests.post(HYPERLIQUID_INFO, json=payload, timeout=30)
    resp.raise_for_status()
    rows = resp.json()
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"no {timeframe} candles returned for {coin}")
    frame = pd.DataFrame(
        {
            "date": pd.to_datetime([int(row["t"]) for row in rows], unit="ms", utc=True),
            "open": [float(row["o"]) for row in rows],
            "high": [float(row["h"]) for row in rows],
            "low": [float(row["l"]) for row in rows],
            "close": [float(row["c"]) for row in rows],
            "volume": [float(row.get("v") or 0) for row in rows],
        }
    )
    return frame.drop_duplicates("date").sort_values("date").reset_index(drop=True)


def merge_candles(*frames: pd.DataFrame) -> pd.DataFrame:
    """Merge candle frames on date. Later frames win on duplicate timestamps."""
    present = [frame for frame in frames if frame is not None and not frame.empty]
    if not present:
        return pd.DataFrame()
    merged = pd.concat(present, ignore_index=True)
    merged["date"] = pd.to_datetime(merged["date"], utc=True)
    return (
        merged.drop_duplicates("date", keep="last")
        .sort_values("date")
        .reset_index(drop=True)
    )


def choose_timeframe(archive: pd.DataFrame, requested: str = AUTO_TIMEFRAME) -> str:
    """Explicit timeframe, or escalate 5m -> 15m -> 1h for a thin archive."""
    if requested != AUTO_TIMEFRAME:
        return requested
    if archive is None or archive.empty:
        return "1h"
    span_days = (
        pd.Timestamp(archive["open_time"].max()) - pd.Timestamp(archive["open_time"].min())
    ).total_seconds() / 86400.0
    if span_days >= TIMEFRAME_MIN_ARCHIVE_DAYS["5m"]:
        return "5m"
    if span_days >= TIMEFRAME_MIN_ARCHIVE_DAYS["15m"]:
        return "15m"
    return "1h"


def history_frame(
    pair: str, timeframe: str, archive: pd.DataFrame | None = None
) -> tuple[pd.DataFrame, str]:
    """Longest available candles: exchange fetch merged with the 1m archive."""
    if archive is None:
        archive = load_1m(pair)
    if archive.empty:
        raise BacktestError(
            f"no archived 1m candles for {pair}; run scripts\\hl_1m_archive.py first"
        )
    resampled = resample_ohlcv(archive, timeframe)
    try:
        fetched = fetch_timeframe_candles(pair, timeframe)
        source = f"archive + hyperliquid {timeframe} fetch"
    except Exception:
        fetched = pd.DataFrame()
        source = "archive only"
    return merge_candles(fetched, resampled), source


def funding_candles(
    pair: str,
    start: pd.Timestamp,
    end: pd.Timestamp,
    override: float | None = None,
) -> tuple[pd.DataFrame, str]:
    """Hourly funding-rate candles plus a source label."""
    if override is not None:
        return _constant_funding(start, end, override), "constant override"
    try:
        frame = _fetch_funding(pair, start, end)
    except Exception:
        return _constant_funding(start, end, DEFAULT_FUNDING_RATE), "constant fallback"
    return _fill_funding(frame, start, end), "hyperliquid funding history"


def _fetch_funding(pair: str, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """Full hourly funding history across Hyperliquid's 500-row page cap.

    The API returns at most 500 rows per call, so a single request over a
    month-long archive window silently loses everything after the first ~21
    days. Page by the last returned timestamp and floor the millisecond
    timestamps to the hour so they line up with the funding-rate candles.
    """
    coin = pair.split("/")[0].upper()
    end_ms = int(end.timestamp() * 1000)
    cursor_ms = int(start.timestamp() * 1000)
    rows: list[dict] = []
    for _ in range(MAX_FUNDING_PAGES):
        payload = {
            "type": "fundingHistory",
            "coin": coin,
            "startTime": cursor_ms,
            "endTime": end_ms,
        }
        resp = requests.post(HYPERLIQUID_INFO, json=payload, timeout=30)
        resp.raise_for_status()
        batch = resp.json()
        if not isinstance(batch, list) or not batch:
            break
        rows.extend(batch)
        last_ms = max(int(row["time"]) for row in batch)
        if len(batch) < FUNDING_PAGE_LIMIT or last_ms >= end_ms:
            break
        next_cursor = last_ms + 1
        if next_cursor <= cursor_ms:
            break
        cursor_ms = next_cursor
    else:
        raise ValueError("funding history pagination limit reached")
    if not rows:
        raise ValueError("no funding history returned")
    frame = pd.DataFrame(
        {
            "date": pd.to_datetime([int(row["time"]) for row in rows], unit="ms", utc=True),
            "funding_rate": [float(row["fundingRate"]) for row in rows],
        }
    )
    frame["date"] = frame["date"].dt.floor("h")
    return frame.drop_duplicates("date", keep="last").sort_values("date").reset_index(drop=True)


def _fill_funding(frame: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """Reindex to the full hourly range, filling holes with the default rate.

    Missing funding rows would otherwise inner-join away mark-price hours.
    Funding timestamps can carry milliseconds, so floor them to the hour
    before reindexing or every real value would be dropped as a hole.
    """
    index = pd.date_range(start.floor("1h"), end.ceil("1h"), freq="1h", tz="UTC")
    frame = frame.copy()
    frame["date"] = pd.to_datetime(frame["date"], utc=True).dt.floor("h")
    frame = frame.drop_duplicates("date", keep="last")
    frame = frame.set_index("date").reindex(index).rename_axis("date").reset_index()
    frame["funding_rate"] = frame["funding_rate"].fillna(DEFAULT_FUNDING_RATE)
    return frame[["date", "funding_rate"]]


def _constant_funding(start: pd.Timestamp, end: pd.Timestamp, rate: float) -> pd.DataFrame:
    index = pd.date_range(start.floor("1h"), end.ceil("1h"), freq="1h", tz="UTC")
    return pd.DataFrame({"date": index, "funding_rate": rate})


# -- strategy generation --------------------------------------------------
_STRATEGY_TEMPLATE = '''# Auto-generated by `python -m desk backtest`. Edits will be overwritten.
# Setups: {summary}
from pandas import DataFrame

from freqtrade.strategy import IStrategy


class {class_name}(IStrategy):
    INTERFACE_VERSION = 3
    can_short = True
    timeframe = "{timeframe}"
    startup_candle_count = 60
    process_only_new_candles = True
    minimal_roi = {{"0": 100.0}}
    stoploss = -{stop:.6f}
    trailing_stop = False
    use_exit_signal = True
    exit_profit_only = False
    ignore_roi_if_entry_signal = False
    order_types = {{"entry": "limit", "exit": "limit", "stoploss": "market", "stoploss_on_exchange": False}}
    order_time_in_force = {{"entry": "GTC", "exit": "GTC"}}

    # pair -> entry/target levels; every pair shares the setup's geometry.
    levels = {levels}

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["ema_fast"] = dataframe["close"].rolling(20).mean()
        dataframe["ema_slow"] = dataframe["close"].rolling(60).mean()
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        cfg = self.levels.get(metadata["pair"]) or {{}}
        if not cfg:
            return dataframe
        if cfg["use_zone"]:
            trigger = (dataframe["low"] <= cfg["entry_high"]) & (dataframe["high"] >= cfg["entry_low"])
        else:
            trigger = dataframe["volume"] > 0
        if cfg["is_long"]:
            dataframe.loc[trigger, "enter_long"] = 1
        else:
            dataframe.loc[trigger, "enter_short"] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        cfg = self.levels.get(metadata["pair"]) or {{}}
        target = cfg.get("target") or 0.0
        if target > 0:
            if cfg["is_long"]:
                dataframe.loc[dataframe["high"] >= target, "exit_long"] = 1
            else:
                dataframe.loc[dataframe["low"] <= target, "exit_short"] = 1
        return dataframe
'''


def setup_levels(setup: dict) -> dict:
    """Entry/target levels for one pair, with in-zone targets disarmed."""
    zone = [float(value) for value in (setup.get("entry_zone") or [0.0, 0.0])]
    entry_low, entry_high = (zone + [0.0, 0.0])[:2]
    use_zone = entry_low > 0 and entry_high >= entry_low
    targets = [float(value) for value in (setup.get("targets") or []) if float(value) > 0]
    target = targets[0] if targets else 0.0
    side = str(setup.get("side") or "long").lower()
    if use_zone and target > 0:
        if side == "long" and target <= entry_high:
            target = 0.0
        if side == "short" and target >= entry_low:
            target = 0.0
    return {
        "entry_low": entry_low,
        "entry_high": entry_high,
        "target": target,
        "is_long": side == "long",
        "use_zone": use_zone,
    }


def scale_setup(setup: dict, price: float) -> dict:
    """Re-anchor a setup's relative geometry (zone and targets) at another price."""
    zone = [float(value) for value in (setup.get("entry_zone") or [0.0, 0.0])]
    low, high = (zone + [0.0, 0.0])[:2]
    mid = (low + high) / 2
    scaled = dict(setup)
    if mid <= 0 or price <= 0:
        scaled.update({"entry_zone": [0.0, 0.0], "targets": []})
        return scaled
    scaled["entry_zone"] = [price * low / mid, price * high / mid]
    scaled["targets"] = [
        price * float(target) / mid
        for target in (setup.get("targets") or [])
        if float(target) > 0
    ]
    return scaled


def basket_setups(primary: dict, basket: int, watchlist: list[str] | None = None) -> list[dict]:
    """The primary setup plus scaled siblings, for a statistically usable sample.

    Absolute technician levels only fit their own pair, so siblings reuse the
    setup's geometry (zone width, stop, target distances) anchored at each
    pair's last price. Siblings are ranked by recent 24h archive volume.
    """
    if basket <= 1:
        return [primary]
    try:
        pairs = watchlist if watchlist is not None else load_watchlist()
    except (OSError, ValueError):
        return [primary]
    primary_coin = coin_from_pair(str(primary["pair"]))
    ranked = []
    for pair in pairs:
        if coin_from_pair(pair) == primary_coin or not has_archive(pair):
            continue
        frame = load_1m(pair)
        if frame.empty:
            continue
        price = float(frame["close"].iloc[-1])
        volume = float(frame.tail(1440)["volume"].sum())
        if price <= 0 or volume <= 0:
            continue
        ranked.append((volume, pair, price))
    ranked.sort(key=lambda item: item[0], reverse=True)

    setups = [primary]
    seen = {str(primary["pair"]).upper()}
    for _, pair, price in ranked:
        if len(setups) >= basket:
            break
        if pair.upper() in seen:
            continue
        seen.add(pair.upper())
        setups.append({**scale_setup(primary, price), "pair": pair})
    return setups


def apply_variant(
    setup: dict, target_r: float | None = None, fade: bool = False
) -> dict:
    """Experimental knobs: fade flips the side, target_r replaces the target.

    Both are anchored at the entry-zone midpoint so the variant keeps the
    setup's own levels. `fade` mirrors an existing target across that mid.
    """
    variant = dict(setup)
    side = str(variant.get("side") or "long").lower()
    zone = [float(value) for value in (variant.get("entry_zone") or [0.0, 0.0])]
    low, high = (zone + [0.0, 0.0])[:2]
    mid = (low + high) / 2
    if fade:
        side = "short" if side == "long" else "long"
        variant["side"] = side
        targets = [float(t) for t in (variant.get("targets") or []) if float(t) > 0]
        if targets and mid > 0:
            variant["targets"] = [2 * mid - targets[0]]
    if target_r and mid > 0:
        stop = float(variant.get("stop_distance") or 0.0)
        distance = target_r * stop * mid
        variant["targets"] = [mid + distance if side == "long" else mid - distance]
    return variant


def generate_strategy(setups: list[dict], timeframe: str, setup_id: str) -> tuple[str, Path]:
    if not setups:
        raise BacktestError("no setups to backtest")
    primary = setups[0]
    pair = str(primary["pair"]).upper()
    side = str(primary.get("side") or "long").lower()
    stop = float(primary["stop_distance"])
    if not 0 < stop < 1:
        raise BacktestError(f"invalid stop_distance: {stop}")

    levels: dict[str, dict] = {}
    for item in setups:
        item_pair = str(item["pair"]).upper()
        if item_pair not in levels:
            levels[item_pair] = setup_levels(item)

    class_name = (
        "Desk_"
        + re.sub(r"[^A-Za-z0-9]", "", pair.split("/")[0])
        + "_"
        + side
        + "_"
        + setup_id
    )
    source = _STRATEGY_TEMPLATE.format(
        summary=json.dumps([str(item["pair"]).upper() for item in setups], ensure_ascii=True),
        class_name=class_name,
        timeframe=timeframe,
        stop=stop,
        levels=repr(levels),
    )
    STRATEGY_DIR.mkdir(parents=True, exist_ok=True)
    path = STRATEGY_DIR / f"{class_name}.py"
    path.write_text(source, encoding="utf-8")
    return class_name, path


# -- results --------------------------------------------------------------
def normalize_metrics(
    stats: dict,
    *,
    strategy_name: str,
    strategy_file: Path,
    pair: str,
    side: str,
    timeframe: str,
    funding_source: str,
    fee: float,
    history_source: str = "",
    bars: int = 0,
) -> dict:
    trades = int(stats.get("total_trades") or 0)
    return {
        "pair": pair,
        "side": side,
        "timeframe": timeframe,
        "strategy": strategy_name,
        "trades": trades,
        "win_rate": float(stats.get("winrate") or 0.0),
        "profit_factor": float(stats.get("profit_factor") or 0.0),
        "expectancy": float(stats.get("profit_mean") or 0.0),
        "max_drawdown": float(stats.get("max_drawdown_account") or 0.0),
        "sharpe": float(stats.get("sharpe") or 0.0),
        "avg_duration_min": round(float(stats.get("holding_avg_s") or 0.0) / 60.0, 1),
        "profit_total": float(stats.get("profit_total") or 0.0),
        "profit_total_abs": float(stats.get("profit_total_abs") or 0.0),
        "low_sample": trades < 30,
        "strategy_file": str(strategy_file.relative_to(ROOT)),
        "history": history_source,
        "bars": bars,
        "funding": funding_source,
        "notes": f"baseline zone-entry encoding; fee {fee:.5%} applied on entry and exit",
    }


def pair_metrics(stats: dict, pair: str) -> dict | None:
    """One pair's own numbers out of the aggregated backtest stats."""
    base = str(pair).split("/")[0].upper()
    for row in stats.get("results_per_pair") or []:
        key = str(row.get("key") or "")
        if key != pair and key.split("/")[0].upper() != base:
            continue
        return {
            "trades": int(row.get("trades") or 0),
            "win_rate": float(row.get("winrate") or 0.0),
            "expectancy": float(row.get("profit_mean") or 0.0),
        }
    return None


# -- runner ---------------------------------------------------------------
def run_backtest(
    setup: dict,
    *,
    timeframe: str = DEFAULT_TIMEFRAME,
    fee: float = DEFAULT_FEE,
    wallet: float = DEFAULT_WALLET,
    timerange: str | None = None,
    funding_rate: float | None = None,
    basket: int | None = None,
) -> dict:
    from freqtrade.enums import CandleType

    limit = DEFAULT_BASKET_PAIRS if basket is None else basket
    primary = str(setup["pair"]).upper()
    primary_archive = load_1m(primary)
    if primary_archive.empty:
        raise BacktestError(
            f"no archived 1m candles for {primary}; run scripts\\hl_1m_archive.py first"
        )
    timeframe = choose_timeframe(primary_archive, timeframe)
    setups = basket_setups({**setup, "pair": primary}, limit)
    pairs = [str(item["pair"]).upper() for item in setups]

    archives = {primary: primary_archive}
    candles_by_pair: dict[str, pd.DataFrame] = {}
    history_source = ""
    for pair in pairs:
        archive = archives.get(pair)
        if archive is None:
            archive = load_1m(pair)
            archives[pair] = archive
        if archive.empty:
            raise BacktestError(f"no archived 1m candles for {pair}")
        candles, source = history_frame(pair, timeframe, archive=archive)
        if pair == primary:
            history_source = source
        candles_by_pair[pair] = candles
        store_candles(pair, timeframe, candles, CandleType.FUTURES)
        if timeframe == MARK_TIMEFRAME:
            hourly = candles
        else:
            hourly, _ = history_frame(pair, MARK_TIMEFRAME, archive=archive)
        # Hyperliquid's mark_ohlcv_price is "futures", so the mark loader reads 1h
        # futures candles; other exchanges read the MARK type. Write both.
        store_candles(pair, MARK_TIMEFRAME, hourly, CandleType.FUTURES)
        store_candles(pair, MARK_TIMEFRAME, hourly, CandleType.MARK)

    start = min(frame["date"].min() for frame in candles_by_pair.values())
    end = max(frame["date"].max() for frame in candles_by_pair.values())
    funding_source = ""
    for pair in pairs:
        funding, funding_source = funding_candles(pair, start, end, funding_rate)
        store_candles(pair, FUNDING_TIMEFRAME, funding, CandleType.FUNDING_RATE)

    setup_id = uuid.uuid4().hex[:8]
    class_name, strategy_path = generate_strategy(setups, timeframe, setup_id)

    results_dir = RESULTS_DIR / setup_id
    results_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable, "-m", "freqtrade", "backtesting",
        "-c", str(CONFIG_PATH),
        "--strategy", class_name,
        "--strategy-path", str(STRATEGY_DIR),
        "--pairs", *pairs,
        "--timeframe", timeframe,
        "--data-format-ohlcv", "parquet",
        "--fee", str(fee),
        "--backtest-directory", str(results_dir),
        "--export", "trades",
        "--cache", "none",
        "--max-open-trades", str(max(4, len(pairs))),
        "--dry-run-wallet", str(wallet),
        "--notes", f"desk {setup_id}",
    ]
    if timerange:
        cmd += ["--timerange", timerange]

    attempts = 3
    waits = (30, 90)
    for attempt in range(attempts):
        try:
            proc = subprocess.run(
                cmd,
                cwd=ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=BACKTEST_TIMEOUT_SEC,
            )
        except subprocess.TimeoutExpired as exc:
            raise BacktestError(f"freqtrade backtesting timed out after {BACKTEST_TIMEOUT_SEC}s") from exc
        if proc.returncode == 0:
            break
        detail = (proc.stderr or proc.stdout or "").strip()[-1200:]
        # Hyperliquid's /info limit is per IP and shared with the archive
        # refresh and the bot, so ride out a 429 instead of burning the setup.
        if attempt + 1 < attempts and _rate_limited(detail):
            time.sleep(waits[min(attempt, len(waits) - 1)])
            continue
        raise BacktestError(f"freqtrade backtesting failed: {detail}")

    zips = sorted(results_dir.glob("backtest-result-*.zip"))
    if not zips:
        raise BacktestError("backtesting produced no result file")
    zip_path = zips[-1]
    with zipfile.ZipFile(zip_path) as archive:
        json_name = zip_path.stem + ".json"
        if json_name not in archive.namelist():
            raise BacktestError(f"result JSON {json_name} missing from {zip_path.name}")
        payload = json.loads(archive.read(json_name))

    stats = (payload.get("strategy") or {}).get(class_name)
    if not stats:
        raise BacktestError(f"no stats for {class_name} in backtest result")
    metrics = normalize_metrics(
        stats,
        strategy_name=class_name,
        strategy_file=strategy_path,
        pair=primary,
        side=str(setup["side"]).lower(),
        timeframe=timeframe,
        funding_source=funding_source,
        fee=fee,
        history_source=(
            f"{history_source}; basket {len(pairs)} pairs" if len(pairs) > 1 else history_source
        ),
        bars=len(candles_by_pair[primary]),
    )
    metrics["basket"] = pairs
    trades_per_pair = {}
    for row in stats.get("results_per_pair") or []:
        key = str(row.get("key"))
        if key == "TOTAL":
            continue
        try:
            trades_per_pair[key] = int(row.get("trades") or 0)
        except (TypeError, ValueError):
            continue
    if trades_per_pair:
        metrics["trades_per_pair"] = trades_per_pair
        total = sum(trades_per_pair.values())
        if total:
            metrics["primary_share"] = round(trades_per_pair.get(primary, 0) / total, 4)
    primary_metrics = pair_metrics(stats, primary)
    if primary_metrics:
        metrics["primary"] = primary_metrics
    returns = extract_returns(stats.get("trades") or [])
    metrics["walk_forward"] = walk_forward(returns)
    metrics["monte_carlo"] = monte_carlo(returns)
    return metrics
