"""Refresh the 1m archive when a desk trade closes, then again after the horizon.

The loop polls the running bot's closed-trade list (no second Hyperliquid
client). For each newly closed trade whose ``enter_tag`` starts with ``desk:``
it schedules two refreshes of that coin:

- shortly after the close minute ends, so the trade's own bars are complete
- ``DESK_ARCHIVE_HORIZON_MINUTES`` (default 30) after the close, plus the same
  settle delay, so a review can see the post-exit path

A trade that closed before this watcher existed, and whose horizon has already
passed, is marked seen and not refreshed. The hourly cycle already covers that
history. State lives in ``user_data/desk/archive_watch.json`` so a restart does
not refresh the same trade twice or drop a due horizon job.

The refresh itself is ``scripts/hl_1m_archive.py``. ``--lock-wait 0`` means a
busy archive (the hourly refresh, or the daily task) leaves the job queued for
the next pass instead of stacking writers.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STATE_PATH = ROOT / "user_data" / "desk" / "archive_watch.json"
ARCHIVE_SCRIPT = ROOT / "scripts" / "hl_1m_archive.py"
# Exit code of hl_1m_archive.py when another writer holds _archive.lock.
ARCHIVE_BUSY_CODE = 2
TAG_PREFIX = "desk:"
DEFAULT_SETTLE_SEC = 75
DEFAULT_HORIZON_MIN = 30
# A close whose 30m path already ended still gets one refresh if it is recent
# enough that the hourly cycle may not have run yet.
CATCHUP_GRACE_MIN = 20
MAX_ATTEMPTS = 3
SEEN_LIMIT = 400
KINDS = {"close", "horizon", "catchup"}


def _now() -> datetime:
    return datetime.now(UTC)


def horizon_default() -> float:
    raw = os.environ.get("DESK_ARCHIVE_HORIZON_MINUTES", "").strip()
    if not raw:
        return float(DEFAULT_HORIZON_MIN)
    return float(raw)


def settle_default() -> float:
    raw = os.environ.get("DESK_ARCHIVE_SETTLE_SEC", "").strip()
    if not raw:
        return float(DEFAULT_SETTLE_SEC)
    return float(raw)


def _read_json(path: Path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write_json(path: Path, value) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{time.time_ns()}.tmp")
    try:
        tmp.write_text(json.dumps(value, indent=2), encoding="utf-8")
        tmp.replace(path)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)


def coin_of(trade: dict) -> str:
    base = str(trade.get("pair") or "").split("/")[0].strip().upper()
    if base and base.isalnum():
        return base
    return ""


def close_time(trade: dict) -> datetime | None:
    """UTC close instant. ``close_timestamp`` is milliseconds; the date is fallback."""
    raw = trade.get("close_timestamp")
    try:
        millis = int(raw)
    except (TypeError, ValueError):
        millis = 0
    if millis > 0:
        return datetime.fromtimestamp(millis / 1000.0, tz=UTC)
    text = str(trade.get("close_date") or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace(" ", "T"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def is_desk_close(trade: dict) -> bool:
    if not isinstance(trade, dict) or trade.get("is_open"):
        return False
    return str(trade.get("enter_tag") or "").startswith(TAG_PREFIX)


def _minute_close(moment: datetime) -> datetime:
    """The instant the 1-minute bar that contains ``moment`` has closed."""
    floored = moment.astimezone(UTC).replace(second=0, microsecond=0)
    return floored + timedelta(minutes=1)


def _due_after(moment: datetime, settle_sec: float) -> datetime:
    """No earlier than the bar close, and at least ``settle_sec`` after ``moment``."""
    settled = moment + timedelta(seconds=settle_sec)
    return max(settled, _minute_close(moment) + timedelta(seconds=5))


def plan_jobs(
    trade: dict,
    now: datetime,
    settle_sec: float = DEFAULT_SETTLE_SEC,
    horizon_min: float = DEFAULT_HORIZON_MIN,
) -> list[dict]:
    """Refresh jobs for one closed trade. Empty when the close is already old."""
    try:
        trade_id = int(trade.get("trade_id") or 0)
    except (TypeError, ValueError):
        return []
    coin = coin_of(trade)
    if trade_id <= 0 or not coin:
        return []
    closed = close_time(trade) or now
    close_due = _due_after(closed, settle_sec)
    horizon_at = closed + timedelta(minutes=horizon_min)
    horizon_due = _due_after(horizon_at, settle_sec)
    base = {
        "trade_id": trade_id,
        "coin": coin,
        "pair": str(trade.get("pair") or ""),
        "close_date": closed.isoformat(),
        "attempts": 0,
    }
    if horizon_due <= now:
        grace = timedelta(minutes=horizon_min + CATCHUP_GRACE_MIN)
        if now - closed <= grace:
            return [{**base, "kind": "catchup", "due": now.isoformat()}]
        return []
    close_job = {
        **base,
        "kind": "close",
        "due": max(close_due, now).isoformat(),
    }
    horizon_job = {**base, "kind": "horizon", "due": horizon_due.isoformat()}
    return [close_job, horizon_job]


def _job_ok(job: dict) -> bool:
    if not isinstance(job, dict) or job.get("kind") not in KINDS:
        return False
    if not str(job.get("coin") or "").isalnum():
        return False
    try:
        datetime.fromisoformat(str(job.get("due")))
        return int(job.get("trade_id") or 0) > 0
    except (TypeError, ValueError):
        return False


def trim_seen(seen: list[int], jobs: list[dict], limit: int | None = None) -> list[int]:
    """Keep the newest seen ids, and never drop one that still has a job."""
    if limit is None:
        limit = SEEN_LIMIT
    pending: list[int] = []
    for job in jobs:
        try:
            trade_id = int(job.get("trade_id") or 0)
        except (TypeError, ValueError):
            continue
        if trade_id and trade_id not in pending:
            pending.append(trade_id)
    ordered: list[int] = []
    for item in seen:
        try:
            trade_id = int(item)
        except (TypeError, ValueError):
            continue
        if trade_id and trade_id not in ordered:
            ordered.append(trade_id)
    pending_set = set(pending)
    history = [trade_id for trade_id in ordered if trade_id not in pending_set]
    room = max(0, limit - len(pending))
    return history[-room:] + pending


def load_state(path: Path | None = None) -> dict:
    path = Path(path) if path else STATE_PATH
    data = _read_json(path, {})
    if not isinstance(data, dict):
        return {"seen": [], "jobs": []}
    seen: list[int] = []
    for item in data.get("seen") or []:
        try:
            trade_id = int(item)
        except (TypeError, ValueError):
            continue
        if trade_id > 0:
            seen.append(trade_id)
    jobs = [job for job in (data.get("jobs") or []) if _job_ok(job)]
    return {"seen": seen, "jobs": jobs}


def save_state(state: dict, path: Path | None = None) -> None:
    path = Path(path) if path else STATE_PATH
    jobs = [job for job in (state.get("jobs") or []) if _job_ok(job)]
    payload = {"seen": trim_seen(list(state.get("seen") or []), jobs), "jobs": jobs}
    _write_json(path, payload)
    state["seen"] = payload["seen"]
    state["jobs"] = jobs


def discover(
    trades: list[dict],
    state: dict,
    now: datetime,
    settle_sec: float = DEFAULT_SETTLE_SEC,
    horizon_min: float = DEFAULT_HORIZON_MIN,
) -> list[dict]:
    """Schedule jobs for closed desk trades not yet seen. Marks old ones seen."""
    seen = {int(item) for item in state.get("seen") or []}
    added: list[dict] = []
    for trade in trades or []:
        if not is_desk_close(trade):
            continue
        try:
            trade_id = int(trade.get("trade_id") or 0)
        except (TypeError, ValueError):
            continue
        if trade_id <= 0 or trade_id in seen:
            continue
        jobs = plan_jobs(trade, now, settle_sec, horizon_min)
        state.setdefault("seen", []).append(trade_id)
        seen.add(trade_id)
        if jobs:
            state.setdefault("jobs", []).extend(jobs)
            added.extend(jobs)
    return added


def _due_at(job: dict) -> datetime | None:
    try:
        due = datetime.fromisoformat(str(job.get("due")))
    except ValueError:
        return None
    if due.tzinfo is None:
        due = due.replace(tzinfo=UTC)
    return due.astimezone(UTC)


def due_jobs(state: dict, now: datetime) -> list[dict]:
    ready = []
    for job in state.get("jobs") or []:
        due = _due_at(job)
        if due is not None and due <= now:
            ready.append(job)
    return ready


def _job_key(job: dict) -> tuple:
    return (int(job.get("trade_id") or 0), str(job.get("kind") or ""))


def archive_runner(coins: list[str], lock_wait: float = 0) -> dict:
    """One archive invocation for the coins that are due. Does not wait on the lock."""
    proc = subprocess.run(
        [
            sys.executable,
            str(ARCHIVE_SCRIPT),
            "--coins",
            ",".join(coins),
            "--lock-wait",
            str(lock_wait),
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
        check=False,
    )
    lines = (proc.stdout or proc.stderr or "").strip().splitlines()
    return {"returncode": proc.returncode, "tail": lines[-5:]}


def run_due(state: dict, now: datetime, runner) -> dict:
    """Refresh every coin with a due job. Busy leaves the jobs queued."""
    ready = due_jobs(state, now)
    if not ready:
        return {"refreshed": [], "busy": False, "failed": []}
    coins: list[str] = []
    for job in ready:
        coin = str(job.get("coin") or "")
        if coin and coin not in coins:
            coins.append(coin)
    try:
        result = runner(coins)
    except Exception as exc:
        result = {"returncode": 1, "tail": [str(exc)[:200]]}
    code = int(result.get("returncode", 1))
    if code == ARCHIVE_BUSY_CODE:
        return {"refreshed": [], "busy": True, "failed": [], "coins": coins}
    ready_keys = {_job_key(job) for job in ready}
    if code == 0:
        state["jobs"] = [job for job in state.get("jobs") or [] if _job_key(job) not in ready_keys]
        return {"refreshed": coins, "busy": False, "failed": []}
    for job in state.get("jobs") or []:
        if _job_key(job) in ready_keys:
            job["attempts"] = int(job.get("attempts") or 0) + 1
    state["jobs"] = [
        job
        for job in state.get("jobs") or []
        if _job_key(job) not in ready_keys or int(job.get("attempts") or 0) < MAX_ATTEMPTS
    ]
    return {"refreshed": [], "busy": False, "failed": coins, "returncode": code}


def watch(
    api,
    interval: int = 60,
    once: bool = False,
    settle_sec: float | None = None,
    horizon_min: float | None = None,
    sleep=time.sleep,
    runner=None,
    now=None,
    state_path: Path | None = None,
    limit: int = 100,
) -> dict:
    """Poll closed trades and refresh coins whose archive jobs are due."""
    settle = settle_default() if settle_sec is None else float(settle_sec)
    horizon = horizon_default() if horizon_min is None else float(horizon_min)
    runner = runner or (lambda coins: archive_runner(coins, lock_wait=0))
    path = Path(state_path) if state_path else STATE_PATH
    interval = max(1, int(interval))
    limit = max(1, int(limit))
    clock = now or _now
    while True:
        moment = clock()
        state = load_state(path)
        added: list[dict] = []
        try:
            # order_by_id false: the bot returns the most recently closed trades.
            # The default (true) is ascending id, so a limit would return the oldest.
            payload = api.trades(limit=limit, order_by_id=False)
        except Exception as exc:
            print(f"archive-watch api error: {exc}", flush=True)
            payload = None
        if isinstance(payload, dict):
            rows = payload.get("trades") or []
            added = discover(rows, state, moment, settle, horizon)
            for job in added:
                print(
                    f"archive-watch scheduled {job['coin']} trade {job['trade_id']} "
                    f"{job['kind']} due {job['due']}",
                    flush=True,
                )
        save_state(state, path)
        result = run_due(state, moment, runner)
        save_state(state, path)
        if result.get("busy"):
            pending = len(due_jobs(state, moment))
            print(f"archive-watch busy, {pending} job(s) still due", flush=True)
        elif result.get("refreshed"):
            print(
                "archive-watch refreshed " + ",".join(result["refreshed"]),
                flush=True,
            )
        elif result.get("failed"):
            print(
                "archive-watch refresh failed " + ",".join(result["failed"]),
                flush=True,
            )
        summary = {
            "added": added,
            "result": result,
            "pending": len(state.get("jobs") or []),
        }
        if once:
            return summary
        sleep(interval)
