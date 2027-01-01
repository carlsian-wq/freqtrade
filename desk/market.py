"""Read the Hyperliquid candle archive and build compact market snapshots."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .analytics import classify_regime

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_DIR = ROOT / "user_data" / "data" / "archive" / "hyperliquid" / "1m"


def coin_from_pair(pair: str) -> str:
    return pair.split("/")[0].strip().upper()


def archive_path(pair: str) -> Path:
    return ARCHIVE_DIR / f"{coin_from_pair(pair)}.parquet"


def has_archive(pair: str) -> bool:
    return archive_path(pair).exists()


def load_1m(pair: str) -> pd.DataFrame:
    path = archive_path(pair)
    if not path.exists():
        return pd.DataFrame()
    frame = pd.read_parquet(path)
    if "open_time" not in frame.columns:
        return pd.DataFrame()
    frame["open_time"] = pd.to_datetime(frame["open_time"], utc=True)
    return frame.sort_values("open_time").reset_index(drop=True)


def archive_age_min(last_open, now=None) -> float:
    """Minutes since the last stored 1m bar closed (open_time + 1 minute)."""
    last_close = pd.Timestamp(last_open) + pd.Timedelta(minutes=1)
    if last_close.tzinfo is None:
        last_close = last_close.tz_localize("UTC")
    else:
        last_close = last_close.tz_convert("UTC")
    moment = pd.Timestamp(now) if now is not None else pd.Timestamp.now(tz="UTC")
    if moment.tzinfo is None:
        moment = moment.tz_localize("UTC")
    else:
        moment = moment.tz_convert("UTC")
    return max(0.0, (moment - last_close).total_seconds() / 60.0)


def snapshot(pair: str, hours: int = 24) -> dict:
    frame = load_1m(pair)
    if frame.empty:
        return {"pair": pair, "error": f"no archive data for {pair}"}

    last_ts = frame["open_time"].max()
    window = frame[frame["open_time"] >= last_ts - pd.Timedelta(hours=hours)]
    if window.empty:
        window = frame.tail(60)

    first = float(window["open"].iloc[0])
    last = float(window["close"].iloc[-1])
    high = float(window["high"].max())
    low = float(window["low"].min())
    volume = float(window["volume"].sum())
    age_min = archive_age_min(last_ts)

    hourly = (
        window.set_index("open_time")
        .resample("1h")
        .agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
        .dropna()
    )
    atr = _atr(hourly, 14)
    # Regime reads the full archive, not just the 24h window, so EMA50 has history.
    full_hourly = (
        frame.set_index("open_time")
        .resample("1h")
        .agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
        .dropna()
    )
    regime = classify_regime(full_hourly["close"], full_hourly["high"], full_hourly["low"])
    bars = [
        f"{ts.strftime('%m-%d %Hh')} O{row.open:.6g} H{row.high:.6g} "
        f"L{row.low:.6g} C{row.close:.6g} V{row.volume:.0f}"
        for ts, row in hourly.tail(12).iterrows()
    ]
    return {
        "pair": pair,
        "last": last,
        "change": last / first - 1 if first else 0.0,
        "high": high,
        "low": low,
        "volume": volume,
        "atr": atr,
        "age_min": round(age_min, 1),
        "regime": regime["label"],
        "hourly": bars,
    }


def _atr(frame: pd.DataFrame, period: int = 14) -> float:
    """Average true range on the resampled bars, in price units."""
    if len(frame) < 2:
        return 0.0
    high, low, close = frame["high"], frame["low"], frame["close"]
    prev_close = close.shift(1)
    true_range = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    return float(true_range.tail(period).mean())


def format_snapshot(snap: dict, hours: int = 24) -> str:
    """Render a snapshot dict as the compact prompt block."""
    pair = snap.get("pair") or "?"
    if snap.get("error"):
        return f"{pair}: {snap['error']}"
    age = snap.get("age_min")
    age_text = f"{float(age):.0f}m" if age is not None else "unknown"
    header = (
        f"{pair} last={float(snap.get('last') or 0.0):.6g} "
        f"change_{hours}h={float(snap.get('change') or 0.0):+.2%} "
        f"high={float(snap.get('high') or 0.0):.6g} "
        f"low={float(snap.get('low') or 0.0):.6g} "
        f"volume={float(snap.get('volume') or 0.0):.0f} "
        f"atr_1h={float(snap.get('atr') or 0.0):.6g} archive_age={age_text} "
        f"regime={snap.get('regime') or 'unknown'}"
    )
    bars = snap.get("hourly") or []
    if not bars:
        return header
    return "\n".join([header, "recent 1h bars:", *[f"  {bar}" for bar in bars]])


def snapshot_text(pair: str, hours: int = 24) -> str:
    return format_snapshot(snapshot(pair, hours), hours)


def snapshot_line(pair: str, hours: int = 24) -> str:
    """One compact line per pair, for wide watchlist scans."""
    snap = snapshot(pair, hours)
    if "error" in snap:
        return f"{snap['pair']}: {snap['error']}"
    return (
        f"{snap['pair']} last={snap['last']:.6g} chg={snap['change']:+.2%} "
        f"hi={snap['high']:.6g} lo={snap['low']:.6g} vol={snap['volume']:.0f} "
        f"atr={snap['atr']:.6g} age={snap['age_min']:.0f}m regime={snap['regime']}"
    )
