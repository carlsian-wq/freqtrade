"""Deterministic 60s setup trigger feeding a hotlist queue.

The trigger loop watches pairs through the running bot's REST API (no second
Hyperliquid client, no extra /info traffic), detects a range breakout on
expanding volume, and queues the suggestion in
``user_data/desk/hotlist.json``. The next desk cycle reads the queue first and
reviews those pairs with the fade disabled, because a deterministic
suggestion already carries its side.

Disabled by default: the watch loop refuses to run unless
``DESK_TRIGGER_ENABLED`` is 1, and an empty queue changes nothing for a cycle.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOTLIST_PATH = ROOT / "user_data" / "desk" / "hotlist.json"
STATE_PATH = ROOT / "user_data" / "desk" / "trigger_state.json"
ENABLE_ENV = "DESK_TRIGGER_ENABLED"
LOOKBACK_BARS = 20
VOLUME_MULT = 1.5
COOLDOWN_MINUTES = 90
MAX_ENTRIES = 6
TTL_MINUTES = 120


def enabled() -> bool:
    return os.environ.get(ENABLE_ENV, "").strip().lower() in {"1", "true", "yes", "on"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _read_json(path: Path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write_json(path: Path, value) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def load_hotlist(path: Path | None = None, now: datetime | None = None) -> list[dict]:
    """Queued trigger suggestions, newest first, dropping expired ones."""
    path = Path(path) if path else HOTLIST_PATH
    now = now or _now()
    cutoff = now - timedelta(minutes=TTL_MINUTES)
    entries: list[dict] = []
    for item in _read_json(path, []):
        if not isinstance(item, dict) or not item.get("pair"):
            continue
        try:
            fired = datetime.fromisoformat(str(item.get("ts")))
        except ValueError:
            continue
        if fired >= cutoff:
            entries.append(item)
    return entries


def save_hotlist(entries: list[dict], path: Path | None = None) -> None:
    _write_json(Path(path) if path else HOTLIST_PATH, entries[:MAX_ENTRIES])


def drain_hotlist(path: Path | None = None) -> list[dict]:
    """Take the queued suggestions (the cycle calls this once per run)."""
    entries = load_hotlist(path)
    save_hotlist([], path)
    return entries


def rows_from_candles(payload) -> list[dict]:
    """Normalize the bot's /pair_candles reply to row dicts."""
    if not isinstance(payload, dict):
        return []
    columns = payload.get("columns") or []
    data = payload.get("data") or []
    rows: list[dict] = []
    for row in data:
        if isinstance(row, dict):
            rows.append(row)
            continue
        try:
            rows.append(dict(zip(columns, row)))
        except TypeError:
            continue
    return rows


def detect_trigger(rows: list[dict]) -> dict | None:
    """Breakout of the prior N-bar range on expanding volume, with its side."""
    if len(rows) < LOOKBACK_BARS + 1:
        return None
    bars = rows[-(LOOKBACK_BARS + 1):-1]
    last = rows[-1]
    try:
        prior_high = max(float(r["high"]) for r in bars)
        prior_low = min(float(r["low"]) for r in bars)
        close = float(last["close"])
        volume = float(last["volume"])
        avg_volume = sum(float(r["volume"]) for r in bars) / len(bars)
    except (KeyError, TypeError, ValueError):
        return None
    if avg_volume <= 0 or volume < VOLUME_MULT * avg_volume:
        return None
    if close > prior_high:
        return {"side": "long", "trigger": "range_break_up", "level": prior_high}
    if close < prior_low:
        return {"side": "short", "trigger": "range_break_down", "level": prior_low}
    return None


def check_pair(api, pair: str, state: dict, now: datetime | None = None) -> dict | None:
    """One pair: detect a trigger on a new bar, honoring the per-pair cooldown."""
    now = now or _now()
    rows = rows_from_candles(api.candles(pair, timeframe="1h", limit=LOOKBACK_BARS + 5))
    signal = detect_trigger(rows)
    if not signal:
        return None
    stamp = str(rows[-1].get("date") or "")
    prior = state.get(pair) or {}
    if prior.get("bar") == stamp:
        return None  # same candle, already judged
    last_fire = prior.get("fired")
    if last_fire:
        try:
            if now - datetime.fromisoformat(last_fire) < timedelta(minutes=COOLDOWN_MINUTES):
                state[pair] = {**prior, "bar": stamp}
                return None
        except ValueError:
            pass
    state[pair] = {"bar": stamp, "fired": now.isoformat()}
    return {
        "pair": pair,
        "side": signal["side"],
        "trigger": signal["trigger"],
        "level": signal["level"],
        "ts": now.isoformat(),
    }


def watch(
    api,
    pairs: list[str],
    interval: int = 60,
    once: bool = False,
    sleep=time.sleep,
) -> list[dict]:
    """Poll the bot every `interval` seconds and queue triggered setups."""
    if not enabled():
        raise SystemExit(f"trigger loop disabled - set {ENABLE_ENV}=1 to run")
    state = _read_json(STATE_PATH, {})
    fired: list[dict] = []
    while True:
        queued = {str(item.get("pair")) for item in load_hotlist()}
        for pair in pairs:
            if pair in queued:
                continue
            try:
                entry = check_pair(api, pair, state)
            except Exception:
                continue  # a dead endpoint must not stop the loop
            if entry:
                queue = load_hotlist()
                queue.insert(0, entry)
                save_hotlist(queue)
                fired.append(entry)
                queued.add(pair)
                print(
                    f"trigger {entry['pair']} {entry['side']} {entry['trigger']} "
                    f"at {float(entry['level']):.6g}",
                    flush=True,
                )
        _write_json(STATE_PATH, state)
        if once:
            return fired
        sleep(interval)
