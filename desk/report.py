"""Plain-English briefs for desk review output."""

from __future__ import annotations

import json
import re

_JSON_OBJECT = re.compile(r"\{.*\}", re.DOTALL)


def _pct(value) -> str:
    try:
        return f"{float(value):.2%}"
    except (TypeError, ValueError):
        return "n/a"


def _num(value, digits: int = 2) -> str:
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return "n/a"


def format_brief(review: dict) -> str:
    """Short readable summary: pair, side, decision, key numbers, reasons."""
    tech = review.get("technician") or {}
    committee = review.get("committee") or {}
    pair = tech.get("pair") or review.get("pair") or "?"
    side = str(tech.get("side") or review.get("side") or "?").upper()
    decision = str(committee.get("decision") or review.get("decision") or "?").upper()

    lines = [f"{pair}  {side}"]

    confidence = committee.get("confidence")
    if committee:
        suffix = (
            f" (confidence {confidence:.0%})"
            if isinstance(confidence, (int, float))
            else ""
        )
        lines.append(f"Decision: {decision} by committee{suffix}")
    else:
        stage = review.get("stage")
        if review.get("drop_reason"):
            lines.append(f"Decision: DROPPED at backtest ({review['drop_reason']})")
        elif decision == "?" and tech.get("valid") is False:
            lines.append("Decision: DROPPED by technician")
        else:
            lines.append(f"Decision: {decision} at the {stage or '?'} stage")
        if review.get("error"):
            lines.append(f"Error: {review['error']}")

    backtest = review.get("backtest") or {}
    lines.append("")
    if backtest:
        lines.append(
            "Backtest: "
            f"{backtest.get('trades', 0)} trades, win rate {_pct(backtest.get('win_rate'))}, "
            f"profit factor {_num(backtest.get('profit_factor'))}, "
            f"expectancy {_pct(backtest.get('expectancy'))}, "
            f"max drawdown {_pct(backtest.get('max_drawdown'))}, "
            f"Sharpe {_num(backtest.get('sharpe'))}"
        )
        if backtest.get("bars") and backtest.get("timeframe"):
            window = (
                f"  window: {backtest['bars']} bars at {backtest['timeframe']}"
            )
            if backtest.get("history"):
                window += f" ({backtest['history']})"
            lines.append(window)
        if backtest.get("low_sample"):
            lines.append("  LOW SAMPLE: fewer than 30 trades, treat as unproven.")
    else:
        lines.append("Backtest: not run")

    walk = review.get("walk_forward") or {}
    if walk.get("windows"):
        lines.append(
            f"Walk-forward: {len(walk['windows'])} windows, "
            f"consistency {walk['consistency']:.0%}, "
            f"avg expectancy {_pct(walk['avg_expectancy'])} ({walk.get('verdict', '?')})"
        )
    monte = review.get("monte_carlo") or {}
    if monte.get("iterations"):
        ret = monte.get("total_return") or {}
        dd = monte.get("max_drawdown") or {}
        lines.append(
            f"Monte Carlo: {monte['iterations']} runs, "
            f"P(profit) {monte['prob_positive']:.0%}, "
            f"median return {_pct(ret.get('p50'))}, "
            f"95% drawdown {_pct(dd.get('p95'))} ({monte.get('verdict', '?')})"
        )

    sentiment = review.get("sentiment") or {}
    if sentiment:
        summary = str(sentiment.get("summary") or "").strip()
        lines.append("")
        lines.append(f"Sentiment: score {_num(sentiment.get('score'))} - {summary}".rstrip(" -"))

    reasons = committee.get("reasons") or []
    if reasons:
        lines.append("")
        lines.append("Reasons:")
        lines.extend(f"  - {reason}" for reason in reasons)
    elif tech.get("rationale"):
        lines.append("")
        lines.append(f"Technician: {tech['rationale']}")

    suggested = []
    if committee.get("leverage"):
        suggested.append(f"leverage {float(committee['leverage']):g}x")
    if committee.get("stop_distance"):
        suggested.append(f"stop {_pct(committee['stop_distance'])}")
    if suggested:
        lines.append("")
        lines.append("Suggested: " + ", ".join(suggested))
    if committee.get("size_hint"):
        lines.append(f"  {committee['size_hint']}")
    return "\n".join(lines)


def latest_cycle(entries: list[dict]) -> dict:
    """Rebuild the latest review from journal entries."""
    if not entries:
        return {}
    cycle_id = entries[-1].get("cycle_id")
    review: dict = {"cycle_id": cycle_id, "ts": entries[-1].get("ts")}
    for entry in entries:
        if entry.get("cycle_id") != cycle_id:
            continue
        stage = entry.get("stage")
        payload = entry.get("payload") or {}
        if stage == "technician":
            tech = _parsed(payload)
            if "valid" in tech:
                review["technician"] = tech
            if entry.get("status") == "dropped":
                review["decision"] = "dropped"
                review["stage"] = "technician"
        elif stage == "backtest" and entry.get("status") == "ok":
            review["backtest"] = _parsed(payload)
        elif stage == "backtest" and entry.get("status") == "dropped":
            review["decision"] = "dropped"
            review["stage"] = "backtester"
            review["drop_reason"] = str(payload.get("reason") or "low sample")
            if payload.get("backtest"):
                review["backtest"] = payload["backtest"]
        elif stage == "sentiment":
            review["sentiment"] = _parsed(payload)
        elif stage == "committee":
            review["committee"] = _parsed(payload)
    return review


def cycle_reviews(entries: list[dict], limit: int = 10) -> list[dict]:
    """One reconstructed review per cycle, newest first."""
    by_cycle: dict[str, list[dict]] = {}
    order: list[str] = []
    for entry in entries:
        cycle_id = str(entry.get("cycle_id") or "")
        if not cycle_id:
            continue
        if cycle_id not in by_cycle:
            by_cycle[cycle_id] = []
            order.append(cycle_id)
        by_cycle[cycle_id].append(entry)

    reviews: list[dict] = []
    for cycle_id in reversed(order):
        review = latest_cycle(by_cycle[cycle_id])
        if any(key in review for key in ("technician", "backtest", "sentiment", "committee")):
            reviews.append(review)
        if len(reviews) >= limit:
            break
    return reviews


def _parsed(payload: dict) -> dict:
    output = payload.get("output")
    if isinstance(output, str):
        match = _JSON_OBJECT.search(output)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
    return payload
