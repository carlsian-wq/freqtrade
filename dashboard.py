#!/usr/bin/env python3
"""AI perps desk dashboard - port 8510.

Run:
    .\\venv\\Scripts\\streamlit.exe run dashboard.py --server.port 8510

Reads the Freqtrade REST API (running bot) and the desk decision journal.
"""

from __future__ import annotations

from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from desk.config import DeskConfig
from desk.ft_api import FreqtradeAPI
from desk.journal import DecisionJournal
from desk.report import cycle_reviews, format_brief

try:
    from streamlit_autorefresh import st_autorefresh
except ImportError:  # optional
    st_autorefresh = None

ROOT = Path(__file__).resolve().parent
PACIFIC = ZoneInfo("America/Los_Angeles")

st.set_page_config(page_title="AI Perps Desk", page_icon="📈", layout="wide")

st.markdown(
    """
<style>
  html, body, [data-testid="stAppViewContainer"], [data-testid="stMarkdown"] {
    font-size: 14px;
  }
  h1 { font-size: 1.45rem !important; }
  h2, h3 { font-size: 1.15rem !important; }
  [data-testid="stDataFrame"] { font-size: 0.82rem; }
  [data-testid="stMetricValue"] { font-size: 1.4rem !important; }
  .stCaption, [data-testid="stCaptionContainer"] { font-size: 0.78rem; }
</style>
""",
    unsafe_allow_html=True,
)

CONFIG = DeskConfig.from_env()


@st.cache_resource(show_spinner=False)
def _api(url: str, user: str, password: str) -> FreqtradeAPI:
    return FreqtradeAPI(url, user, password)


API = _api(CONFIG.ft_api_url, CONFIG.ft_api_user, CONFIG.ft_api_password)


def _pacific(value) -> str:
    if value in (None, ""):
        return ""
    try:
        stamp = pd.Timestamp(value)
    except (TypeError, ValueError):
        return str(value)
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize("UTC")
    return stamp.tz_convert(PACIFIC).strftime("%Y-%m-%d %H:%M %Z")


def _safe(fn, default):
    try:
        return fn()
    except Exception:
        return default


def _signed_cell(value) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return ""
    if number > 0:
        return "color: #16a34a; font-weight: 600"
    if number < 0:
        return "color: #dc2626; font-weight: 600"
    return "color: #9ca3af"


def _style_signed(frame: pd.DataFrame):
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
        return frame.style.map(_signed_cell, subset=columns)
    except Exception:
        return frame


def _duration(trade: dict) -> str:
    start, end = trade.get("open_date"), trade.get("close_date")
    if not start or not end:
        return ""
    try:
        seconds = (pd.Timestamp(end) - pd.Timestamp(start)).total_seconds()
    except (TypeError, ValueError):
        return ""
    hours, minutes = divmod(int(seconds // 60), 60)
    return f"{hours}h {minutes:02d}m"


def _stop_from_tag(tag) -> float | None:
    for part in str(tag or "").split(":"):
        if part.startswith("sl="):
            try:
                value = float(part[3:])
            except ValueError:
                return None
            return value if 0 < value < 0.5 else None
    return None


def _r_metrics(trade: dict) -> dict:
    """R multiples from the entry tag's initial risk (stop fallback).

    R now is the live mark, Peak R the best excursion (the trail basis) and
    Stop R where the resting stop sits: 1.0 initial, ~0 breakeven, >1 locked.
    """
    entry = float(trade.get("open_rate") or 0)
    if entry <= 0:
        return {"R now": None, "Peak R": None, "Stop R": None}
    stop_dist = _stop_from_tag(trade.get("enter_tag"))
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


def _open_frame(trades: list[dict]) -> pd.DataFrame:
    rows = []
    for trade in trades or []:
        r = _r_metrics(trade)
        rows.append(
            {
                "pair": trade.get("pair"),
                "direction": "SHORT" if trade.get("is_short") else "LONG",
                "leverage": trade.get("leverage"),
                "stake": round(float(trade.get("stake_amount") or 0), 2),
                "entry": trade.get("open_rate"),
                "current": trade.get("current_rate"),
                "stop": trade.get("stop_loss_abs"),
                "Stop R": r["Stop R"],
                "R now": r["R now"],
                "Peak R": r["Peak R"],
                "liquidation": trade.get("liquidation_price"),
                "profit %": round(float(trade.get("profit_pct") or 0), 2),
                "profit USDC": round(float(trade.get("profit_abs") or 0), 2),
                "opened": _pacific(trade.get("open_date")),
            }
        )
    return pd.DataFrame(rows)


def _closed_frame(trades: list[dict]) -> pd.DataFrame:
    rows = []
    for trade in trades or []:
        rows.append(
            {
                "pair": trade.get("pair"),
                "direction": "SHORT" if trade.get("is_short") else "LONG",
                "leverage": trade.get("leverage"),
                "stake": round(float(trade.get("stake_amount") or 0), 2),
                "entry": trade.get("open_rate"),
                "exit": trade.get("close_rate"),
                "exit reason": trade.get("exit_reason") or "",
                "profit %": round(float(trade.get("close_profit") or 0) * 100, 2),
                "profit USDC": round(float(trade.get("close_profit_abs") or 0), 2),
                "held": _duration(trade),
                "closed": _pacific(trade.get("close_date")),
            }
        )
    return pd.DataFrame(rows)


# -- header -----------------------------------------------------------------
st.title("AI Perps Desk")

ping = _safe(API.ping, None)
online = isinstance(ping, dict) and ping.get("status") == "pong"

with st.sidebar:
    st.subheader("Desk")
    st.caption(f"Bot: {CONFIG.ft_api_url}")
    st.caption("Times shown in Pacific")
    auto = st.toggle("Auto-refresh (30s)", value=True)
    closed_limit = st.slider("Closed trades to load", 10, 200, 50, step=10)
    if st.button("Refresh now"):
        st.rerun()

if auto and st_autorefresh is not None:
    st_autorefresh(interval=30_000, key="desk_refresh")

if not online:
    st.warning(
        "Freqtrade is not reachable on "
        + CONFIG.ft_api_url
        + ". Start it with: .\\venv\\Scripts\\freqtrade.exe trade "
        "-c user_data\\config.json --strategy DeskStrategy"
    )

balance = _safe(API.balance, {}) or {}
open_trades = _safe(API.open_trades, []) or []
profit = _safe(API.profit, {}) or {}

equity = FreqtradeAPI.equity(balance) if balance else 0.0
open_profit = sum(float(trade.get("profit_abs") or 0) for trade in open_trades)
closed_profit = float(profit.get("profit_closed_coin") or 0)
winrate = profit.get("winrate")

metric_cols = st.columns(5)
metric_cols[0].metric("Equity", f"{equity:,.2f} USDC")
metric_cols[1].metric("Open positions", f"{len(open_trades)}/{CONFIG.max_positions}")
metric_cols[2].metric("Open P/L", f"{open_profit:,.2f}")
metric_cols[3].metric("Closed P/L", f"{closed_profit:,.2f}")
metric_cols[4].metric(
    "Win rate", f"{float(winrate):.1%}" if isinstance(winrate, (int, float)) else "n/a"
)

tab_open, tab_closed, tab_desk, tab_agents = st.tabs(
    ["Open trades", "Closed trades", "Desk journal", "Agents"]
)

with tab_open:
    if open_trades:
        st.dataframe(_style_signed(_open_frame(open_trades)), width="stretch", hide_index=True)
    else:
        st.info("No open trades.")

with tab_closed:
    payload = _safe(lambda: API.trades(limit=closed_limit), {}) or {}
    closed = payload.get("trades", []) if isinstance(payload, dict) else []
    if closed:
        st.dataframe(_style_signed(_closed_frame(closed)), width="stretch", hide_index=True)
    else:
        st.info("No closed trades yet.")

with tab_desk:
    entries = DecisionJournal(CONFIG.journal_path).read(limit=500)
    reviews = cycle_reviews(entries, limit=8)
    if not reviews:
        st.info("No desk decisions in the journal yet.")
    for review in reviews:
        brief = format_brief(review)
        headline = brief.splitlines()[0] if brief else str(review.get("cycle_id", "?"))
        decision = str((review.get("committee") or {}).get("decision") or "")
        if not decision:
            technician = review.get("technician") or {}
            if review.get("decision") == "dropped" or technician.get("valid") is False:
                decision = "dropped"
            elif review.get("skip_reason"):
                decision = "skipped"
            elif review.get("error"):
                decision = "error"
            else:
                decision = "pending"
        stamp = _pacific(review.get("ts"))
        label = " - ".join(part for part in (stamp, headline, decision.upper()) if part)
        with st.expander(label):
            st.markdown(brief.replace("\n", "  \n"))

with tab_agents:
    journal_entries = DecisionJournal(CONFIG.journal_path).read(limit=500)
    health_entries = [e for e in journal_entries if e.get("stage") == "agent_health"]
    if health_entries:
        latest = health_entries[-1]
        payload = latest.get("payload") or {}
        st.caption(
            f"Last check {_pacific(latest.get('ts'))} - "
            f"{payload.get('checked', 0)} agents, "
            f"swapped {payload.get('swapped') or 'none'}, "
            f"offline {payload.get('offline') or 'none'}"
        )
        rows = [
            {
                "Agent": item.get("agent"),
                "Action": item.get("action"),
                "Current": item.get("current") or "-",
                "Target": item.get("target") or "-",
                "Reason": item.get("reason"),
            }
            for item in payload.get("agents") or []
        ]
        if rows:
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        probes = payload.get("probes") or {}
        if probes:
            st.markdown("**Model probes**")
            st.dataframe(
                pd.DataFrame([{"Model": m, "Result": d} for m, d in probes.items()]),
                width="stretch",
                hide_index=True,
            )
    else:
        st.info(
            "No agent health runs yet - run `python -m desk agent-check --apply` "
            "or wait for a scheduled cycle."
        )

    errors = [
        e
        for e in journal_entries
        if e.get("status") in ("error", "warning") and e.get("stage") != "agent_health"
    ][-10:]
    if errors:
        st.markdown("**Recent agent errors**")
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "When (Pacific)": _pacific(e.get("ts")),
                        "Stage": e.get("stage"),
                        "Pair": e.get("pair") or "-",
                        "Detail": str(
                            (e.get("payload") or {}).get("error")
                            or (e.get("payload") or {}).get("reason")
                            or ""
                        )[:160],
                    }
                    for e in reversed(errors)
                ]
            ),
            width="stretch",
            hide_index=True,
        )
