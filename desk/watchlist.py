"""Load the desk watchlist from JSON or TXT.

Entries are plain tickers ("ETH") or full pairs ("ETH/USDC:USDC"). Tickers are
expanded to Hyperliquid USDC perpetual pairs.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WATCHLIST = ROOT / "watchlist.json"


def normalize_pair(entry: str) -> str:
    value = entry.strip().upper()
    if not value:
        raise ValueError("empty watchlist entry")
    if "/" in value:
        return value
    return f"{value}/USDC:USDC"


def _entries_from_json(data) -> list[str]:
    if isinstance(data, list):
        return [str(item) for item in data]
    if isinstance(data, dict):
        for key in ("pairs", "coins", "watchlist"):
            value = data.get(key)
            if isinstance(value, list):
                return [str(item) for item in value]
    raise ValueError("watchlist JSON must be a list or an object with pairs/coins/watchlist")


def load_watchlist(path: Path = DEFAULT_WATCHLIST) -> list[str]:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"watchlist not found: {path}")
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        raw = _entries_from_json(json.loads(text))
    else:
        raw = [line.split("#", 1)[0] for line in text.splitlines()]

    pairs: list[str] = []
    seen: set[str] = set()
    for entry in raw:
        if not str(entry).strip():
            continue
        pair = normalize_pair(str(entry))
        if pair in seen:
            continue
        seen.add(pair)
        pairs.append(pair)
    if not pairs:
        raise ValueError(f"watchlist is empty: {path}")
    return pairs
