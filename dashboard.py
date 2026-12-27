#!/usr/bin/env python3
"""AI perps desk dashboard - port 8510.

Run:
    .\\venv\\Scripts\\streamlit.exe run dashboard.py --server.port 8510

Reads the Freqtrade REST API (running bot) and the desk decision journal.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from desk.config import DeskConfig
from desk.dashboard_view import (
    OPEN_COLUMNS,
    closed_frame as _closed_frame,
    open_frame as _open_frame,
    pacific as _pacific,
    style_signed as _style_signed,
)
from desk.ft_api import FreqtradeAPI
from desk.journal import DecisionJournal
from desk.report import cycle_reviews, format_brief

try:
    from streamlit_autorefresh import st_autorefresh
except ImportError:  # optional
    st_autorefresh = None

st.set_page_config(page_title="AI Perps Desk", page_icon="📈", layout="wide")

# Font sizes come from .streamlit/config.toml (theme.baseFontSize = 20).
# Only the dataframe grid keeps a CSS nudge: it renders on a canvas that does
# not always follow the theme's base size.
st.markdown(
    """
<style>
  [data-testid="stDataFrame"] { font-size: 1rem; }
</style>
""",
    unsafe_allow_html=True,
)

CONFIG = DeskConfig.from_env()


@st.cache_resource(show_spinner=False)
def _api(url: str, user: str, password: str) -> FreqtradeAPI:
    return FreqtradeAPI(url, user, password)


API = _api(CONFIG.ft_api_url, CONFIG.ft_api_user, CONFIG.ft_api_password)


def _safe(fn, default):
    try:
        return fn()
    except Exception:
        return default


def _recent_closed(limit: int) -> list[dict]:
    """Newest closed trades, even if this process loaded an older API client.

    FreqtradeAPI.trades grew an order_by_id argument on 2026-12-25. A
    dashboard process started before that still has the old method, which
    only accepts limit and returns the oldest ids. Passing order_by_id
    then raises TypeError. Fetch the wide oldest page and keep the latest
    closes locally so the table does not go blank.
    """
    try:
        payload = API.trades(limit=limit, order_by_id=False) or {}
    except TypeError:
        payload = API.trades() or {}
        rows = payload.get("trades") if isinstance(payload, dict) else None
        if not isinstance(rows, list):
            return []
        rows = sorted(
            rows,
            key=lambda trade: str(trade.get("close_date") or ""),
            reverse=True,
        )
        return rows[:limit]
    except Exception as exc:
        st.error(f"Could not load closed trades: {exc}")
        return []
    rows = payload.get("trades") if isinstance(payload, dict) else None
    return rows if isinstance(rows, list) else []


# -- header -----------------------------------------------------------------
st.title("AI Perps Desk")

ping = _safe(API.ping, None)
online = isinstance(ping, dict) and ping.get("status") == "pong"

with st.sidebar:
    st.subheader("Desk")
    st.caption(f"Bot: {CONFIG.ft_api_url}")
    st.caption("Times shown in Pacific")
    auto = st.toggle("Auto-refresh (30s)", value=True)
    closed_limit = st.slider(
        "Closed trades to load",
        min_value=10,
        max_value=200,
        value=50,
        step=10,
        help="How many of the most recently closed trades to show. Raise it to look further back.",
    )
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
        st.dataframe(
            _style_signed(_open_frame(open_trades)),
            width="stretch",
            hide_index=True,
            column_order=OPEN_COLUMNS,
            alt="Open trades sorted by profit USDC descending",
        )
    else:
        st.info("No open trades.")

with tab_closed:
    # Newest closes. The client default is ascending trade id, so a limit
    # used to return trades 1..N and hide everything past it.
    closed = _recent_closed(int(closed_limit))
    if closed:
        st.dataframe(
            _style_signed(_closed_frame(closed)),
            width="stretch",
            hide_index=True,
            alt="Most recently closed trades, newest first",
        )
    else:
        st.info("No closed trades yet.")

with tab_desk:
    # Recent reads already fall back into archives when the active file is short.
    entries = DecisionJournal(CONFIG.journal_path).read(limit=500)
    reviews = cycle_reviews(entries, limit=8)
    if not reviews:
        st.info("No desk decisions in the journal yet.")
    for review in reviews:
        brief = format_brief(review)
        headline = brief.splitlines()[0] if brief else str(review.get("cycle_id", "?"))
        risk_status = str((review.get("risk") or {}).get("status") or "")
        execute_status = str((review.get("execute") or {}).get("status") or "")
        decision = str((review.get("committee") or {}).get("decision") or "")
        if risk_status in ("blocked", "rejected"):
            decision = risk_status
        elif execute_status == "submitted":
            decision = "submitted"
        elif not decision:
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
