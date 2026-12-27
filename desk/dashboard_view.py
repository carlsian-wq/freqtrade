"""Pure data shaping for the desk Streamlit dashboard.

Kept out of dashboard.py so the stored-arm and table logic can be unit tested
without launching Streamlit or calling the bot REST API.
"""

from __future__ import annotations

import json
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PACIFIC = ZoneInfo("America/Los_Angeles")
STOP_EVENTS_PATH = ROOT / "user_data" / "desk" / "stop_events.jsonl"

OPEN_COLUMNS = (
    "pair",
    "direction",
    "leverage",
    "stake",
    "entry",
    "current",
    "stop",
    "fee_be_lock",
    "profit USDC",
    "profit %",
    "Stop R",
    "R now",
    "Peak R",
    "Trail armed",
    "liquidation",
    "opened",
)


def pacific(value) -> str:
    if value in (None, ""):
        return ""
    try:
        stamp = pd.Timestamp(value)
    except (TypeError, ValueError):
        return str(value)
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize("UTC")
    return stamp.tz_convert(PACIFIC).strftime("%Y-%m-%d %H:%M %Z")


def signed_cell(value) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return ""
    if number > 0:
        return "color: #16a34a; font-weight: 600"
    if number < 0:
        return "color: #dc2626; font-weight: 600"
    return "color: #9ca3af"


def style_signed(frame: pd.DataFrame):
    if frame is None or frame.empty:
        return frame
    columns = [
        column
        for column in frame.columns
        if "profit" in str(column).lower() or str(column) in ("R now", "Peak R", "Stop R")
    ]
    if not columns:
        return frame
    try:
        return frame.style.map(signed_cell, subset=columns)
    except Exception:
        return frame


def duration(trade: dict) -> str:
    start, end = trade.get("open_date"), trade.get("close_date")
    if not start or not end:
        return ""
    try:
        seconds = (pd.Timestamp(end) - pd.Timestamp(start)).total_seconds()
    except (TypeError, ValueError):
        return ""
    hours, minutes = divmod(int(seconds // 60), 60)
    return f"{hours}h {minutes:02d}m"


def stop_from_tag(tag) -> float | None:
    for part in str(tag or "").split(":"):
        if part.startswith("sl="):
            try:
                value = float(part[3:])
            except ValueError:
                return None
            return value if 0 < value < 0.5 else None
    return None


def r_metrics(trade: dict) -> dict:
    """R multiples from the entry tag's initial risk (stop fallback).

    R now is the live mark, Peak R the best excursion (the trail basis) and
    Stop R where the resting stop sits: 1.0 initial, ~0 breakeven, >1 locked.
    """
    entry = float(trade.get("open_rate") or 0)
    if entry <= 0:
        return {"R now": None, "Peak R": None, "Stop R": None}
    stop_dist = stop_from_tag(trade.get("enter_tag"))
    if stop_dist is None:
        initial = float(trade.get("initial_stop_loss_abs") or trade.get("stop_loss_abs") or 0)
        stop_dist = abs(initial - entry) / entry if initial else 0.0
    risk = entry * stop_dist if stop_dist else 0.0
    if risk <= 0:
        return {"R now": None, "Peak R": None, "Stop R": None}
    short = bool(trade.get("is_short"))
    sign = -1 if short else 1
    current = float(trade.get("current_rate") or entry)
    extreme = float((trade.get("min_rate") if short else trade.get("max_rate")) or entry)
    stop = float(trade.get("stop_loss_abs") or 0)
    stop_r = sign * (stop - entry) / risk if stop else None
    return {
        "R now": round(sign * (current - entry) / risk, 2),
        "Peak R": round(sign * (extreme - entry) / risk, 2),
        "Stop R": round(stop_r, 2) if stop_r is not None else None,
    }


def _trade_id(trade: dict) -> int:
    try:
        return int(trade.get("trade_id") or 0)
    except (TypeError, ValueError):
        return 0


def stop_armed(path: str | Path | None = None) -> dict[int, dict]:
    """Stored stop-management arms per trade, from stop_events.jsonl.

    fee_be_lock is ON once the strategy stored a be_lock (or trail) event, and
    trail is ON after a trail event. Stored readings only: neither is
    recomputed from the live mark, so a price that has not been written by the
    engine cannot flash an arm that then disappears.
    """
    armed: dict[int, dict] = {}
    source = Path(path) if path is not None else STOP_EVENTS_PATH
    try:
        lines = source.read_text(encoding="utf-8").splitlines()
    except OSError:
        return armed
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        try:
            trade_id = int(event.get("trade_id") or 0)
        except (TypeError, ValueError):
            continue
        state = armed.setdefault(trade_id, {"be_lock": False, "trail": False})
        kind = str(event.get("event") or "")
        if kind in ("be_lock", "trail"):
            state["be_lock"] = True
        if kind == "trail":
            state["trail"] = True
    return armed


def open_frame(trades: list[dict], stop_events_path: str | Path | None = None) -> pd.DataFrame:
    armed = stop_armed(stop_events_path)
    rows = []
    for trade in trades or []:
        r = r_metrics(trade)
        trade_id = _trade_id(trade)
        state = armed.get(trade_id, {"be_lock": False, "trail": False})
        # A stored trail event, never freqtrade's is_stop_loss_trailing flag:
        # freqtrade sets that flag for any custom stop change, including the
        # BE lock, so it mislabels a be_lock-only trade as trail-armed.
        trail = state["trail"]
        rows.append(
            {
                "pair": trade.get("pair"),
                "direction": "SHORT" if trade.get("is_short") else "LONG",
                "leverage": trade.get("leverage"),
                "stake": round(float(trade.get("stake_amount") or 0), 2),
                "entry": trade.get("open_rate"),
                "current": trade.get("current_rate"),
                "stop": trade.get("stop_loss_abs"),
                "fee_be_lock": "ON" if state["be_lock"] else "off",
                "profit USDC": round(float(trade.get("profit_abs") or 0), 2),
                "profit %": round(float(trade.get("profit_pct") or 0), 2),
                "Stop R": r["Stop R"],
                "R now": r["R now"],
                "Peak R": r["Peak R"],
                "Trail armed": "ON" if trail else "off",
                "liquidation": trade.get("liquidation_price"),
                "opened": pacific(trade.get("open_date")),
            }
        )
    if not rows:
        return pd.DataFrame(columns=OPEN_COLUMNS)
    frame = pd.DataFrame(rows)
    frame = frame.sort_values("profit USDC", ascending=False, kind="stable")
    return frame.loc[:, list(OPEN_COLUMNS)].reset_index(drop=True)


def closed_frame(trades: list[dict], stop_events_path: str | Path | None = None) -> pd.DataFrame:
    armed = stop_armed(stop_events_path)
    rows = []
    for trade in trades or []:
        state = armed.get(_trade_id(trade), {"be_lock": False, "trail": False})
        reason = trade.get("exit_reason") or ""
        if reason == "trailing_stop_loss" and state["be_lock"] and not state["trail"]:
            reason = "BE lock (trailing_stop_loss)"
        rows.append(
            {
                "id": _trade_id(trade),
                "pair": trade.get("pair"),
                "direction": "SHORT" if trade.get("is_short") else "LONG",
                "leverage": trade.get("leverage"),
                "stake": round(float(trade.get("stake_amount") or 0), 2),
                "entry": trade.get("open_rate"),
                "exit": trade.get("close_rate"),
                "exit reason": reason,
                "profit %": round(float(trade.get("close_profit") or 0) * 100, 2),
                "profit USDC": round(float(trade.get("close_profit_abs") or 0), 2),
                "held": duration(trade),
                "closed": pacific(trade.get("close_date")),
            }
        )
    return pd.DataFrame(rows)
