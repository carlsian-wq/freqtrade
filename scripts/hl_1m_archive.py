#!/usr/bin/env python3
# ruff: noqa: S101
"""Append Hyperliquid 1-minute candles for the desk pair whitelist and watchlist.

Hyperliquid candleSnapshot returns only the latest ~5000 bars. A wide start
time is ignored, so 1-minute history is about 3.5 days and cannot be paged
backward. This writer keeps one parquet per coin and dedupes on the bar open.
A daily run extends the file. It does not replace a date-range snapshot.

The forming minute is dropped. A bar opened at T is final only at T+1 minute,
and writing it would let a review treat a partial candle as the close.

Writers share one lock file so a single-coin refresh cannot overlap a full
refresh. ``--lock-wait 0`` exits 2 immediately when the lock is held. The
manifest is merged per coin: ``--coins SUPER`` updates SUPER and leaves the
other coins in place.

The bot does not read these files. They feed backtesting and analysis.

Files (gitignored under user_data/):
  user_data/data/archive/hyperliquid/1m/{COIN}.parquet
  user_data/data/archive/hyperliquid/1m/_manifest.json
  user_data/data/archive/hyperliquid/1m/_archive.log
  user_data/data/archive/hyperliquid/1m/_archive.lock

Columns: open_time (UTC), open, high, low, close, volume.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Self

import pandas as pd
import requests


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "user_data" / "config.json"
WATCHLIST_PATH = ROOT / "watchlist.json"
ARCHIVE_DIR = ROOT / "user_data" / "data" / "archive" / "hyperliquid" / "1m"
LOCK_PATH = ARCHIVE_DIR / "_archive.lock"
DEFAULT_COINS = ["BTC", "ETH", "SOL"]
URL = "https://api.hyperliquid.xyz/info"
COLUMNS = ["open_time", "open", "high", "low", "close", "volume"]
# 5000 one-minute bars is about 3.5 days. Ask for 4 so the latest window
# comes back whole. A longer ask still returns only the latest 5000.
LOOKBACK_MS = 4 * 24 * 60 * 60 * 1000
GAP_MINUTES = 2
PACE_SEC = 0.9
RETRY_WAITS = (3, 6, 12, 24, 48)
# A full whitelist refresh is about a minute. Wait long enough for one of
# those to finish, then give up instead of writing beside it.
LOCK_WAIT_SEC = 240
EXIT_BUSY = 2


class ArchiveBusy(RuntimeError):
    """Another refresh holds the archive lock."""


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
    for _attempt, wait in enumerate((0,) + RETRY_WAITS):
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


def drop_open_bar(frame: pd.DataFrame, now: datetime | None = None) -> pd.DataFrame:
    """Drop the minute that has not closed yet.

    A 1-minute bar opened at T is final at T+1 minute. The snapshot includes
    the forming bar; keeping it would store a partial candle as if it had closed.
    """
    if frame is None or frame.empty:
        return frame
    moment = now or datetime.now(UTC)
    closed_before = pd.Timestamp(moment)
    if closed_before.tzinfo is None:
        closed_before = closed_before.tz_localize("UTC")
    else:
        closed_before = closed_before.tz_convert("UTC")
    closed_before = closed_before.floor("min")
    return frame.loc[frame["open_time"] < closed_before].reset_index(drop=True)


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
    """Write parquet via a unique temp file so two coins never share one .tmp."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.stem}.{os.getpid()}.{time.time_ns()}.parquet.tmp")
    try:
        frame.to_parquet(tmp, index=False)
        tmp.replace(path)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)


def _lock_file(handle) -> None:
    if os.name == "nt":
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        return
    import fcntl

    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock_file(handle) -> None:
    if os.name == "nt":
        import msvcrt

        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            return
        return
    import fcntl

    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


class ArchiveLock:
    """Exclusive lock around parquet and manifest writes.

    The OS releases the lock when the process exits, including a crash, so a
    stale lock file does not block the next run.
    """

    def __init__(self, path: Path | None = None, timeout: float = LOCK_WAIT_SEC):
        self.path = LOCK_PATH if path is None else Path(path)
        self.timeout = max(0.0, float(timeout))
        self._handle = None

    def __enter__(self) -> Self:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._handle = self.path.open("a+b")
        deadline = time.monotonic() + self.timeout
        while True:
            try:
                _lock_file(self._handle)
                return self
            except OSError:
                if time.monotonic() >= deadline:
                    self._handle.close()
                    self._handle = None
                    raise ArchiveBusy(f"archive busy: {self.path.name} is locked") from None
                time.sleep(min(0.25, max(0.0, deadline - time.monotonic())))

    def __exit__(self, exc_type, exc, tb) -> None:
        handle = self._handle
        self._handle = None
        if handle is None:
            return
        try:
            _unlock_file(handle)
        finally:
            handle.close()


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
    new = drop_open_bar(fetch_1m(coin, session))
    if new.empty:
        raise RuntimeError(f"{coin}: Hyperliquid returned no closed 1-minute bars")
    gap = gap_minutes(old, new)
    merged = merge_frames(old, new)
    added = int(len(merged) - len(old))
    if not dry_run:
        write_archive(path, merged)
    return {
        "coin": coin,
        "rows": len(merged),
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


def read_manifest(path: Path | None = None) -> dict:
    path = Path(path) if path else ARCHIVE_DIR / "_manifest.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def merge_manifest(existing: dict, update: dict) -> dict:
    """Fold one run into the stored manifest. Coins this run did not touch stay."""
    prior = existing if isinstance(existing, dict) else {}
    coins = dict(prior.get("coins") or {})
    fresh = update.get("coins") or {}
    if not isinstance(fresh, dict):
        fresh = {}
    coins.update(fresh)
    touched = set(fresh)
    failed_now = []
    for item in update.get("failed") or []:
        if isinstance(item, dict) and item.get("coin"):
            failed_now.append({"coin": item["coin"], "error": str(item.get("error") or "")})
            touched.add(item["coin"])
    failed = [
        item
        for item in (prior.get("failed") or [])
        if isinstance(item, dict) and item.get("coin") not in touched
    ]
    failed.extend(failed_now)
    return {
        "updated": update.get("updated") or prior.get("updated"),
        "dry_run": bool(update.get("dry_run", prior.get("dry_run", False))),
        "coins": coins,
        "failed": failed,
    }


def write_manifest(payload: dict, path: Path | None = None) -> dict:
    """Merge payload into the manifest and replace the file atomically."""
    path = Path(path) if path else ARCHIVE_DIR / "_manifest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    merged = merge_manifest(read_manifest(path), payload)
    tmp = path.with_name(f".{path.stem}.{os.getpid()}.{time.time_ns()}.json.tmp")
    try:
        tmp.write_text(json.dumps(merged, indent=2), encoding="utf-8")
        tmp.replace(path)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
    return merged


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
    partial = pd.DataFrame(
        {
            "open_time": [t0, t0 + pd.Timedelta(minutes=1), t0 + pd.Timedelta(minutes=2)],
            "open": [1.0, 1.0, 1.0],
            "high": [1.0, 1.0, 1.0],
            "low": [1.0, 1.0, 1.0],
            "close": [1.0, 1.0, 1.0],
            "volume": [1.0, 1.0, 1.0],
        }
    )
    kept = drop_open_bar(partial, now=(t0 + pd.Timedelta(minutes=2, seconds=30)).to_pydatetime())
    assert list(kept["open_time"]) == [t0, t0 + pd.Timedelta(minutes=1)]
    merged_manifest = merge_manifest(
        {
            "updated": "old",
            "dry_run": False,
            "coins": {"BTC": {"coin": "BTC"}, "ETH": {"coin": "ETH"}},
            "failed": [{"coin": "SOL", "error": "old"}, {"coin": "BTC", "error": "old"}],
        },
        {
            "updated": "new",
            "dry_run": False,
            "coins": {"BTC": {"coin": "BTC"}, "SUPER": {"coin": "SUPER"}},
            "failed": [{"coin": "SOL", "error": "new"}],
        },
    )
    assert set(merged_manifest["coins"]) == {"BTC", "ETH", "SUPER"}
    assert merged_manifest["failed"] == [{"coin": "SOL", "error": "new"}]
    assert merged_manifest["updated"] == "new"
    print("self-test ok")


def run_archive(coins: list[str], dry_run: bool) -> int:
    started = datetime.now(UTC)
    print(f"hl_1m_archive coins={len(coins)} dry_run={dry_run}")
    session = requests.Session()
    results = []
    failed = []
    log_lines = [f"{started.isoformat()} start coins={len(coins)} dry_run={dry_run}"]
    for index, coin in enumerate(coins):
        try:
            row = archive_coin(coin, session, dry_run)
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
        "updated": datetime.now(UTC).isoformat(),
        "dry_run": bool(dry_run),
        "coins": {row["coin"]: row for row in results},
        "failed": failed,
    }
    if not dry_run:
        write_manifest(payload)
        append_log(log_lines + [f"done ok={len(results)} failed={len(failed)}"])
    print(f"done ok={len(results)} failed={len(failed)} dir={ARCHIVE_DIR}")
    return 1 if failed else 0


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
    parser.add_argument(
        "--lock-wait",
        type=float,
        default=LOCK_WAIT_SEC,
        help="Seconds to wait if another refresh holds the lock. 0 exits 2 when busy.",
    )
    args = parser.parse_args(argv)
    if args.self_test:
        self_test()
        return 0

    if args.coins.strip():
        coins = [part.strip().upper() for part in args.coins.split(",") if part.strip()]
    else:
        coins = load_coins()
    bad = [coin for coin in coins if not coin.isalnum()]
    if bad:
        print(f"coin is not a plain ticker: {bad[0]!r}")
        return 1

    if args.dry_run:
        return run_archive(coins, dry_run=True)
    try:
        with ArchiveLock(timeout=args.lock_wait):
            return run_archive(coins, dry_run=False)
    except ArchiveBusy as exc:
        print(str(exc))
        return EXIT_BUSY


if __name__ == "__main__":
    sys.exit(main())
