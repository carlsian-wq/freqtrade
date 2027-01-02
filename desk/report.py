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


def _close_lines(closed: list[dict]) -> list[str]:
    """Compact exit lines: reason, P/L, funding and the rate path."""
    lines: list[str] = []
    for item in closed:
        pair = str(item.get("pair") or "?")
        side = str(item.get("side") or "?").upper()
        head = f"CLOSED {pair} {side}: {item.get('exit_reason') or 'closed'}"
        profit = item.get("profit_abs")
        if isinstance(profit, (int, float)):
            head += f"  P/L {float(profit):+.2f} USDC"
        ratio = item.get("profit_ratio")
        if isinstance(ratio, (int, float)):
            head += f" ({float(ratio):+.2%})"
        funding = item.get("funding_fees")
        if funding:
            head += f"  funding {float(funding):+.2f}"
        lines.append(head)
        open_rate, close_rate = item.get("open_rate"), item.get("close_rate")
        if open_rate and close_rate:
            lines.append(
                f"  {float(open_rate):.6g} -> {float(close_rate):.6g}  "
                f"closed {item.get('close_date') or '?'}"
            )
    return lines


def format_brief(review: dict) -> str:
    """Short readable summary: pair, side, decision, key numbers, reasons."""
    tech = review.get("technician") or {}
    committee = review.get("committee") or {}
    closed = review.get("closed") or []
    if closed and not tech and not committee and not review.get("backtest"):
        return "\n".join(_close_lines(closed))
    pair = review.get("pair") or tech.get("pair") or "?"
    side = str(review.get("side") or tech.get("side") or "?").upper()
    decision = str(committee.get("decision") or review.get("decision") or "?").upper()

    lines = [f"{pair}  {side}"]
    if tech.get("faded"):
        original = str(review.get("faded_from") or "").upper()
        if original and original != side:
            lines.append(f"Faded: technician said {original}, desk trades {side}")
        else:
            lines.append(f"Faded: desk trades {side}")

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
            if review.get("stage") == "pre_entry":
                lines.append(
                    f"Decision: SKIPPED at pre-entry - {review['drop_reason']}"
                )
            else:
                lines.append(f"Decision: DROPPED at backtest ({review['drop_reason']})")
        elif decision == "?" and tech.get("valid") is False:
            lines.append("Decision: DROPPED by technician")
        elif review.get("skip_reason"):
            # No technician yet means the fade has not run, so the headline
            # side is still the scout's candidate. Entry-guard skips happen at
            # pre-entry even when the technician never ran (stale snapshot).
            guard_skip = review.get("skip_status") in {
                "stale_snapshot",
                "entry_zone_invalid",
                "mark_outside_entry_zone",
            }
            where = "pre-entry" if tech or guard_skip else "pre-fade"
            lines.append(f"Decision: SKIPPED at {where} - {review['skip_reason']}")
        elif decision == "?":
            stage_label = stage or review.get("last_stage") or "?"
            lines.append(f"Decision: PENDING at the {stage_label} stage")
        else:
            lines.append(f"Decision: {decision} at the {stage or review.get('last_stage') or '?'} stage")
        if review.get("error"):
            lines.append(f"Error: {review['error']}")

    backtest = review.get("backtest") or {}
    if review.get("stage") == "pre_entry" and not backtest:
        return "\n".join(lines)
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

    risk = review.get("risk") or {}
    executed = review.get("execute") or {}
    decision_payload = risk.get("decision") or {}
    if risk or executed:
        lines.append("")
        if risk.get("reason"):
            lines.append(f"Execution: BLOCKED - {risk['reason']}")
        elif decision_payload.get("approved") is False:
            violations = "; ".join(decision_payload.get("violations") or []) or "risk guard"
            lines.append(f"Execution: RISK REJECTED - {violations}")
        elif executed:
            margin = _num(decision_payload.get("margin"))
            lev = decision_payload.get("leverage")
            detail = f"margin {margin}" + (f", {float(lev):g}x" if lev else "")
            lines.append(f"Execution: SUBMITTED trade {executed.get('trade_id')} ({detail})")
        elif decision_payload.get("approved"):
            lines.append("Execution: approved, not submitted")
    if closed:
        lines.append("")
        lines.extend(_close_lines(closed))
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
        if stage:
            review["last_stage"] = stage
        if stage == "technician":
            tech = _parsed(payload)
            if "valid" in tech:
                review["technician"] = tech
                review["pair"] = tech.get("pair") or entry.get("pair")
            if entry.get("status") == "dropped":
                review["decision"] = "dropped"
                review["stage"] = "technician"
            elif entry.get("status") == "error":
                review["decision"] = "error"
                review["stage"] = "technician"
                review["error"] = str(payload.get("error") or "")[:300]
                if entry.get("pair"):
                    review["pair"] = entry.get("pair")
                if entry.get("side"):
                    review["side"] = entry.get("side")
        elif stage == "fade" and entry.get("status") == "applied":
            # The headline must be the side the desk trades, not the technician's.
            faded = payload.get("faded_setup")
            original = payload.get("original_side")
            if original:
                review["faded_from"] = original
            if isinstance(faded, dict) and faded.get("side"):
                review["technician"] = faded
                review["pair"] = faded.get("pair") or entry.get("pair")
            elif entry.get("side"):
                tech = dict(review.get("technician") or {})
                tech["side"] = entry.get("side")
                tech["faded"] = True
                if entry.get("pair"):
                    tech.setdefault("pair", entry.get("pair"))
                review["technician"] = tech
                review["pair"] = entry.get("pair") or review.get("pair")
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
        elif stage == "risk":
            review["risk"] = {
                "status": entry.get("status"),
                "decision": payload.get("decision") or {},
                "reason": payload.get("reason"),
            }
        elif stage == "execute":
            result = payload.get("result") if isinstance(payload.get("result"), dict) else {}
            review["execute"] = {
                "status": entry.get("status"),
                "trade_id": result.get("trade_id"),
            }
        elif stage == "close":
            review.setdefault("closed", []).append(
                {
                    **(payload or {}),
                    "pair": entry.get("pair") or (payload or {}).get("pair"),
                    "side": entry.get("side") or (payload or {}).get("side"),
                    "exit_reason": entry.get("status"),
                }
            )
        elif stage == "skipped":
            review["decision"] = "skipped"
            review["stage"] = "pre_entry"
            review["skip_status"] = entry.get("status")
            if entry.get("pair"):
                review["pair"] = entry.get("pair")
            if entry.get("side"):
                review["side"] = entry.get("side")
            mark = payload.get("mark")
            zone_mid = payload.get("zone_mid")
            stop = payload.get("stop")
            if entry.get("status") == "mark_through_stop" and mark and zone_mid and stop:
                review["skip_reason"] = (
                    f"mark {float(mark):.6g} already through the stop "
                    f"(zone mid {float(zone_mid):.6g}, stop {float(stop):.2%})"
                )
            else:
                review["skip_reason"] = str(
                    payload.get("reason") or entry.get("status") or "skipped"
                )
        elif stage == "cycle" and entry.get("status") == "error":
            review["decision"] = "error"
            review["stage"] = "cycle"
            review["error"] = str(payload.get("error") or "")[:300]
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
        # An errored technician has no parsed setup, so the card used to
        # vanish. Keep it: the operator still needs to see why that pair stopped.
        if review.get("decision") == "error" or any(
            key in review
            for key in ("technician", "backtest", "sentiment", "committee", "closed", "skip_reason")
        ):
            reviews.append(review)
        if len(reviews) >= limit:
            break
    _attach_orphan_execution(entries, reviews)
    return reviews


def _attach_orphan_execution(entries: list[dict], reviews: list[dict]) -> None:
    """Fold risk and execute rows into the review they belong to.

    ``execute()`` used to mint its own cycle id, so a cooldown block never
    appeared on the agreement card. Rows already on the review's cycle are
    left to ``latest_cycle``.
    """
    owned = {
        str(review.get("cycle_id") or "")
        for review in reviews
        if review.get("risk") or review.get("execute")
    }

    def pair_of(review: dict) -> str:
        tech = review.get("technician") or {}
        return str(tech.get("pair") or review.get("pair") or "")

    for entry in entries:
        if entry.get("stage") not in ("risk", "execute"):
            continue
        if str(entry.get("cycle_id") or "") in owned:
            continue
        pair = str(entry.get("pair") or "")
        stamp = str(entry.get("ts") or "")
        match: dict | None = None
        for review in reviews:
            if pair_of(review) != pair:
                continue
            if stamp and str(review.get("ts") or "") > stamp:
                continue
            match = review
            break
        if match is None:
            continue
        payload = entry.get("payload") or {}
        if entry.get("stage") == "risk":
            match["risk"] = {
                "status": entry.get("status"),
                "decision": payload.get("decision") or {},
                "reason": payload.get("reason"),
            }
        else:
            result = payload.get("result") if isinstance(payload.get("result"), dict) else {}
            match["execute"] = {
                "status": entry.get("status"),
                "trade_id": result.get("trade_id"),
            }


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
