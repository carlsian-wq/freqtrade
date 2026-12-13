#!/usr/bin/env python3
"""Append Hyperliquid 1-minute candles for the desk pair whitelist and watchlist.

Hyperliquid candleSnapshot returns only the latest ~5000 bars. A wide start
time is ignored, so 1-minute history is about 3.5 days and cannot be paged
backward. This writer keeps one parquet per coin and dedupes on the bar open.
A daily run extends the file. It does not replace a date-range snapshot.

The bot does not read these files. They feed backtesting and analysis.

Files (gitignored under user_data/):
  user_data/data/archive/hyperliquid/1m/{COIN}.parquet
  user_data/data/archive/hyperliquid/1m/_manifest.json
  user_data/data/archive/hyperliquid/1m/_archive.log

Columns: open_time (UTC), open, high, low, close, volume.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "user_data" / "config.json"
WATCHLIST_PATH = ROOT / "watchlist.json"
ARCHIVE_DIR = ROOT / "user_data" / "data" / "archive" / "hyperliquid" / "1m"
DEFAULT_COINS = ["BTC", "ETH", "SOL"]
URL = "https://api.hyperliquid.xyz/info"
COLUMNS = ["open_time", "open", "high", "low", "close", "volume"]
# 5000 one-minute bars is about 3.5 days. Ask for 4 so the latest window
# comes back whole. A longer ask still returns only the latest 5000.
LOOKBACK_MS = 4 * 24 * 60 * 60 * 1000
GAP_MINUTES = 2
PACE_SEC = 0.9
RETRY_WAITS = (3, 6, 12, 24, 48)


def _watchlist_coins(path: Path = WATCHLIST_PATH) -> list[str]:
    """Base coins from watchlist.json (coins, pairs or watchlist keys)."""
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return []
    if isinstance(data, list):
        entries = data
    elif isinstance(data, dict):
        entries = data.get("coins") or data.get("pairs") or data.get("watchlist") or []
    else:
        entries = []
    return [str(entry).split("/")[0].strip().upper() for entry in entries if str(entry).strip()]


def load_coins(path: Path = CONFIG_PATH) -> list[str]:
    """Base coins from the Freqtrade pair whitelist plus the desk watchlist."""
    coins: list[str] = []
    seen: set[str] = set()
    if path.exists():
        cfg = json.loads(path.read_text(encoding="utf-8"))
        pairs = (cfg.get("exchange") or {}).get("pair_whitelist") or []
        for pair in pairs:
            base = str(pair).split("/")[0].strip().upper()
            if not base or base in seen:
                continue
            if not base.isalnum():
                raise ValueError(f"pair base is not a plain ticker: {base!r}")
            seen.add(base)
            coins.append(base)
    for coin in _watchlist_coins():
        if coin and coin not in seen:
            seen.add(coin)
            coins.append(coin)
    return coins or list(DEFAULT_COINS)


def fetch_1m(coin: str, session: requests.Session) -> pd.DataFrame:
    """Latest Hyperliquid 1-minute bars for one coin. Retries a 429."""
    end_ms = int(time.time() * 1000)
    payload = {
        "type": "candleSnapshot",
        "req": {
            "coin": coin,
            "interval": "1m",
            "startTime": end_ms - LOOKBACK_MS,
            "endTime": end_ms,
        },
    }
    last_status = None
    for attempt, wait in enumerate((0,) + RETRY_WAITS):
        if wait:
            time.sleep(wait)
        resp = session.post(URL, json=payload, timeout=30)
        last_status = resp.status_code
        if resp.status_code == 429:
            continue
        resp.raise_for_status()
        data = resp.json()
        if not isinstance(data, list):
            raise RuntimeError(f"{coin}: candleSnapshot returned {type(data).__name__}")
        return _frame_from_candles(data)
    raise RuntimeError(f"{coin}: Hyperliquid 429 after retries (last status {last_status})")


def _frame_from_candles(data: list) -> pd.DataFrame:
    rows = []
    for candle in data:
        if not isinstance(candle, dict) or "t" not in candle:
            continue
        rows.append(
            {
                "open_time": pd.to_datetime(int(candle["t"]), unit="ms", utc=True),
                "open": float(candle["o"]),
                "high": float(candle["h"]),
                "low": float(candle["l"]),
                "close": float(candle["c"]),
                "volume": float(candle.get("v") or 0),
            }
        )
    frame = pd.DataFrame(rows, columns=COLUMNS)
    if frame.empty:
        return frame
    return (
        frame.drop_duplicates(subset=["open_time"], keep="last")
        .sort_values("open_time")
        .reset_index(drop=True)
    )


def read_archive(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=COLUMNS)
    frame = pd.read_parquet(path)
    if "open_time" not in frame.columns:
        raise RuntimeError(f"{path.name}: missing open_time column")
    frame["open_time"] = pd.to_datetime(frame["open_time"], utc=True)
    return frame


def merge_frames(old: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    """Combine two archives. The newer row wins for a repeated open time."""
    frames = [f for f in (old, new) if f is not None and not f.empty]
    if not frames:
        return pd.DataFrame(columns=COLUMNS)
    both = pd.concat(frames, ignore_index=True)
    both["open_time"] = pd.to_datetime(both["open_time"], utc=True)
    both = (
        both.drop_duplicates(subset=["open_time"], keep="last")
        .sort_values("open_time")
        .reset_index(drop=True)
    )
    return both[COLUMNS]


def gap_minutes(old: pd.DataFrame, new: pd.DataFrame) -> float | None:
    """Minutes missing between the stored tail and the new head.

    None when the new pull overlaps the file, or when either side is empty.
    Hyperliquid cannot fill a hole older than its retention, so a number here
    is a permanent gap.
    """
    if old is None or old.empty or new is None or new.empty:
        return None
    old_last = pd.Timestamp(old["open_time"].max())
    new_first = pd.Timestamp(new["open_time"].min())
    missing = (new_first - old_last).total_seconds() / 60.0
    if missing > GAP_MINUTES:
        return round(missing, 1)
    return None


def write_archive(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".parquet.tmp")
    frame.to_parquet(tmp, index=False)
    tmp.replace(path)


def _iso(value) -> str | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    ts = pd.Timestamp(value)
    if ts.tzinfo is None:
        ts = ts.tz_localize("UTC")
    return ts.tz_convert("UTC").isoformat()


def archive_coin(coin: str, session: requests.Session, dry_run: bool) -> dict:
    path = ARCHIVE_DIR / f"{coin}.parquet"
    old = read_archive(path)
    new = fetch_1m(coin, session)
    if new.empty:
        raise RuntimeError(f"{coin}: Hyperliquid returned no 1-minute bars")
    gap = gap_minutes(old, new)
    merged = merge_frames(old, new)
    added = int(len(merged) - len(old))
    if not dry_run:
        write_archive(path, merged)
    return {
        "coin": coin,
        "rows": int(len(merged)),
        "added": added,
        "first": _iso(merged["open_time"].iloc[0]),
        "last": _iso(merged["open_time"].iloc[-1]),
        "gap_minutes": gap,
        "dry_run": dry_run,
    }


def append_log(lines: list[str]) -> None:
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    log_path = ARCHIVE_DIR / "_archive.log"
    with log_path.open("a", encoding="utf-8") as handle:
        for line in lines:
            handle.write(line + "\n")


def write_manifest(payload: dict) -> None:
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    path = ARCHIVE_DIR / "_manifest.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def self_test() -> None:
    t0 = pd.Timestamp("2026-11-21 00:00", tz="UTC")
    old = pd.DataFrame(
        {
            "open_time": [t0, t0 + pd.Timedelta(minutes=1)],
            "open": [1.0, 1.1],
            "high": [1.2, 1.2],
            "low": [0.9, 1.0],
            "close": [1.1, 1.15],
            "volume": [10.0, 11.0],
        }
    )
    new = pd.DataFrame(
        {
            "open_time": [t0 + pd.Timedelta(minutes=1), t0 + pd.Timedelta(minutes=2)],
            "open": [9.0, 1.2],
            "high": [9.0, 1.3],
            "low": [9.0, 1.1],
            "close": [1.16, 1.25],
            "volume": [12.0, 13.0],
        }
    )
    merged = merge_frames(old, new)
    assert list(merged["open_time"]) == [
        t0,
        t0 + pd.Timedelta(minutes=1),
        t0 + pd.Timedelta(minutes=2),
    ]
    # Newer fetch wins the overlapping minute.
    assert float(merged.loc[1, "close"]) == 1.16
    assert gap_minutes(old, new) is None
    later = new.copy()
    later["open_time"] = later["open_time"] + pd.Timedelta(days=5)
    missing = gap_minutes(old, later)
    assert missing is not None and missing > GAP_MINUTES
    assert gap_minutes(old, pd.DataFrame(columns=COLUMNS)) is None
    print("self-test ok")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Append Hyperliquid 1-minute candles.")
    parser.add_argument(
        "--coins",
        default="",
        help="Comma-separated tickers. Default is the pair whitelist plus watchlist.json.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and report. Do not write parquet.",
    )
    parser.add_argument("--self-test", action="store_true", help="Check merge and gap logic.")
    args = parser.parse_args(argv)
    if args.self_test:
        self_test()
        return 0

    if args.coins.strip():
        coins = [part.strip().upper() for part in args.coins.split(",") if part.strip()]
    else:
        coins = load_coins()

    started = datetime.now(timezone.utc)
    print(f"hl_1m_archive coins={len(coins)} dry_run={args.dry_run}")
    session = requests.Session()
    results = []
    failed = []
    log_lines = [f"{started.isoformat()} start coins={len(coins)} dry_run={args.dry_run}"]
    for index, coin in enumerate(coins):
        try:
            row = archive_coin(coin, session, args.dry_run)
        except Exception as exc:
            failed.append({"coin": coin, "error": str(exc)})
            line = f"FAIL {coin} {exc}"
            print(line)
            log_lines.append(line)
        else:
            results.append(row)
            gap = row["gap_minutes"]
            gap_txt = "none" if gap is None else f"{gap}m"
            line = (
                f"OK {coin} rows={row['rows']} added={row['added']} "
                f"first={row['first']} last={row['last']} gap={gap_txt}"
            )
            print(line)
            log_lines.append(line)
        if index < len(coins) - 1:
            time.sleep(PACE_SEC)

    payload = {
        "updated": datetime.now(timezone.utc).isoformat(),
        "dry_run": bool(args.dry_run),
        "coins": {row["coin"]: row for row in results},
        "failed": failed,
    }
    if not args.dry_run:
        write_manifest(payload)
        append_log(log_lines + [f"done ok={len(results)} failed={len(failed)}"])
    print(f"done ok={len(results)} failed={len(failed)} dir={ARCHIVE_DIR}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
