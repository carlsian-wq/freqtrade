"""Sequence the desk agents for one trade cycle."""

from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import time
from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .agent_health import AGENTS_DIR, load_preferences, read_model
from .agent_runner import AgentError, AgentRunner
from .backtest import apply_variant
from .config import DeskConfig
from .exchange_limits import exchange_max_leverage
from .ft_api import FreqtradeAPI
from .journal import DecisionJournal, new_cycle_id
from .market import format_snapshot, has_archive, snapshot, snapshot_line
from .news import fetch_headlines
from .risk import OrderPlan, evaluate
from .screen import screen_pairs
from .state import DeskState
from .trigger import drain_hotlist, load_hotlist

ROOT = Path(__file__).resolve().parents[1]
# Only analysis stages retry on another model. Never the executor: a timeout
# after a real submission must not place a second order.
# "scan" is the journal stage for desk-scout. The agent name "scout" is kept
# so an older caller still gets the model chain. Without this, scan ran with
# no -m and OpenCode used the global default model instead of the agent file.
RETRYABLE_STAGES = {"scan", "scout", "technician", "backtest", "sentiment", "committee"}
MIN_RETRY_SECONDS = 45
# A stop closer than this many 1h ATRs is inside normal noise, so the
# "invalidation" would be hit by candle wiggle, not by the setup being wrong.
MIN_STOP_ATR = 0.25
# The first target is what the backtest and the trail measure against, so a
# setup that pays less than this multiple of its risk is not worth a review.
MIN_TARGET_R = 1.0
# Deterministic committee gate: a setup must clear all of these before
# sentiment and committee spend. The committee prompt carries the same floor.
MIN_PROFIT_FACTOR = 1.0
MIN_SHARPE = 0.0
MIN_MONTE_CARLO_PROB_POSITIVE = 0.6
# `desk backtest` always prints the 22 base fields plus basket/walk_forward/
# monte_carlo, and on a typical run with trades also trades_per_pair,
# primary_share and primary (25 keys). The backtester agent must copy the
# object through verbatim; a trimmed reply fails closed as an error instead of
# feeding missing metadata to the report, committee or trade_context.
BACKTEST_ALWAYS_KEYS = (
    "pair",
    "side",
    "timeframe",
    "strategy",
    "trades",
    "win_rate",
    "profit_factor",
    "expectancy",
    "max_drawdown",
    "sharpe",
    "avg_duration_min",
    "profit_total",
    "profit_total_abs",
    "low_sample",
    "strategy_file",
    "history",
    "bars",
    "funding",
    "notes",
    "basket",
    "walk_forward",
    "monte_carlo",
)
BACKTEST_TRADE_KEYS = ("trades_per_pair", "primary_share", "primary")
BACKTEST_REQUIRED_KEYS = BACKTEST_ALWAYS_KEYS + BACKTEST_TRADE_KEYS
BACKTEST_NUMERIC_KEYS = (
    "trades",
    "win_rate",
    "profit_factor",
    "expectancy",
    "max_drawdown",
    "sharpe",
    "avg_duration_min",
    "profit_total",
    "profit_total_abs",
    "bars",
)
BACKTEST_STRING_KEYS = (
    "timeframe",
    "strategy",
    "strategy_file",
    "history",
    "funding",
    "notes",
)
BACKTEST_PRIMARY_KEYS = ("trades", "win_rate", "expectancy")
BACKTEST_WALK_FORWARD_KEYS = (
    "windows",
    "consistency",
    "avg_expectancy",
    "verdict",
)
BACKTEST_MONTE_CARLO_FULL_KEYS = (
    "seed",
    "prob_positive",
    "prob_ruin",
    "ruin_drawdown",
    "total_return",
    "max_drawdown",
)
# A cycle can take half an hour; a lock older than this is from a crashed run.
CYCLE_LOCK_STALE_SEC = 90 * 60


class Orchestrator:
    def __init__(
        self,
        config: DeskConfig,
        journal: DecisionJournal,
        runner: AgentRunner,
        api: FreqtradeAPI | None = None,
    ):
        self.config = config
        self.journal = journal
        self.runner = runner
        self.api = api

    # -- helpers ---------------------------------------------------------
    def _agent(
        self,
        agent: str,
        prompt: str,
        *,
        cycle_id: str,
        stage: str,
        pair: str | None = None,
        side: str | None = None,
    ) -> str:
        """Run an agent, retrying analysis stages on the next roster model.

        The executor is never retried: a timeout after a real submission must
        not place a second order.
        """
        chain = self._model_chain(agent) if stage in RETRYABLE_STAGES else []
        max_attempts = min(self.config.agent_max_attempts, len(chain)) if chain else 1
        deadline = time.monotonic() + self.config.agent_attempt_timeout_sec * max_attempts
        errors: list[str] = []
        text: str | None = None
        used_model = chain[0] if chain else None
        attempts = 0
        started = time.monotonic()
        label = " ".join(part for part in (stage, pair, side) if part)
        title = f"desk {label}"
        for index in range(max_attempts):
            model = chain[index] if chain else None
            timeout: int | None = None
            if max_attempts > 1:
                remaining = deadline - time.monotonic()
                if index and remaining < MIN_RETRY_SECONDS:
                    break
                timeout = max(MIN_RETRY_SECONDS, int(min(self.config.agent_attempt_timeout_sec, remaining)))
            attempts += 1
            print(
                f"[desk] {label} -> {agent} via {model or 'agent default'} (attempt {attempts})",
                file=sys.stderr,
                flush=True,
            )
            try:
                text = self.runner.run(agent, prompt, model=model, timeout=timeout, title=title)
                used_model = model
                break
            except AgentError as exc:
                errors.append(f"{model}: {exc}")
                print(
                    f"[desk] {label} failed on {model or 'default'}: {str(exc)[:200]}",
                    file=sys.stderr,
                    flush=True,
                )
        if text is None:
            raise AgentError("; ".join(errors)[-800:] or f"{agent} failed")
        print(
            f"[desk] {label} ok in {time.monotonic() - started:.0f}s",
            file=sys.stderr,
            flush=True,
        )
        self.journal.append(
            cycle_id=cycle_id,
            stage=stage,
            status="ok",
            pair=pair,
            side=side,
            payload={
                "agent": agent,
                "model": used_model,
                "attempts": attempts,
                "output": text,
            },
        )
        return text

    def _model_chain(self, agent: str) -> list[str]:
        """Current model first, then the roster fallbacks in preference order."""
        try:
            current = read_model(AGENTS_DIR / f"{agent}.md")
        except OSError:
            current = None
        chain = [current] if current else []
        return chain + [m for m in load_preferences().get(agent, []) if m not in chain]

    @staticmethod
    def _decode_json_objects(text: str, required: str | None = None) -> dict:
        decoder = json.JSONDecoder()
        last_error: str | None = None
        for index, char in enumerate(text):
            if char != "{":
                continue
            try:
                value, _ = decoder.raw_decode(text, index)
            except json.JSONDecodeError as exc:
                last_error = str(exc)
                continue
            if isinstance(value, dict) and (required is None or required in value):
                return value
        detail = f" ({last_error})" if last_error else ""
        raise ValueError(f"agent output has no valid JSON object{detail}: {text[:200]}")

    @classmethod
    def _repair_json_text(cls, text: str) -> str:
        """Fix the common structural slips seen from the small desk models.

        Observed scout failures: a missing comma between two fields
        (`"thesis": "..." "invalidation":`) and a missing closing brace before
        the next array object (`..., {"pair":`). Observed technician failure:
        an unquoted rationale string. Only applied after a strict parse fails,
        and the repaired text must still decode to a dict.
        """
        repaired = re.sub(
            r'("(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false|null)'
            r'\s*(?="[A-Za-z_][A-Za-z0-9_-]*"\s*:)',
            r'\1, ',
            text,
        )
        repaired = re.sub(
            r'([^,{}\[\]:\s])\s*,\s*(?=\{\s*"[A-Za-z_][A-Za-z0-9_-]*"\s*:)',
            r'\1}, ',
            repaired,
        )
        repaired = re.sub(r',\s*([}\]])', r'\1', repaired)
        return cls._quote_bare_json_values(repaired)

    # A key whose value does not start like JSON (quote, bracket, number,
    # true/false/null). The 2026-12-28 ONDO short died this way: every field
    # was valid except `"rationale": Regime is trend_down ...`.
    _BARE_JSON_VALUE = re.compile(
        # Whitespace after the colon must not be given back: a following
        # quote or number would otherwise look like a bare value.
        r'("(?:[^"\\]|\\.)*"\s*:)'
        r'(?=\s*(?![{\["]|-?\d|true\b|false\b|null\b)\S)'
    )
    _BARE_VALUE_NEXT_KEY = re.compile(
        r',\s*"[A-Za-z_][A-Za-z0-9_-]*"\s*:'
    )

    @classmethod
    def _quote_bare_json_values(cls, text: str) -> str:
        """Wrap an unquoted string value in JSON quotes.

        The value runs until the next `"key":` or the closing brace. Internal
        quotes and backslashes are escaped. A repair that still is not an
        object is rejected by the caller.
        """
        parts: list[str] = []
        cursor = 0
        for match in cls._BARE_JSON_VALUE.finditer(text):
            start = match.end()
            if start < cursor:
                continue
            rest = text[start:]
            ends = []
            nxt = cls._BARE_VALUE_NEXT_KEY.search(rest)
            brace = rest.find("}")
            if nxt is not None:
                ends.append(nxt.start())
            if brace >= 0:
                ends.append(brace)
            if not ends:
                continue
            end = min(ends)
            raw = rest[:end].strip()
            if not raw:
                continue
            parts.append(text[cursor:start])
            parts.append(json.dumps(raw))
            cursor = start + end
        parts.append(text[cursor:])
        return "".join(parts)

    @classmethod
    def parse_json(cls, text: str, required: str | None = None) -> dict:
        """First valid JSON object anywhere in the text.

        Models wrap the contract in prose and sometimes emit a broken object
        before the real one, so scan each "{" for a decodable object instead of
        taking the first-to-last brace span. With `required`, keep scanning
        until an object carries that key (a fragment must not win over the
        real contract). If strict decoding finds nothing, retry once on the
        deterministically repaired text.
        """
        try:
            return cls._decode_json_objects(text, required)
        except ValueError as exc:
            repaired = cls._repair_json_text(text)
            if repaired != text:
                try:
                    return cls._decode_json_objects(repaired, required)
                except ValueError:
                    pass
            raise exc

    @staticmethod
    def _metric_number(value) -> float | None:
        if value is None or isinstance(value, bool):
            return None
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        if math.isnan(number):
            return None
        return number

    @staticmethod
    def _nested_metric(value) -> dict | None:
        if isinstance(value, dict):
            return value
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
            except ValueError:
                return None
            if isinstance(parsed, dict):
                return parsed
        return None

    @classmethod
    def backtest_drop_reason(cls, backtest: dict) -> str | None:
        """Hard floor before sentiment/committee: PF >= 1, Sharpe > 0, MC/WF."""
        reasons: list[str] = []
        profit_factor = cls._metric_number(backtest.get("profit_factor"))
        if profit_factor is None:
            reasons.append("profit_factor missing")
        elif profit_factor < MIN_PROFIT_FACTOR:
            reasons.append(
                f"profit factor {profit_factor:.3f} is below {MIN_PROFIT_FACTOR:g}"
            )
        sharpe = cls._metric_number(backtest.get("sharpe"))
        if sharpe is None:
            reasons.append("sharpe missing")
        elif sharpe <= MIN_SHARPE:
            reasons.append(f"Sharpe {sharpe:.2f} is not positive")
        walk_forward = cls._nested_metric(backtest.get("walk_forward"))
        if walk_forward is not None:
            verdict = str(walk_forward.get("verdict") or "").strip().lower()
            if verdict == "fragile":
                reasons.append("walk-forward verdict is fragile")
        monte_carlo = cls._nested_metric(backtest.get("monte_carlo"))
        if monte_carlo is not None:
            prob = cls._metric_number(monte_carlo.get("prob_positive"))
            if prob is not None and prob < MIN_MONTE_CARLO_PROB_POSITIVE:
                reasons.append(
                    f"Monte Carlo P(profit) {prob:.0%} is below "
                    f"{MIN_MONTE_CARLO_PROB_POSITIVE:.0%}"
                )
            elif str(monte_carlo.get("verdict") or "").strip().lower() == "fragile":
                reasons.append("Monte Carlo verdict is fragile")
        return "; ".join(reasons) if reasons else None

    @classmethod
    def backtest_contract_problem(
        cls, backtest: dict, *, pair: str, side: str
    ) -> str | None:
        """Reject a backtester reply that dropped fields or changed identity."""
        trades = cls._metric_number(backtest.get("trades"))
        if trades is not None and trades > 0:
            required = list(BACKTEST_REQUIRED_KEYS)
        else:
            # Zero-trade runs may omit the per-pair fields; copy what printed.
            required = [key for key in BACKTEST_REQUIRED_KEYS if key not in BACKTEST_TRADE_KEYS]
        missing = [key for key in required if key not in backtest]
        if missing:
            return "backtest output missing fields: " + ", ".join(missing)
        for key in ("pair", "side"):
            value = backtest.get(key)
            if not isinstance(value, str) or not value.strip():
                return f"backtest field {key!r} is not a non-empty string"
        if str(backtest.get("pair")).upper() != pair.upper():
            return f"backtest pair {backtest.get('pair')!r} does not match {pair!r}"
        if str(backtest.get("side")).lower() != side.lower():
            return f"backtest side {backtest.get('side')!r} does not match {side!r}"
        for key in BACKTEST_STRING_KEYS:
            value = backtest.get(key)
            if not isinstance(value, str) or not value.strip():
                return f"backtest field {key!r} is not a non-empty string"
        for key in BACKTEST_NUMERIC_KEYS:
            if cls._metric_number(backtest.get(key)) is None:
                return f"backtest field {key!r} is not a number"
        if "primary_share" in backtest and cls._metric_number(
            backtest.get("primary_share")
        ) is None:
            return "backtest field 'primary_share' is not a number"
        if not isinstance(backtest.get("low_sample"), bool):
            return "backtest field 'low_sample' is not a boolean"

        basket = backtest.get("basket")
        if (
            not isinstance(basket, list)
            or not basket
            or any(not isinstance(item, str) or not item.strip() for item in basket)
        ):
            return "backtest field 'basket' is not a non-empty list of strings"
        if pair.upper() not in [item.upper() for item in basket]:
            return f"backtest basket does not include {pair}"

        if "trades_per_pair" in backtest:
            trades_per_pair = backtest.get("trades_per_pair")
            if not isinstance(trades_per_pair, dict):
                return "backtest field 'trades_per_pair' is not an object"
            for key, value in trades_per_pair.items():
                if not isinstance(key, str) or not key.strip():
                    return "backtest trades_per_pair has an invalid pair key"
                count = cls._metric_number(value)
                if count is None or count < 0 or not float(count).is_integer():
                    return f"backtest trades_per_pair[{key!r}] is not a non-negative count"

        if "primary" in backtest:
            primary = backtest.get("primary")
            if not isinstance(primary, dict):
                return "backtest field 'primary' is not an object"
            missing_primary = [key for key in BACKTEST_PRIMARY_KEYS if key not in primary]
            if missing_primary:
                return "backtest primary missing fields: " + ", ".join(missing_primary)
            for key in BACKTEST_PRIMARY_KEYS:
                if cls._metric_number(primary.get(key)) is None:
                    return f"backtest primary field {key!r} is not a number"

        walk_forward = backtest.get("walk_forward")
        if not isinstance(walk_forward, dict):
            return "backtest field 'walk_forward' is not an object"
        missing_walk = [
            key for key in BACKTEST_WALK_FORWARD_KEYS if key not in walk_forward
        ]
        if missing_walk:
            return "backtest walk_forward missing fields: " + ", ".join(missing_walk)
        windows = walk_forward.get("windows")
        if not isinstance(windows, list):
            return "backtest walk_forward 'windows' is not a list"
        for key in ("consistency", "avg_expectancy"):
            if cls._metric_number(walk_forward.get(key)) is None:
                return f"backtest walk_forward field {key!r} is not a number"
        if not isinstance(walk_forward.get("verdict"), str) or not walk_forward["verdict"].strip():
            return "backtest walk_forward 'verdict' is not a non-empty string"
        for index, row in enumerate(windows):
            if not isinstance(row, dict):
                return f"backtest walk_forward window {index} is not an object"
            missing_row = [
                key
                for key in ("window", "trades", "expectancy", "win_rate", "profit_factor")
                if key not in row
            ]
            if missing_row:
                return (
                    f"backtest walk_forward window {index} missing fields: "
                    + ", ".join(missing_row)
                )
            for key in ("window", "trades", "expectancy", "win_rate"):
                if cls._metric_number(row.get(key)) is None:
                    return f"backtest walk_forward window {index} field {key!r} is not a number"
            profit_factor = row.get("profit_factor")
            if profit_factor is not None and cls._metric_number(profit_factor) is None:
                return f"backtest walk_forward window {index} profit_factor is not a number"

        monte_carlo = backtest.get("monte_carlo")
        if not isinstance(monte_carlo, dict):
            return "backtest field 'monte_carlo' is not an object"
        for key in ("iterations", "verdict"):
            if key not in monte_carlo:
                return f"backtest monte_carlo missing field: {key}"
        iterations = cls._metric_number(monte_carlo.get("iterations"))
        if iterations is None or iterations < 0:
            return "backtest monte_carlo 'iterations' is not a non-negative number"
        if not isinstance(monte_carlo.get("verdict"), str) or not monte_carlo["verdict"].strip():
            return "backtest monte_carlo 'verdict' is not a non-empty string"
        if iterations > 0:
            missing_mc = [
                key for key in BACKTEST_MONTE_CARLO_FULL_KEYS if key not in monte_carlo
            ]
            if missing_mc:
                return "backtest monte_carlo missing fields: " + ", ".join(missing_mc)
            for key in ("seed", "prob_positive", "prob_ruin", "ruin_drawdown"):
                if cls._metric_number(monte_carlo.get(key)) is None:
                    return f"backtest monte_carlo field {key!r} is not a number"
            for block, keys in (
                ("total_return", ("p05", "p50", "p95")),
                ("max_drawdown", ("p50", "p95")),
            ):
                nested = monte_carlo.get(block)
                if not isinstance(nested, dict) or any(key not in nested for key in keys):
                    return f"backtest monte_carlo {block} missing fields"
                for key in keys:
                    if cls._metric_number(nested.get(key)) is None:
                        return f"backtest monte_carlo {block} field {key!r} is not a number"
        return None

    def _json_agent(
        self,
        agent: str,
        prompt: str,
        *,
        cycle_id: str,
        stage: str,
        pair: str | None = None,
        side: str | None = None,
        required: str | None = None,
    ) -> dict | None:
        """Run an agent and parse JSON. None means the stage failed (fail closed)."""
        try:
            return self.parse_json(
                self._agent(agent, prompt, cycle_id=cycle_id, stage=stage, pair=pair, side=side),
                required=required,
            )
        except (AgentError, ValueError) as exc:
            self.journal.append(
                cycle_id=cycle_id, stage=stage, status="error",
                pair=pair, side=side, payload={"agent": agent, "error": str(exc)},
            )
            return None

    def account_state(self) -> tuple[float, int, float]:
        if self.api is None:
            return 0.0, 0, 0.0
        try:
            balance = self.api.balance()
            trades = self.api.open_trades()
        except Exception:
            return 0.0, 0, 0.0
        return FreqtradeAPI.equity(balance), len(trades), FreqtradeAPI.open_margin(trades)

    def account_trades(self) -> list[dict]:
        if self.api is None:
            return []
        try:
            return self.api.open_trades()
        except Exception:
            return []

    def _held_trade(self, pair: str) -> dict | None:
        """The open trade for this pair, if any.

        Freqtrade merges a second forceenter into the existing trade, which
        rewrites the average and can loosen a stop that was already tighter.
        """
        for trade in self.account_trades():
            if str(trade.get("pair") or "") != pair:
                continue
            if trade.get("is_open") is False:
                continue
            return trade
        return None

    @staticmethod
    def _already_open_reason(pair: str, trade: dict) -> str:
        side = "short" if trade.get("is_short") else "long"
        trade_id = trade.get("trade_id") or trade.get("id") or "?"
        return f"already open: {pair} {side} trade {trade_id}"

    def snapshot_problem(self, snap: dict | None) -> tuple[str | None, float | None]:
        """Return (reason, archive_age_min); None reason means a usable snapshot."""
        if not isinstance(snap, dict) or not snap:
            return "snapshot unavailable (fail closed)", None
        if snap.get("error"):
            return f"snapshot unavailable: {snap.get('error')}", None
        age = self._metric_number(snap.get("age_min"))
        if age is None or not math.isfinite(age):
            return "snapshot archive age missing (fail closed)", None
        mark = self._metric_number(snap.get("last"))
        if mark is None or not math.isfinite(mark) or mark <= 0:
            return "snapshot mark missing (fail closed)", age
        limit = float(self.config.max_snapshot_age_min)
        if age > limit:
            return (
                f"snapshot stale: archive_age {age:.1f}m exceeds "
                f"{limit:g}m limit (refresh the 1m archive)"
            ), age
        return None, age

    def _fresh_snapshot(
        self, pair: str, cycle_id: str
    ) -> tuple[dict, str | None, float | None]:
        """Read a fresh snapshot, refreshing this coin once when stale/unavailable."""
        snap = snapshot(pair)
        problem, age = self.snapshot_problem(snap)
        if problem:
            try:
                self.refresh_archive([pair], cycle_id)
            except Exception:
                pass
            snap = snapshot(pair)
            problem, age = self.snapshot_problem(snap)
        return snap if isinstance(snap, dict) else {}, problem, age

    @staticmethod
    def _entry_zone_values(raw_zone) -> tuple[list[float], bool]:
        try:
            values = [float(value) for value in (raw_zone or [])]
        except (TypeError, ValueError):
            return [], False
        valid = (
            len(values) == 2
            and all(math.isfinite(value) for value in values)
            and values[0] > 0
            and values[1] >= values[0]
        )
        return values, valid

    @staticmethod
    def _zone_drift(mark: float, zone_low: float, zone_high: float) -> tuple[float, str]:
        if mark < zone_low:
            return (zone_low - mark) / zone_low, "below"
        if mark > zone_high:
            return (mark - zone_high) / zone_high, "above"
        return 0.0, "inside"

    @staticmethod
    def _target_r(
        side: str, reference: float, stop_probe: float, target: float
    ) -> tuple[float, float, float]:
        risk_price = stop_probe * reference
        reward_price = (
            (reference - target) if side == "short" else (target - reference)
        )
        target_r = reward_price / risk_price if risk_price else 0.0
        return target_r, reward_price, risk_price

    def _live_entry_check(
        self,
        cycle_id: str,
        pair: str,
        side: str,
        stop_distance: float,
        entry_zone=None,
        targets=None,
    ) -> tuple[str | None, str | None, dict]:
        """Fresh-snapshot guard immediately before forceenter.

        Returns (status, reason, details). status is None when the order may be
        sent; details then carries the live market fields for trade_context. A
        stale/missing snapshot triggers one per-coin refresh before rejecting.
        """
        snap, problem, age = self._fresh_snapshot(pair, cycle_id)
        mark = self._metric_number(snap.get("last")) if isinstance(snap, dict) else None
        if problem:
            return (
                "stale_snapshot",
                problem,
                {
                    "check": "before_execute",
                    "archive_age_min": age,
                    "max_snapshot_age_min": self.config.max_snapshot_age_min,
                    "mark": mark,
                },
            )
        age_min = float(age) if age is not None else 0.0
        if mark is None or not math.isfinite(mark) or mark <= 0:
            return (
                "stale_snapshot",
                "snapshot mark missing (fail closed)",
                {
                    "check": "before_execute",
                    "archive_age_min": round(age_min, 1),
                    "mark": mark,
                },
            )
        if entry_zone is None:
            return None, None, {"mark": mark, "archive_age_min": round(age_min, 1)}
        zone_values, zone_valid = self._entry_zone_values(entry_zone)
        zone = (zone_values + [0.0, 0.0])[:2]
        zone_low, zone_high = zone
        if not zone_valid:
            reason = f"entry zone missing or invalid: {entry_zone!r}"
            return (
                "entry_zone_invalid",
                reason,
                {
                    "check": "before_execute",
                    "entry_zone": entry_zone,
                    "mark": mark,
                    "archive_age_min": round(age_min, 1),
                },
            )
        drift, drift_direction = self._zone_drift(mark, zone_low, zone_high)
        tolerance = float(self.config.max_entry_zone_drift)
        if drift > tolerance:
            reason = (
                f"mark {mark:.6g} is {drift:.2%} {drift_direction} the entry zone "
                f"[{zone_low:.6g}, {zone_high:.6g}] (max drift {tolerance:.2%}) "
                "before execute"
            )
            return (
                "mark_outside_entry_zone",
                reason,
                {
                    "check": "before_execute",
                    "mark": mark,
                    "entry_zone": [zone_low, zone_high],
                    "zone_low": zone_low,
                    "zone_high": zone_high,
                    "drift": round(drift, 6),
                    "drift_direction": drift_direction,
                    "max_entry_zone_drift": tolerance,
                    "archive_age_min": round(age_min, 1),
                },
            )
        target_values: list[float] = []
        try:
            raw_targets = list(targets or [])
        except TypeError:
            raw_targets = []
        for value in raw_targets:
            try:
                number = float(value)
            except (TypeError, ValueError):
                continue
            if number > 0 and math.isfinite(number):
                target_values.append(number)
        stop_probe = float(stop_distance or 0.0)
        if stop_probe > 0 and target_values:
            target_r, reward_price, risk_price = self._target_r(
                side, mark, stop_probe, target_values[0]
            )
            if target_r < MIN_TARGET_R:
                reason = (
                    f"first target {target_values[0]:.6g} is {target_r:.2f}R from "
                    f"live mark {mark:.6g} (reward {reward_price:.6g} vs risk "
                    f"{risk_price:.6g}), below {MIN_TARGET_R:g}R before execute"
                )
                return (
                    "target_too_close",
                    reason,
                    {
                        "check": "before_execute",
                        "target": target_values[0],
                        "target_r": round(target_r, 4),
                        "reward_price": reward_price,
                        "risk_price": risk_price,
                        "stop_distance": stop_probe,
                        "mark": mark,
                        "entry_zone": [zone_low, zone_high],
                        "archive_age_min": round(age_min, 1),
                    },
                )
        return None, None, {
            "mark": mark,
            "archive_age_min": round(age_min, 1),
            "entry_zone": [zone_low, zone_high],
            "zone_drift": round(drift, 6),
        }

    def _stale_snapshot_skip(
        self,
        cycle_id: str,
        pair: str,
        side: str,
        snap: dict,
        problem: str,
        age: float | None,
        check: str,
    ) -> dict:
        mark = self._metric_number(snap.get("last")) if isinstance(snap, dict) else None
        self.journal.append(
            cycle_id=cycle_id, stage="skipped", status="stale_snapshot",
            pair=pair, side=side,
            payload={
                "reason": problem,
                "check": check,
                "archive_age_min": age,
                "max_snapshot_age_min": self.config.max_snapshot_age_min,
                "mark": mark,
            },
        )
        return {
            "cycle_id": cycle_id, "decision": "veto", "stage": "pre_entry",
            "pair": pair, "side": side,
            "drop_reason": problem,
            "market": {"mark": mark, "archive_age_min": age},
        }

    @staticmethod
    def side_counts(trades: list[dict]) -> tuple[int, int]:
        """Open positions as (long, short); correlated stacking is capped per side."""
        longs = sum(1 for trade in trades if not trade.get("is_short"))
        return longs, len(trades) - longs

    def envelope_text(self) -> str:
        return (
            f"max {self.config.max_leverage:g}x leverage (capped at each pair's exchange max), "
            f"max {self.config.max_equity_fraction:.0%} of equity as total margin, "
            f"max {self.config.max_positions} open positions, "
            f"max {self.config.max_risk_per_trade:.1%} equity risk per trade"
        )

    # -- pipeline --------------------------------------------------------
    def scan(self, pairs: list[str], cycle_id: str | None = None, limit: int = 6) -> dict:
        cycle_id = cycle_id or new_cycle_id()
        available = [pair for pair in pairs if has_archive(pair)]
        skipped = [pair for pair in pairs if pair not in available]
        if not available:
            raise ValueError(
                "no archived candles for the requested pairs; run scripts\\hl_1m_archive.py first"
            )
        screened = screen_pairs(available)
        # Cap before prompting: the scout must annotate a short list, not all
        # 38 screened pairs - its JSON gets truncated past a few thousand chars.
        candidates = screened["candidates"][:limit]
        # Event-driven suggestions come first: the trigger loop already picked
        # the side, and these pairs may not pass the deterministic screen.
        hot = [
            {
                "pair": str(item.get("pair")),
                "side": str(item.get("side") or ""),
                "score": 1.0,
                "thesis": f"trigger {item.get('trigger')} at {item.get('level')}",
                "invalidation": "",
                "trigger": item,
            }
            for item in load_hotlist()
            if item.get("pair")
        ]
        if hot:
            hot_pairs = {item["pair"] for item in hot}
            candidates = hot + [c for c in candidates if c.get("pair") not in hot_pairs]
        if candidates:
            context = "\n".join(snapshot_line(item["pair"]) for item in candidates)
            prompt = (
                f"Desk risk envelope: {self.envelope_text()}.\n"
                f"Pre-screened shortlist ({len(candidates)} pairs): "
                f"{', '.join(item['pair'] for item in candidates)}.\n\n"
                f"Market snapshots (24h):\n{context}\n\n"
                "The candidate set is fixed by the desk screen: do not add or remove "
                "pairs. For each shortlisted pair write thesis and invalidation using "
                "your JSON contract."
            )
            data = self._json_agent(
                "desk-scout", prompt, cycle_id=cycle_id, stage="scan",
                required="candidates",
            ) or {}
            annotations = {
                str(item.get("pair")): item
                for item in data.get("candidates", [])
                if isinstance(item, dict)
            }
            candidates = [
                {
                    **item,
                    "thesis": str(
                        (annotations.get(item["pair"]) or {}).get("thesis") or item["thesis"]
                    ),
                    "invalidation": str(
                        (annotations.get(item["pair"]) or {}).get("invalidation")
                        or item["invalidation"]
                    ),
                }
                for item in candidates
            ]
        return {
            "cycle_id": cycle_id,
            "scanned": available,
            "skipped": skipped,
            "candidates": candidates,
            "passed": screened["passed"],
        }

    def review(
        self,
        pair: str,
        side: str,
        cycle_id: str | None = None,
        fade: bool | None = None,
    ) -> dict:
        """Technician -> guards -> backtest -> sentiment -> committee.

        `fade` overrides the configured fade for this review: a deterministic
        trigger suggestion already carries its side and must not be mirrored.
        """
        cycle_id = cycle_id or new_cycle_id()
        held = self._held_trade(pair)
        if held is not None:
            reason = self._already_open_reason(pair, held)
            self.journal.append(
                cycle_id=cycle_id, stage="skipped", status="already_open",
                pair=pair, side=side,
                payload={"reason": reason, "trade_id": held.get("trade_id") or held.get("id")},
            )
            return {
                "cycle_id": cycle_id, "decision": "veto", "stage": "pre_entry",
                "pair": pair, "side": side, "drop_reason": reason,
            }
        snap, problem, age = self._fresh_snapshot(pair, cycle_id)
        if problem:
            return self._stale_snapshot_skip(
                cycle_id, pair, side, snap, problem, age, "before_technician"
            )
        market = format_snapshot(snap)

        tech_prompt = (
            f"Candidate: {pair} {side}.\n"
            f"Desk risk envelope: {self.envelope_text()}.\n\n"
            f"Market snapshot:\n{market}\n\n"
            "Validate the setup and return your JSON contract."
        )
        tech = self._json_agent(
            "desk-technician", tech_prompt, cycle_id=cycle_id, stage="technician",
            pair=pair, side=side,
        )
        if tech is None:
            return {
                "cycle_id": cycle_id, "decision": "veto", "stage": "technician",
                "pair": pair, "side": side, "error": "technician failed",
            }
        if not tech.get("valid"):
            self.journal.append(
                cycle_id=cycle_id, stage="technician", status="dropped",
                pair=pair, side=side, payload=tech,
            )
            return {
                "cycle_id": cycle_id, "decision": "veto", "stage": "technician",
                "pair": pair, "side": side, "technician": tech,
            }

        use_fade = self.config.fade_setups if fade is None else fade
        faded_note = ""
        if use_fade:
            original_side = tech.get("side")
            tech = apply_variant(tech, fade=True)
            tech["faded"] = True
            side = str(tech.get("side") or side)
            faded_note = (
                f"Note: this setup is FADED (technician said {original_side}, desk "
                f"trades {side}, target mirrored). Continuation reads from the "
                "technician have been consistently anti-predictive, so weigh the "
                "evidence on the faded side.\n"
            )
            self.journal.append(
                cycle_id=cycle_id, stage="fade", status="applied",
                pair=pair, side=side,
                payload={"original_side": original_side, "faded_setup": tech},
            )

        # Directional slot pre-check: the risk guard would reject a same-side
        # entry once that side's slots are full, so drop it here instead of
        # spending backtest, sentiment and committee calls on it. Runs after
        # the fade so it counts the side actually being traded.
        envelope = self.config.envelope()
        open_long, open_short = self.side_counts(self.account_trades())
        per_side = open_long if side == "long" else open_short
        if envelope.max_positions_per_side > 0 and per_side >= envelope.max_positions_per_side:
            reason = f"{side} slots full ({per_side}/{envelope.max_positions_per_side})"
            self.journal.append(
                cycle_id=cycle_id, stage="skipped", status="side_slots_full",
                pair=pair, side=side,
                payload={
                    "reason": reason,
                    "open_long": open_long,
                    "open_short": open_short,
                },
            )
            return {
                "cycle_id": cycle_id, "decision": "veto", "stage": "pre_entry",
                "pair": pair, "side": side, "technician": tech,
                "drop_reason": reason,
            }

        snap, problem, age = self._fresh_snapshot(pair, cycle_id)
        if problem:
            skip = self._stale_snapshot_skip(
                cycle_id, pair, side, snap, problem, age, "after_technician"
            )
            skip["technician"] = tech
            return skip
        mark = float(self._metric_number(snap.get("last")) or 0.0)
        atr = float(self._metric_number(snap.get("atr")) or 0.0)
        age_min = float(age) if age is not None else 0.0
        raw_zone = tech.get("entry_zone")
        zone_values, zone_valid = self._entry_zone_values(raw_zone)
        zone = (zone_values + [0.0, 0.0])[:2]
        zone_low, zone_high = zone
        if not zone_valid:
            reason = f"entry zone missing or invalid: {raw_zone!r}"
            self.journal.append(
                cycle_id=cycle_id, stage="skipped", status="entry_zone_invalid",
                pair=pair, side=side,
                payload={
                    "reason": reason,
                    "entry_zone": raw_zone,
                    "mark": mark,
                    "archive_age_min": round(age_min, 1),
                },
            )
            return {
                "cycle_id": cycle_id, "decision": "veto", "stage": "pre_entry",
                "pair": pair, "side": side, "technician": tech,
                "drop_reason": reason,
            }
        zone_mid = (zone_low + zone_high) / 2
        tolerance = float(self.config.max_entry_zone_drift)
        drift, drift_direction = self._zone_drift(mark, zone_low, zone_high)
        if drift > tolerance:
            reason = (
                f"mark {mark:.6g} is {drift:.2%} {drift_direction} the entry zone "
                f"[{zone_low:.6g}, {zone_high:.6g}] (max drift {tolerance:.2%})"
            )
            self.journal.append(
                cycle_id=cycle_id, stage="skipped", status="mark_outside_entry_zone",
                pair=pair, side=side,
                payload={
                    "reason": reason,
                    "mark": mark,
                    "entry_zone": [zone_low, zone_high],
                    "zone_low": zone_low,
                    "zone_high": zone_high,
                    "drift": round(drift, 6),
                    "drift_direction": drift_direction,
                    "max_entry_zone_drift": tolerance,
                    "archive_age_min": round(age_min, 1),
                },
            )
            return {
                "cycle_id": cycle_id, "decision": "veto", "stage": "pre_entry",
                "pair": pair, "side": side, "technician": tech,
                "drop_reason": reason,
                "market": {
                    "mark": mark,
                    "archive_age_min": round(age_min, 1),
                    "entry_zone": [zone_low, zone_high],
                    "zone_drift": round(drift, 6),
                },
            }
        market_context = {
            "mark": mark,
            "archive_age_min": round(age_min, 1),
            "entry_zone": [zone_low, zone_high],
            "zone_drift": round(drift, 6),
        }
        stop_probe = float(tech.get("stop_distance") or 0)
        targets = [float(value) for value in (tech.get("targets") or []) if float(value) > 0]
        # Deterministic noise guard: a stop well inside one ATR is not a real
        # invalidation, so drop it before backtest/sentiment/committee spend.
        reference = zone_mid or mark
        if atr > 0 and stop_probe > 0 and reference > 0:
            stop_price = stop_probe * reference
            atr_ratio = stop_price / atr
            if atr_ratio < MIN_STOP_ATR:
                reason = (
                    f"stop {stop_price:.6g} ({stop_probe:.2%}) is {atr_ratio:.2f} ATR, "
                    f"below {MIN_STOP_ATR:g} ATR - noise would stop it out"
                )
                self.journal.append(
                    cycle_id=cycle_id, stage="skipped", status="stop_too_tight",
                    pair=pair, side=side,
                    payload={
                        "reason": reason,
                        "stop_distance": stop_probe,
                        "stop_price": stop_price,
                        "atr": atr,
                        "atr_ratio": round(atr_ratio, 4),
                        "zone_mid": zone_mid,
                        "mark": mark,
                    },
                )
                return {
                    "cycle_id": cycle_id, "decision": "veto", "stage": "pre_entry",
                    "pair": pair, "side": side, "technician": tech,
                    "drop_reason": reason,
                }
        # Reward guard: the first target must pay at least the risk it takes,
        # in the traded direction. A target on the wrong side of the entry is
        # negative reward, not a free pass - abs() would hide it, and the fade
        # mirrors the distance so it must be caught on the raw setup too.
        if reference > 0 and stop_probe > 0 and targets:
            target_r, reward_price, risk_price = self._target_r(
                side, reference, stop_probe, targets[0]
            )
            if target_r < MIN_TARGET_R:
                reason = (
                    f"first target {targets[0]:.6g} is {target_r:.2f}R from entry "
                    f"(reward {reward_price:.6g} vs risk {risk_price:.6g}), "
                    f"below {MIN_TARGET_R:g}R"
                )
                self.journal.append(
                    cycle_id=cycle_id, stage="skipped", status="target_too_close",
                    pair=pair, side=side,
                    payload={
                        "reason": reason,
                        "target": targets[0],
                        "target_r": round(target_r, 4),
                        "reward_price": reward_price,
                        "risk_price": risk_price,
                        "stop_distance": stop_probe,
                        "zone_mid": zone_mid,
                        "mark": mark,
                    },
                )
                return {
                    "cycle_id": cycle_id, "decision": "veto", "stage": "pre_entry",
                    "pair": pair, "side": side, "technician": tech,
                    "drop_reason": reason,
                }
        if mark > 0 and zone_mid > 0 and stop_probe > 0:
            through = (
                mark >= zone_mid * (1 + stop_probe)
                if side == "short"
                else mark <= zone_mid * (1 - stop_probe)
            )
            if through:
                # The mark already traded past the stop: the fill would be an
                # instant stop-out at a worse price than the plan assumes.
                self.journal.append(
                    cycle_id=cycle_id, stage="skipped", status="mark_through_stop",
                    pair=pair, side=side,
                    payload={"mark": mark, "zone_mid": zone_mid, "stop": stop_probe},
                )
                return {
                    "cycle_id": cycle_id, "decision": "veto", "stage": "pre_entry",
                    "pair": pair, "side": side, "technician": tech,
                    "error": "mark already through the stop",
                }

        command = (
            f"python -m desk backtest --pair {pair} --side {side} "
            f"--stop {float(tech.get('stop_distance') or 0.0)} "
            f"--entry-low {zone[0]} --entry-high {zone[1]} "
            f"--target {targets[0] if targets else 0.0}"
        )
        bt_prompt = (
            f"Setup: {json.dumps(tech)}\n"
            f"Run exactly this command, nothing else:\n{command}\n"
            "Do not pass --timeframe (it is automatic). Do not run --help, grep, "
            "sed or any other probe: the shell permission allows the backtest "
            "command only. Return your JSON contract from the JSON it prints."
        )
        backtest = self._json_agent(
            "desk-backtester", bt_prompt, cycle_id=cycle_id, stage="backtest",
            pair=pair, side=side,
        )
        if backtest is None:
            return {
                "cycle_id": cycle_id, "decision": "veto", "stage": "backtester",
                "pair": pair, "side": side, "technician": tech,
                "error": "backtester failed",
            }
        if backtest.get("error"):
            # A failed run (e.g. Hyperliquid 429) is not a low-sample result:
            # keep it an error so the journal does not blame the setup.
            error = str(backtest.get("error"))[:300]
            self.journal.append(
                cycle_id=cycle_id, stage="backtest", status="error",
                pair=pair, side=side, payload={"error": error},
            )
            return {
                "cycle_id": cycle_id, "decision": "veto", "stage": "backtester",
                "pair": pair, "side": side, "technician": tech,
                "error": error,
            }
        contract_problem = self.backtest_contract_problem(backtest, pair=pair, side=side)
        if contract_problem:
            self.journal.append(
                cycle_id=cycle_id,
                stage="backtest",
                status="error",
                pair=pair,
                side=side,
                payload={"error": contract_problem, "backtest": backtest},
            )
            return {
                "cycle_id": cycle_id,
                "decision": "veto",
                "stage": "backtester",
                "pair": pair,
                "side": side,
                "technician": tech,
                "error": contract_problem,
                "backtest": backtest,
            }
        if int(backtest.get("trades") or 0) < self.config.min_backtest_trades:
            # A low sample is an automatic committee veto, so drop it here
            # instead of spending sentiment and committee calls on it.
            self.journal.append(
                cycle_id=cycle_id,
                stage="backtest",
                status="dropped",
                pair=pair,
                side=side,
                payload={
                    "reason": (
                        f"only {backtest.get('trades')} trades, below the "
                        f"{self.config.min_backtest_trades}-trade bar"
                    ),
                    "backtest": backtest,
                },
            )
            return {
                "cycle_id": cycle_id,
                "decision": "veto",
                "stage": "backtester",
                "pair": pair,
                "side": side,
                "technician": tech,
                "drop_reason": (
                    f"only {backtest.get('trades')} trades, below the "
                    f"{self.config.min_backtest_trades}-trade bar"
                ),
                "backtest": backtest,
            }
        metric_reason = self.backtest_drop_reason(backtest)
        if metric_reason:
            self.journal.append(
                cycle_id=cycle_id,
                stage="backtest",
                status="dropped",
                pair=pair,
                side=side,
                payload={
                    "reason": metric_reason,
                    "backtest": backtest,
                    "gate": {
                        "min_profit_factor": MIN_PROFIT_FACTOR,
                        "min_sharpe_exclusive": MIN_SHARPE,
                        "min_monte_carlo_prob_positive": MIN_MONTE_CARLO_PROB_POSITIVE,
                    },
                },
            )
            return {
                "cycle_id": cycle_id,
                "decision": "veto",
                "stage": "backtester",
                "pair": pair,
                "side": side,
                "technician": tech,
                "drop_reason": metric_reason,
                "backtest": backtest,
            }

        # The desk fetches the news deterministically; the agent only scores it,
        # so a slow or indecisive model cannot spend minutes on RSS loops.
        headlines = fetch_headlines(pair)
        headline_block = (
            "\n".join(f"- {title}" for title in headlines) if headlines else "  (none reachable)"
        )
        sent_prompt = (
            f"Pair: {pair}, side: {side}.\n"
            f"Technician rationale: {tech.get('rationale', '')}\n"
            f"Pre-fetched headlines ({len(headlines)}):\n{headline_block}\n\n"
            "Score the sentiment using your JSON contract. Do not fetch anything - "
            "the desk already collected the news. Use score 0 when there are no headlines."
        )
        sentiment = self._json_agent(
            "desk-sentiment", sent_prompt, cycle_id=cycle_id, stage="sentiment",
            pair=pair, side=side,
        )
        if sentiment is None:
            return {
                "cycle_id": cycle_id, "decision": "veto", "stage": "sentiment",
                "pair": pair, "side": side, "technician": tech,
                "backtest": backtest, "market": market_context,
                "error": "sentiment failed",
            }

        equity, open_positions, open_margin = self.account_state()
        open_long, open_short = self.side_counts(self.account_trades())
        pair_max_leverage = exchange_max_leverage(pair)
        exchange_note = (
            f"Exchange maximum leverage for {pair}: {pair_max_leverage:g}x "
            "(hard cap on the proposed leverage).\n"
            if pair_max_leverage is not None
            else f"Exchange maximum leverage for {pair}: unavailable "
            "(risk guard will reject the plan).\n"
        )
        market_note = (
            f"Market check: mark={mark:.6g}, snapshot_age={age_min:.1f}m "
            f"(max {self.config.max_snapshot_age_min:g}m), "
            f"entry_zone=[{zone_low:.6g}, {zone_high:.6g}], "
            f"zone_drift={drift:.2%} (max {self.config.max_entry_zone_drift:.2%}).\n"
        )
        committee_prompt = (
            f"Risk envelope: {self.envelope_text()}.\n"
            f"{exchange_note}"
            f"Account: equity={equity:.2f} USDC, open_positions={open_positions} "
            f"(long={open_long}, short={open_short}), open_margin={open_margin:.2f} USDC.\n"
            f"{market_note}"
            f"Technician setup: {json.dumps(tech)}\n"
            f"{faded_note}"
            f"Backtest metrics: {json.dumps(backtest)}\n"
            f"Sentiment: {json.dumps(sentiment)}\n"
            "Decide agree or veto using your JSON contract."
        )
        decision = self._json_agent(
            "desk-committee", committee_prompt, cycle_id=cycle_id, stage="committee",
            pair=pair, side=side,
        )
        if decision is None:
            return {
                "cycle_id": cycle_id, "decision": "veto", "stage": "committee",
                "pair": pair, "side": side, "technician": tech,
                "backtest": backtest, "sentiment": sentiment,
                "market": market_context, "error": "committee failed",
            }
        self.journal.append(
            cycle_id=cycle_id, stage="committee",
            status=str(decision.get("decision", "unknown")),
            pair=pair, side=side,
            payload={
                **decision,
                # What the committee saw, for later attribution of its calls.
                "account": {
                    "equity": equity,
                    "open_positions": open_positions,
                    "open_long": open_long,
                    "open_short": open_short,
                    "open_margin": open_margin,
                },
                "market": market_context,
            },
        )
        return {
            "cycle_id": cycle_id,
            "pair": pair,
            "side": side,
            "technician": tech,
            "backtest": backtest,
            "sentiment": sentiment,
            "committee": decision,
            "market": market_context,
        }

    @staticmethod
    def residual_r(trades: list[dict], side: str) -> tuple[float, float]:
        """Open risk as (total R, same-side R): 1R fresh, 0.5R after a scale-out."""
        total = 0.0
        same_side = 0.0
        for trade in trades or []:
            r = 0.5 if int(trade.get("nr_of_successful_exits") or 0) else 1.0
            total += r
            if bool(trade.get("is_short")) == (side == "short"):
                same_side += r
        return total, same_side

    def loss_cooldown(self, pair: str, side: str) -> str | None:
        """Block a pair+side shortly after a losing close on it."""
        minutes = self.config.loss_cooldown_minutes
        if minutes <= 0 or self.api is None:
            return None
        try:
            # Newest closes. Ascending id would keep trades 1..50 and miss a
            # loss that just happened once the book is longer than the limit.
            payload = self.api.trades(limit=50, order_by_id=False)
        except Exception:
            return None
        rows = payload.get("trades", []) if isinstance(payload, dict) else []
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=minutes)
        for trade in rows:
            if trade.get("is_open") or trade.get("pair") != pair:
                continue
            if bool(trade.get("is_short")) != (side == "short"):
                continue
            closed = str(trade.get("close_date") or "")
            try:
                closed_at = datetime.fromisoformat(closed)
            except ValueError:
                continue
            if closed_at.tzinfo is None:
                closed_at = closed_at.replace(tzinfo=timezone.utc)
            profit = float(trade.get("close_profit_abs") or trade.get("profit_abs") or 0)
            if profit < 0 and closed_at >= cutoff:
                return f"loss cooldown: {pair} {side} closed {closed[:16]} at {profit:.2f}"
        return None

    def execute(
        self,
        pair: str,
        side: str,
        stop_distance: float,
        leverage: float,
        requested_margin: float | None = None,
        cycle_id: str | None = None,
        faded: bool = False,
        entry_zone: list[float] | None = None,
        targets: list[float] | None = None,
    ) -> dict:
        cycle_id = cycle_id or new_cycle_id()
        equity, open_positions, open_margin = self.account_state()
        trades = self.account_trades()
        open_long, open_short = self.side_counts(trades)
        open_r, side_r = self.residual_r(trades, side)
        state = DeskState.load()
        state.roll_day(equity)
        locked = state.update_daily_lock(equity, self.config.max_daily_loss)
        state.save()
        requested_leverage = float(leverage)
        exchange_max = exchange_max_leverage(pair)
        plan_leverage = (
            min(requested_leverage, exchange_max)
            if exchange_max is not None
            else requested_leverage
        )
        plan = OrderPlan(
            pair=pair,
            side=side,
            equity=equity,
            open_positions=open_positions,
            open_margin=open_margin,
            leverage=plan_leverage,
            stop_distance=stop_distance,
            requested_margin=requested_margin,
            open_long=open_long,
            open_short=open_short,
            open_r=open_r,
            side_r=side_r,
            daily_locked=locked,
        )
        decision = evaluate(plan, self.config.envelope())
        if exchange_max is None:
            # Unknown exchange cap must never fall back to the desk's 5x.
            decision = replace(
                decision,
                approved=False,
                violations=decision.violations
                + (f"exchange max leverage unavailable for {pair}",),
            )
        self.journal.append(
            cycle_id=cycle_id, stage="risk",
            status="approved" if decision.approved else "rejected",
            pair=pair, side=side,
            payload={
                "plan": asdict(plan),
                "requested_leverage": requested_leverage,
                "exchange_max_leverage": exchange_max,
                "decision": decision.as_dict(),
            },
        )

        if not decision.approved:
            return {"cycle_id": cycle_id, "submitted": False, "decision": decision.as_dict()}
        blocked = self.loss_cooldown(pair, side)
        if blocked:
            self.journal.append(
                cycle_id=cycle_id, stage="risk", status="blocked",
                pair=pair, side=side, payload={"reason": blocked},
            )
            return {
                "cycle_id": cycle_id, "submitted": False,
                "reason": blocked, "decision": decision.as_dict(),
            }
        held = self._held_trade(pair)
        if held is not None:
            reason = self._already_open_reason(pair, held)
            self.journal.append(
                cycle_id=cycle_id, stage="risk", status="blocked",
                pair=pair, side=side, payload={"reason": reason},
            )
            return {
                "cycle_id": cycle_id, "submitted": False,
                "reason": reason, "decision": decision.as_dict(),
            }
        if not self.config.submit_orders:
            return {
                "cycle_id": cycle_id, "submitted": False,
                "reason": "order submission disabled",
                "decision": decision.as_dict(),
            }
        if self.api is None:
            return {
                "cycle_id": cycle_id, "submitted": False,
                "reason": "no API client",
                "decision": decision.as_dict(),
            }

        guard_status, guard_reason, live_market = self._live_entry_check(
            cycle_id, pair, side, stop_distance, entry_zone, targets
        )
        if guard_status:
            self.journal.append(
                cycle_id=cycle_id, stage="risk", status="blocked",
                pair=pair, side=side,
                payload={
                    "reason": guard_reason,
                    "guard_status": guard_status,
                    "decision": decision.as_dict(),
                    **live_market,
                },
            )
            return {
                "cycle_id": cycle_id, "submitted": False,
                "reason": guard_reason,
                "guard_status": guard_status,
                "decision": decision.as_dict(),
                "market": live_market,
            }

        entry_tag = f"desk:{cycle_id}:sl={stop_distance:.4f}:fd={1 if faded else 0}"
        result = self.api.forceenter(pair, side, decision.margin, decision.leverage, entry_tag)
        self.journal.append(
            cycle_id=cycle_id, stage="execute", status="submitted",
            pair=pair, side=side,
            payload={
                "entry_tag": entry_tag,
                "result": result if isinstance(result, dict) else str(result),
                "market": live_market,
            },
        )
        return {
            "cycle_id": cycle_id, "submitted": True,
            "decision": decision.as_dict(), "result": result,
            "market": live_market,
        }

    # -- automation ------------------------------------------------------
    def refresh_archive(self, pairs: list[str], cycle_id: str | None = None) -> dict:
        """Pull fresh candles for the scanned coins before a cycle."""
        cycle_id = cycle_id or new_cycle_id()
        coins = sorted({pair.split("/")[0].upper() for pair in pairs})
        script = ROOT / "scripts" / "hl_1m_archive.py"
        try:
            proc = subprocess.run(
                [sys.executable, str(script), "--coins", ",".join(coins)],
                cwd=ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=600,
            )
        except subprocess.TimeoutExpired:
            payload = {"error": "archive refresh timed out"}
            self.journal.append(cycle_id=cycle_id, stage="refresh", status="error", payload=payload)
            return payload
        lines = (proc.stdout or proc.stderr or "").strip().splitlines()
        payload = {"returncode": proc.returncode, "tail": lines[-3:]}
        self.journal.append(
            cycle_id=cycle_id,
            stage="refresh",
            status="ok" if proc.returncode == 0 else "error",
            payload=payload,
        )
        return payload

    def sync_closes(self, cycle_id: str | None = None) -> dict:
        """Journal trades that closed since the last sync (idempotent by trade id)."""
        cycle_id = cycle_id or new_cycle_id()
        if self.api is None:
            return {"synced": 0}
        try:
            # Newest closes, so a book longer than the limit still journals
            # the trades that just closed. Ascending id would freeze the sync
            # on the oldest rows.
            payload = self.api.trades(limit=100, order_by_id=False)
        except Exception as exc:
            return {"synced": 0, "error": str(exc)[:160]}
        rows = payload.get("trades", []) if isinstance(payload, dict) else []
        known = {
            int((e.get("payload") or {}).get("trade_id") or 0)
            for e in self.journal.read(include_archive=True)
            if e.get("stage") == "close"
        }
        synced = 0
        for trade in rows:
            trade_id = int(trade.get("trade_id") or 0)
            if trade.get("is_open") or trade_id in known:
                continue
            self.journal.append(
                cycle_id=cycle_id, stage="close",
                status=str(trade.get("exit_reason") or "closed"),
                pair=trade.get("pair"),
                side="short" if trade.get("is_short") else "long",
                payload={
                    key: trade.get(key)
                    for key in (
                        "trade_id", "open_rate", "close_rate", "profit_abs",
                        "profit_ratio", "close_date", "funding_fees", "enter_tag",
                        "leverage", "max_rate", "min_rate",
                    )
                },
            )
            known.add(trade_id)
            synced += 1
        return {"synced": synced}

    def journal_trade_context(
        self,
        cycle_id: str,
        pair: str,
        side: str,
        review: dict,
        action: dict,
        stop: float,
        leverage: float,
    ) -> None:
        """One compact snapshot per opened trade: decision inputs joined to the trade."""
        backtest = review.get("backtest") or {}
        decision = action.get("decision") or {}
        market = {
            **(review.get("market") or {}),
            **((action or {}).get("market") or {}),
        }
        result = action.get("result") if isinstance(action, dict) else None
        result = result if isinstance(result, dict) else {}
        open_rate = self._metric_number(result.get("open_rate"))
        if open_rate is None or not math.isfinite(open_rate) or open_rate <= 0:
            open_rate = None
        actual_leverage = decision.get("leverage", leverage)
        self.journal.append(
            cycle_id=cycle_id, stage="trade_context", status="submitted",
            pair=pair, side=side,
            payload={
                "trade_id": result.get("trade_id"),
                "stop": stop,
                "leverage": actual_leverage,
                "mark": market.get("mark"),
                "archive_age_min": market.get("archive_age_min"),
                "open_rate": open_rate,
                "entry_zone": market.get("entry_zone"),
                "zone_drift": market.get("zone_drift"),
                "technician": {
                    key: (review.get("technician") or {}).get(key)
                    for key in (
                        "pair", "side", "entry_zone", "stop_distance",
                        "targets", "confidence", "faded",
                    )
                },
                "backtest": {
                    key: backtest.get(key)
                    for key in (
                        "trades", "win_rate", "profit_factor", "expectancy",
                        "max_drawdown", "sharpe", "low_sample", "primary_share",
                    )
                },
                "sentiment": (review.get("sentiment") or {}).get("score"),
                "committee": {
                    key: (review.get("committee") or {}).get(key)
                    for key in ("decision", "confidence", "reasons", "leverage", "stop_distance")
                },
                "risk": action.get("decision") or {},
            },
        )

    def cycle(
        self,
        pairs: list[str],
        *,
        submit: bool = False,
        refresh: bool = False,
        max_candidates: int = 6,
    ) -> dict:
        """Scan, review every candidate, and optionally submit agreed setups.

        Only one cycle runs at a time: two overlapping cycles double the
        Hyperliquid /info traffic (archive refresh plus one market reload per
        backtest) and trigger 429s that kill otherwise valid backtests.
        """
        lock = self._cycle_lock()
        if lock is None:
            holder = self._lock_holder_text()
            reason = (
                f"another desk cycle is running ({holder})"
                if holder
                else "another desk cycle is running (cycle.lock held)"
            )
            self.journal.append(
                cycle_id=new_cycle_id(), stage="cycle", status="skipped",
                payload={"reason": reason},
            )
            return {"skipped": reason, "results": []}
        try:
            summary = self._cycle(
                pairs, submit=submit, refresh=refresh, max_candidates=max_candidates
            )
        finally:
            try:
                lock.unlink()
            except OSError:
                pass
        # Automatic rotation runs after the cycle lock is released; a rotation
        # warning must never turn a completed cycle into a failure.
        try:
            rotation = self.journal.rotate(reason="threshold")
            if rotation.get("rotated"):
                summary["journal_rotation"] = {
                    "status": rotation.get("status"),
                    "archives": [
                        {
                            "name": item["name"],
                            "lines": item["lines"],
                            "version": item["version"],
                        }
                        for item in rotation.get("archives", [])
                    ],
                    "active_lines": (rotation.get("active") or {}).get("lines"),
                }
        except Exception as exc:
            summary["rotation_warning"] = str(exc)[:300]
        return summary

    def _cycle_lock(self) -> Path | None:
        """Take the exclusive cycle lock, or None when another cycle holds it.

        Created with O_EXCL so two processes cannot both win. A lock older
        than CYCLE_LOCK_STALE_SEC is from a crashed run and is replaced, so a
        dead cycle can never block the desk forever.
        """
        lock = Path(self.journal.path).parent / "cycle.lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {
                "pid": os.getpid(),
                "ts": datetime.now(timezone.utc).isoformat(),
                "source": self.run_source(),
            }
        )
        for _ in range(2):
            try:
                fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                try:
                    age = time.time() - lock.stat().st_mtime
                except OSError:
                    age = 0.0
                if age < CYCLE_LOCK_STALE_SEC:
                    return None
                try:
                    lock.unlink()
                except OSError:
                    return None
                continue
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
            return lock
        return None

    @staticmethod
    def run_source() -> str:
        """Who started this process: 'scheduled' from the runner scripts, else 'manual'."""
        return os.environ.get("DESK_RUN_SOURCE", "manual")

    @staticmethod
    def run_window() -> str | None:
        """The schedule window label `schedule --run` matched, if any."""
        return os.environ.get("DESK_RUN_WINDOW") or None

    def _lock_holder_text(self) -> str:
        """Describe the live lock holder for the skip reason (best effort)."""
        lock = Path(self.journal.path).parent / "cycle.lock"
        try:
            holder = json.loads(lock.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return ""
        if not isinstance(holder, dict):
            return ""
        parts = [str(holder.get("source") or "unknown")]
        if holder.get("pid"):
            parts.append(f"pid {holder['pid']}")
        try:
            started = datetime.fromisoformat(str(holder.get("ts"))).astimezone()
            parts.append(f"started {started:%H:%M} local")
        except ValueError:
            pass
        return ", ".join(parts)

    def _cycle(
        self,
        pairs: list[str],
        *,
        submit: bool = False,
        refresh: bool = False,
        max_candidates: int = 6,
    ) -> dict:
        """One cycle body, guarded by the cycle lock."""
        cycle_id = new_cycle_id()
        # Snapshot the knobs in force, so a later analysis knows how a decision was made.
        self.journal.append(
            cycle_id=cycle_id,
            stage="cycle",
            status="start",
            payload={
                "source": self.run_source(),
                "window": self.run_window(),
                "max_candidates": max_candidates,
                "fade_setups": self.config.fade_setups,
                "min_backtest_trades": self.config.min_backtest_trades,
                "min_profit_factor": MIN_PROFIT_FACTOR,
                "min_sharpe": MIN_SHARPE,
                "min_monte_carlo_prob_positive": MIN_MONTE_CARLO_PROB_POSITIVE,
                "max_snapshot_age_min": self.config.max_snapshot_age_min,
                "max_entry_zone_drift": self.config.max_entry_zone_drift,
                "max_positions": self.config.max_positions,
                "max_leverage": self.config.max_leverage,
                "max_equity_fraction": self.config.max_equity_fraction,
                "max_risk_per_trade": self.config.max_risk_per_trade,
                "agent_attempt_timeout_sec": self.config.agent_attempt_timeout_sec,
                "agent_max_attempts": self.config.agent_max_attempts,
                "max_daily_loss": self.config.max_daily_loss,
                "loss_cooldown_minutes": self.config.loss_cooldown_minutes,
            },
        )
        refresh_result = self.refresh_archive(pairs, cycle_id) if refresh else None
        closed = self.sync_closes(cycle_id)
        scan = self.scan(pairs, cycle_id=cycle_id, limit=max_candidates)
        consumed = drain_hotlist()
        if consumed:
            self.journal.append(
                cycle_id=cycle_id, stage="hotlist", status="consumed",
                payload={"items": consumed},
            )
        results = []
        for candidate in scan["candidates"][:max_candidates]:
            _, open_positions, _ = self.account_state()
            if open_positions >= self.config.max_positions:
                self.journal.append(
                    cycle_id=cycle_id,
                    stage="cycle",
                    status="skipped",
                    payload={"reason": "position cap reached", "open_positions": open_positions},
                )
                break
            pair = str(candidate.get("pair") or "")
            side = str(candidate.get("side") or "")
            if not pair or side not in ("long", "short"):
                self.journal.append(
                    cycle_id=cycle_id, stage="cycle", status="skipped", payload=candidate
                )
                continue
            try:
                review = self.review(
                    pair, side, fade=False if candidate.get("trigger") else None
                )
                committee = review.get("committee") or {}
                action = None
                if committee.get("decision") == "agree":
                    technician = review.get("technician") or {}
                    stop = float(
                        committee.get("stop_distance")
                        or technician.get("stop_distance")
                        or 0.0
                    )
                    leverage = float(committee.get("leverage") or self.config.max_leverage)
                    if stop <= 0:
                        action = {"submitted": False, "reason": "no stop distance"}
                    elif not submit:
                        action = {"submitted": False, "reason": "submit disabled"}
                    else:
                        traded = str(technician.get("side") or side)
                        action = self.execute(
                            pair,
                            traded,
                            stop,
                            leverage,
                            cycle_id=review.get("cycle_id"),
                            faded=bool(technician.get("faded")),
                            entry_zone=(review.get("market") or {}).get("entry_zone")
                            or technician.get("entry_zone"),
                            targets=technician.get("targets"),
                        )
                    if (action or {}).get("submitted"):
                        self.journal_trade_context(
                            action.get("cycle_id") or review.get("cycle_id") or cycle_id,
                            pair,
                            str(technician.get("side") or side),
                            review,
                            action,
                            stop,
                            leverage,
                        )
            except Exception as exc:
                # One bad candidate must never stop the rest of the cycle.
                self.journal.append(
                    cycle_id=cycle_id, stage="cycle", status="error",
                    pair=pair, payload={"error": str(exc)[:300]},
                )
                review = {"error": str(exc)[:300]}
                action = {"submitted": False, "reason": "cycle error"}
            results.append({"candidate": candidate, "review": review, "action": action})

        summary = {
            "cycle_id": cycle_id,
            "refresh": refresh_result,
            "closed_synced": closed.get("synced", 0),
            "scanned": len(scan["scanned"]),
            "skipped": scan["skipped"],
            "candidates": len(scan["candidates"]),
            "reviewed": len(results),
            "agreed": sum(
                1 for item in results
                if (item["review"].get("committee") or {}).get("decision") == "agree"
            ),
            "submitted": sum(1 for item in results if (item["action"] or {}).get("submitted")),
            "results": results,
        }
        self.journal.append(
            cycle_id=cycle_id,
            stage="cycle",
            status="done",
            payload={
                key: summary[key]
                for key in ("scanned", "candidates", "reviewed", "agreed", "submitted")
            },
        )
        return summary
