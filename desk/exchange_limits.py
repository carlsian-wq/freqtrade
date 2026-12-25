"""Per-pair exchange maximum leverage from Hyperliquid metadata.

The desk envelope caps leverage at 5x, but Hyperliquid lists some coins at a
lower maximum (for example SUPER at 3x). The brain caps the order plan before
risk sizing and approval so the plan, margin, and journal agree with the
leverage the exchange actually allows.
"""

from __future__ import annotations

import time

import requests

HYPERLIQUID_INFO = "https://api.hyperliquid.xyz/info"
META_TTL_SEC = 3600
META_TIMEOUT_SEC = 15

_meta_cache: dict[str, object] = {"ts": 0.0, "caps": {}}


def coin_from_pair(pair: str) -> str:
    return str(pair or "").split("/")[0].strip().upper()


def parse_meta(payload: object) -> dict[str, float]:
    """Extract {COIN: maxLeverage} from a Hyperliquid meta payload."""
    universe = payload.get("universe") if isinstance(payload, dict) else None
    if not isinstance(universe, list):
        raise ValueError("Hyperliquid meta response missing universe")
    caps: dict[str, float] = {}
    for row in universe:
        if not isinstance(row, dict):
            continue
        coin = str(row.get("name") or "").strip().upper()
        try:
            max_leverage = float(row.get("maxLeverage"))
        except (TypeError, ValueError):
            continue
        if coin and max_leverage > 0:
            caps[coin] = max_leverage
    return caps


def fetch_max_leverage(timeout: float = META_TIMEOUT_SEC) -> dict[str, float]:
    """Fetch current per-coin maximum leverage from Hyperliquid."""
    resp = requests.post(HYPERLIQUID_INFO, json={"type": "meta"}, timeout=timeout)
    resp.raise_for_status()
    return parse_meta(resp.json())


def reset_cache() -> None:
    _meta_cache["ts"] = 0.0
    _meta_cache["caps"] = {}


def exchange_max_leverage(pair: str, *, refresh: bool = False) -> float | None:
    """Maximum exchange leverage for a pair, cached for META_TTL_SEC.

    Returns None when the pair is missing from the metadata or the request
    fails without a cached value. Callers fail closed on None.
    """
    coin = coin_from_pair(pair)
    if not coin:
        return None
    now = time.monotonic()
    cached = _meta_cache.get("caps")
    cached = cached if isinstance(cached, dict) else {}
    fresh = bool(cached) and not refresh and (
        now - float(_meta_cache.get("ts") or 0.0)
    ) < META_TTL_SEC
    if fresh and coin in cached:
        return float(cached[coin])
    try:
        fetched = fetch_max_leverage()
    except Exception:
        return float(cached[coin]) if coin in cached else None
    if not fetched:
        return float(cached[coin]) if coin in cached else None
    _meta_cache["caps"] = fetched
    _meta_cache["ts"] = now
    return fetched.get(coin)
