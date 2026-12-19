"""Sequence the desk agents for one trade cycle."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

from .agent_health import AGENTS_DIR, load_preferences, read_model
from .agent_runner import AgentError, AgentRunner
from .backtest import apply_variant
from .config import DeskConfig
from .ft_api import FreqtradeAPI
from .journal import DecisionJournal, new_cycle_id
from .market import has_archive, snapshot_line, snapshot_text
from .risk import OrderPlan, evaluate
from .screen import screen_pairs

ROOT = Path(__file__).resolve().parents[1]
# Only analysis stages retry on another model. Never the executor: a timeout
# after a real submission must not place a second order.
RETRYABLE_STAGES = {"scout", "technician", "backtest", "sentiment", "committee"}
MIN_RETRY_SECONDS = 45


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
    def parse_json(text: str, required: str | None = None) -> dict:
        """First valid JSON object anywhere in the text.

        Models wrap the contract in prose and sometimes emit a broken object
        before the real one, so scan each "{" for a decodable object instead of
        taking the first-to-last brace span. With `required`, keep scanning
        until an object carries that key (a fragment must not win over the
        real contract).
        """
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

    @staticmethod
    def side_counts(trades: list[dict]) -> tuple[int, int]:
        """Open positions as (long, short); correlated stacking is capped per side."""
        longs = sum(1 for trade in trades if not trade.get("is_short"))
        return longs, len(trades) - longs

    def envelope_text(self) -> str:
        return (
            f"max {self.config.max_leverage:g}x leverage, "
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

    def review(self, pair: str, side: str, cycle_id: str | None = None) -> dict:
        cycle_id = cycle_id or new_cycle_id()
        market = snapshot_text(pair)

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
            return {"cycle_id": cycle_id, "decision": "veto", "stage": "technician", "error": "technician failed"}
        if not tech.get("valid"):
            self.journal.append(
                cycle_id=cycle_id, stage="technician", status="dropped",
                pair=pair, side=side, payload=tech,
            )
            return {"cycle_id": cycle_id, "decision": "veto", "stage": "technician", "technician": tech}

        faded_note = ""
        if self.config.fade_setups:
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

        zone = [float(value) for value in (tech.get("entry_zone") or [0.0, 0.0])]
        zone = (zone + [0.0, 0.0])[:2]
        targets = [float(value) for value in (tech.get("targets") or []) if float(value) > 0]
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
            return {"cycle_id": cycle_id, "decision": "veto", "stage": "backtester", "error": "backtester failed"}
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
                "drop_reason": (
                    f"only {backtest.get('trades')} trades, below the "
                    f"{self.config.min_backtest_trades}-trade bar"
                ),
                "backtest": backtest,
            }

        sent_prompt = (
            f"Pair: {pair}, side: {side}.\n"
            f"Technician rationale: {tech.get('rationale', '')}\n"
            "Score the sentiment using your JSON contract. Use score 0 when you "
            "have no headlines or posts."
        )
        sentiment = self._json_agent(
            "desk-sentiment", sent_prompt, cycle_id=cycle_id, stage="sentiment",
            pair=pair, side=side,
        )
        if sentiment is None:
            return {"cycle_id": cycle_id, "decision": "veto", "stage": "sentiment", "error": "sentiment failed"}

        equity, open_positions, open_margin = self.account_state()
        open_long, open_short = self.side_counts(self.account_trades())
        committee_prompt = (
            f"Risk envelope: {self.envelope_text()}.\n"
            f"Account: equity={equity:.2f} USDC, open_positions={open_positions} "
            f"(long={open_long}, short={open_short}), open_margin={open_margin:.2f} USDC.\n"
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
            return {"cycle_id": cycle_id, "decision": "veto", "stage": "committee", "error": "committee failed"}
        self.journal.append(
            cycle_id=cycle_id, stage="committee",
            status=str(decision.get("decision", "unknown")),
            pair=pair, side=side, payload=decision,
        )
        return {
            "cycle_id": cycle_id,
            "technician": tech,
            "backtest": backtest,
            "sentiment": sentiment,
            "committee": decision,
        }

    def execute(
        self,
        pair: str,
        side: str,
        stop_distance: float,
        leverage: float,
        requested_margin: float | None = None,
        cycle_id: str | None = None,
    ) -> dict:
        cycle_id = cycle_id or new_cycle_id()
        equity, open_positions, open_margin = self.account_state()
        open_long, open_short = self.side_counts(self.account_trades())
        plan = OrderPlan(
            pair=pair,
            side=side,
            equity=equity,
            open_positions=open_positions,
            open_margin=open_margin,
            leverage=leverage,
            stop_distance=stop_distance,
            requested_margin=requested_margin,
            open_long=open_long,
            open_short=open_short,
        )
        decision = evaluate(plan, self.config.envelope())
        self.journal.append(
            cycle_id=cycle_id, stage="risk",
            status="approved" if decision.approved else "rejected",
            pair=pair, side=side,
            payload={"plan": asdict(plan), "decision": decision.as_dict()},
        )

        if not decision.approved:
            return {"cycle_id": cycle_id, "submitted": False, "decision": decision.as_dict()}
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

        entry_tag = f"desk:{cycle_id}:sl={stop_distance:.4f}"
        result = self.api.forceenter(pair, side, decision.margin, decision.leverage, entry_tag)
        self.journal.append(
            cycle_id=cycle_id, stage="execute", status="submitted",
            pair=pair, side=side,
            payload={
                "entry_tag": entry_tag,
                "result": result if isinstance(result, dict) else str(result),
            },
        )
        return {
            "cycle_id": cycle_id, "submitted": True,
            "decision": decision.as_dict(), "result": result,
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

    def cycle(
        self,
        pairs: list[str],
        *,
        submit: bool = False,
        refresh: bool = False,
        max_candidates: int = 6,
    ) -> dict:
        """Scan, review every candidate, and optionally submit agreed setups."""
        cycle_id = new_cycle_id()
        refresh_result = self.refresh_archive(pairs, cycle_id) if refresh else None
        scan = self.scan(pairs, cycle_id=cycle_id, limit=max_candidates)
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
            review = self.review(pair, side)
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
                    action = self.execute(
                        pair, str(technician.get("side") or side), stop, leverage
                    )
            results.append({"candidate": candidate, "review": review, "action": action})

        summary = {
            "cycle_id": cycle_id,
            "refresh": refresh_result,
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
