"""Append-only decision journal for the desk (JSONL) with Pacific-day archives.

The active file stays small and fast: complete Pacific days are archived once
the active journal passes the line threshold, and a rules-version change can
archive older rows immediately. Archives live beside the active journal under
``archive/`` and follow ``journal_NNNN_vX_YYYYMMDD-YYYYMMDD.jsonl``.

Writes and rotations share ``.journal.lock``. Rotation also refuses to run
while a live ``cycle.lock`` exists, writes through temp files with atomic
replace, verifies line counts and SHA-256 hashes, and leaves a recovery
marker until the transaction commits. The first rotation also keeps a
one-time copy of the original journal.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import uuid
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterator
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")
# Rules generation. Bump for entry/exit/stop/risk logic, decision rules or a
# major bug fix; historical rows without a version count as v1.
CURRENT_RULES_VERSION = 10
RULES_VERSION_NOTES = {
    2: "BE lock slippage cushion + Trail armed label fix (2026-12-23 18:58:57 PST restart)",
    3: "Fade skip + full-candle signal flip delay + exchange max leverage cap (2026-12-25)",
    4: (
        "Backtest PF/Sharpe + Monte Carlo/walk-forward gate + paginated funding "
        "history + deterministic scout JSON repair (2026-12-27)"
    ),
    5: (
        "Deterministic entry guard: fresh 1m snapshot or reject + mark within/near "
        "entry zone + mark and snapshot age in committee prompt and trade_context "
        "(2026-12-27, KAITO #50 follow-up)"
    ),
    6: (
        "Pre-execute entry guard: fresh 1m snapshot + zone drift + target reward "
        "rechecked immediately before forceenter (2026-12-28, STRK #58 follow-up)"
    ),
    7: (
        "BE lock slippage cushion widened from 0.05% to 0.15% "
        "(2026-12-29, HYPE #60 stop-overshoot follow-up)"
    ),
    8: (
        "BE lock includes accrued funding cost per unit, capped inside the "
        "0.5R excursion (2026-12-30, SUPER #65 follow-up)"
    ),
    9: (
        "Freshness gap closed: 1m snapshot age is measured from the last "
        "closed bar, default max age lowered from 10 to 2 minutes with a "
        "per-coin refresh before technician/execute, and trade_context "
        "records the pre-execute mark next to fill open_rate "
        "(2026-12-30, UNI #68 follow-up)"
    ),
    10: (
        "Technician first target >= 1R from entry-zone midpoint with no "
        "repo/code tools, and fail-closed 25-key backtester output contract "
        "validation (2027-01-01)"
    ),
}
ARCHIVE_THRESHOLD_LINES = 2500
ARCHIVE_DIR_NAME = "archive"
ARCHIVE_RE = re.compile(r"^journal_(\d{4,})_v(\d+)_(\d{8})-(\d{8})\.jsonl$")
BACKUP_FILENAME = "journal.pre-rotation.bak"
JOURNAL_LOCK_NAME = ".journal.lock"
ROTATION_MARKER_NAME = ".journal.rotation.json"
CYCLE_LOCK_NAME = "cycle.lock"
CYCLE_LOCK_STALE_SEC = 90 * 60
JOURNAL_LOCK_STALE_SEC = 5 * 60
JOURNAL_LOCK_TIMEOUT_SEC = 30.0
REQUIRED_ENTRY_KEYS = ("ts", "cycle_id", "stage", "status")


class JournalError(Exception):
    """Base error for journal locking, formatting or rotation."""


class JournalLockedError(JournalError):
    """The journal lock is busy or a live desk cycle owns cycle.lock."""


class JournalFormatError(JournalError):
    """A journal line is not valid JSONL / expected entry shape."""


class JournalRecoveryError(JournalError):
    """A rotation marker could not be completed or rolled back safely."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_cycle_id() -> str:
    return uuid.uuid4().hex[:12]


def parse_ts(value) -> datetime:
    if isinstance(value, datetime):
        stamp = value
    else:
        text = str(value or "").strip()
        if not text:
            raise ValueError("missing timestamp")
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        stamp = datetime.fromisoformat(text)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc)


def pacific_date(value) -> date:
    return parse_ts(value).astimezone(PACIFIC).date()


def entry_rules_version(entry: dict) -> int:
    """Rules version for a row; missing version counts as v1."""
    raw = entry.get("rules_version")
    if raw is None and "version" in entry:
        raw = entry.get("version")
    if raw is None or raw == "":
        return 1
    if isinstance(raw, bool):
        raise ValueError("invalid rules_version")
    if isinstance(raw, int):
        value = raw
    elif isinstance(raw, float) and raw.is_integer():
        value = int(raw)
    elif isinstance(raw, str) and raw.strip().isdigit():
        value = int(raw.strip())
    else:
        raise ValueError(f"invalid rules_version: {raw!r}")
    if value < 1:
        raise ValueError(f"invalid rules_version: {raw!r}")
    return value


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_sync(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def _unlink_quiet(path: Path | None) -> None:
    if path is None:
        return
    try:
        path.unlink()
    except OSError:
        pass


def _read_json_lines(path: Path) -> list[dict]:
    if not path.exists():
        return []
    entries: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entries.append(json.loads(line))
    return entries


@contextmanager
def _journal_lock(path: Path, timeout: float = JOURNAL_LOCK_TIMEOUT_SEC):
    """Exclusive lock shared by appends and rotations (O_EXCL lock file)."""
    directory = Path(path).parent
    directory.mkdir(parents=True, exist_ok=True)
    lock = directory / JOURNAL_LOCK_NAME
    token = uuid.uuid4().hex
    deadline = time.monotonic() + timeout
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                age = time.time() - lock.stat().st_mtime
            except OSError:
                age = 0.0
            if age > JOURNAL_LOCK_STALE_SEC:
                try:
                    lock.unlink()
                except OSError:
                    pass
                continue
            if time.monotonic() >= deadline:
                raise JournalLockedError(f"journal lock busy: {lock}")
            time.sleep(0.05)
            continue
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(
                    json.dumps(
                        {"pid": os.getpid(), "ts": utc_now(), "token": token}
                    )
                )
        except Exception:
            _unlink_quiet(lock)
            raise
        break
    try:
        yield lock
    finally:
        try:
            content = lock.read_text(encoding="utf-8")
        except OSError:
            content = ""
        if token in content:
            _unlink_quiet(lock)


@dataclass(frozen=True)
class JournalEntry:
    ts: str
    cycle_id: str
    stage: str
    status: str
    pair: str | None = None
    side: str | None = None
    payload: dict | None = None
    rules_version: int = 1


class DecisionJournal:
    def __init__(
        self,
        path: Path,
        *,
        rules_version: int | None = None,
        threshold: int = ARCHIVE_THRESHOLD_LINES,
    ):
        self.path = Path(path)
        version = CURRENT_RULES_VERSION if rules_version is None else rules_version
        if isinstance(version, bool) or not isinstance(version, int) or version < 1:
            raise ValueError("rules_version must be a positive integer")
        self.rules_version = version
        self.threshold = int(threshold)

    # -- paths -------------------------------------------------------------
    @property
    def archive_dir(self) -> Path:
        return self.path.parent / ARCHIVE_DIR_NAME

    @property
    def lock_path(self) -> Path:
        return self.path.parent / JOURNAL_LOCK_NAME

    @property
    def cycle_lock_path(self) -> Path:
        return self.path.parent / CYCLE_LOCK_NAME

    @property
    def marker_path(self) -> Path:
        return self.path.parent / ROTATION_MARKER_NAME

    @property
    def backup_path(self) -> Path:
        return self.archive_dir / BACKUP_FILENAME

    # -- append / read -----------------------------------------------------
    def append(
        self,
        *,
        cycle_id: str,
        stage: str,
        status: str,
        pair: str | None = None,
        side: str | None = None,
        payload: dict | None = None,
    ) -> JournalEntry:
        entry = JournalEntry(
            ts=utc_now(),
            cycle_id=cycle_id,
            stage=stage,
            status=status,
            pair=pair,
            side=side,
            payload=payload,
            rules_version=self.rules_version,
        )
        with _journal_lock(self.path):
            if self.marker_path.exists():
                self._recover_locked()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(asdict(entry), ensure_ascii=True) + "\n")
        return entry

    def _read_active(self) -> list[dict]:
        return _read_json_lines(self.path)

    def _archive_files(self) -> list[dict]:
        directory = self.archive_dir
        if not directory.exists():
            return []
        found: list[dict] = []
        for entry in directory.iterdir():
            if not entry.is_file():
                continue
            match = ARCHIVE_RE.match(entry.name)
            if not match:
                continue
            sequence = int(match.group(1))
            version = int(match.group(2))
            start = datetime.strptime(match.group(3), "%Y%m%d").date()
            end = datetime.strptime(match.group(4), "%Y%m%d").date()
            found.append(
                {
                    "name": entry.name,
                    "path": entry,
                    "sequence": sequence,
                    "version": version,
                    "start_date": start.isoformat(),
                    "end_date": end.isoformat(),
                    "start_compact": match.group(3),
                    "end_compact": match.group(4),
                }
            )
        found.sort(key=lambda item: (item["sequence"], item["name"]))
        return found

    def archives(self) -> list[dict]:
        """List archive files with name metadata, line count and size."""
        result: list[dict] = []
        for meta in self._archive_files():
            path: Path = meta["path"]
            try:
                lines = sum(
                    1 for line in path.read_text(encoding="utf-8").splitlines()
                    if line.strip()
                )
            except (OSError, UnicodeDecodeError):
                lines = 0
            result.append(
                {
                    "name": meta["name"],
                    "path": str(path),
                    "sequence": meta["sequence"],
                    "version": meta["version"],
                    "start_date": meta["start_date"],
                    "end_date": meta["end_date"],
                    "start": meta["start_compact"],
                    "end": meta["end_compact"],
                    "lines": lines,
                    "bytes": path.stat().st_size if path.exists() else 0,
                }
            )
        return result

    def iter_entries(self, include_archive: bool = False) -> Iterator[dict]:
        """Yield entries oldest to newest; archives first when requested."""
        if include_archive:
            for meta in self._archive_files():
                for entry in _read_json_lines(meta["path"]):
                    yield entry
        for entry in self._read_active():
            yield entry

    def _recent_with_archive(self, limit: int) -> list[dict]:
        """Last N entries, falling back into archives when active is short."""
        active = self._read_active()
        if len(active) >= limit:
            return active[-limit:]
        needed = limit - len(active)
        chunks: list[list[dict]] = []
        for meta in reversed(self._archive_files()):
            entries = _read_json_lines(meta["path"])
            if not entries:
                continue
            take = entries[-needed:] if len(entries) > needed else entries
            chunks.append(take)
            needed -= len(take)
            if needed <= 0:
                break
        combined: list[dict] = []
        for chunk in reversed(chunks):
            combined.extend(chunk)
        combined.extend(active)
        return combined[-limit:]

    def read(
        self,
        limit: int | None = None,
        include_archive: bool = False,
    ) -> list[dict]:
        if include_archive:
            entries = list(self.iter_entries(include_archive=True))
            return entries[-limit:] if limit else entries
        if limit:
            return self._recent_with_archive(limit)
        return self._read_active()

    # -- rotation ----------------------------------------------------------
    def _cycle_lock_live(self) -> bool:
        lock = self.cycle_lock_path
        try:
            age = time.time() - lock.stat().st_mtime
        except OSError:
            return False
        return age < CYCLE_LOCK_STALE_SEC

    def _parse_active(self) -> tuple[bytes, list[dict]]:
        """Return raw bytes and parsed line records (strict)."""
        if not self.path.exists():
            return b"", []
        raw = self.path.read_bytes()
        if not raw:
            return raw, []
        parts = raw.split(b"\n")
        if raw.endswith(b"\n"):
            parts = parts[:-1]
        records: list[dict] = []
        for index, raw_line in enumerate(parts, 1):
            line = raw_line[:-1] if raw_line.endswith(b"\r") else raw_line
            if not line.strip():
                raise JournalFormatError(f"blank line {index} in {self.path}")
            try:
                text = line.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise JournalFormatError(
                    f"line {index} is not UTF-8: {exc}"
                ) from exc
            try:
                entry = json.loads(text)
            except json.JSONDecodeError as exc:
                raise JournalFormatError(
                    f"line {index} is not valid JSON: {exc.msg}"
                ) from exc
            if not isinstance(entry, dict):
                raise JournalFormatError(f"line {index} is not a JSON object")
            try:
                stamp = parse_ts(entry.get("ts"))
            except (TypeError, ValueError) as exc:
                raise JournalFormatError(
                    f"line {index} has invalid timestamp: {exc}"
                ) from exc
            try:
                version = entry_rules_version(entry)
            except ValueError as exc:
                raise JournalFormatError(f"line {index}: {exc}") from exc
            normalized = line + b"\n"
            records.append(
                {
                    "index": index,
                    "entry": entry,
                    "version": version,
                    "ts": stamp,
                    "pt_date": stamp.astimezone(PACIFIC).date(),
                    "cycle_id": str(entry.get("cycle_id") or ""),
                    "raw": normalized,
                    "sha256": _sha256(normalized),
                }
            )
        return raw, records

    @staticmethod
    def _line_blocks(records: list[dict]) -> list[list[int]]:
        """Group line indices into cycle blocks so a cycle is never split."""
        order: list[tuple[str, object]] = []
        blocks: dict[tuple[str, object], list[int]] = {}
        for position, record in enumerate(records):
            cycle_id = record["cycle_id"]
            key: tuple[str, object] = (
                ("cycle", cycle_id) if cycle_id else ("line", position)
            )
            if key not in blocks:
                blocks[key] = []
                order.append(key)
            blocks[key].append(position)
        return [blocks[key] for key in order]

    def _next_sequence(self) -> int:
        files = self._archive_files()
        if not files:
            return 1
        return max(item["sequence"] for item in files) + 1

    def _plan_rotation(
        self,
        records: list[dict],
        *,
        reason: str,
        force: bool,
        today: date,
    ) -> dict:
        if not records:
            return {"status": "noop", "message": "journal is empty", "batches": [], "remaining": []}
        if reason not in ("threshold", "rules"):
            raise ValueError(f"unknown rotation reason: {reason}")
        if reason == "threshold" and len(records) <= self.threshold and not force:
            return {
                "status": "noop",
                "message": (
                    f"{len(records)} lines is at or below the {self.threshold}-line threshold"
                ),
                "batches": [],
                "remaining": list(range(len(records))),
            }

        blocks = self._line_blocks(records)
        selected: set[int] = set()
        if reason == "threshold":
            for block in blocks:
                versions = {records[pos]["version"] for pos in block}
                if len(versions) != 1:
                    continue
                if all(records[pos]["pt_date"] < today for pos in block):
                    selected.update(block)
            if not selected:
                return {
                    "status": "noop",
                    "message": "no complete prior Pacific day is ready to archive",
                    "batches": [],
                    "remaining": list(range(len(records))),
                }
        else:
            for block in blocks:
                versions = {records[pos]["version"] for pos in block}
                if len(versions) != 1:
                    continue
                if records[block[0]]["version"] < self.rules_version:
                    selected.update(block)
            if not selected:
                if not force:
                    return {
                        "status": "noop",
                        "message": (
                            f"no rows older than rules version v{self.rules_version}"
                        ),
                        "batches": [],
                        "remaining": list(range(len(records))),
                    }
                # Forced rules rotation falls back to complete prior PT days.
                for block in blocks:
                    versions = {records[pos]["version"] for pos in block}
                    if len(versions) == 1 and all(
                        records[pos]["pt_date"] < today for pos in block
                    ):
                        selected.update(block)
                if not selected:
                    return {
                        "status": "noop",
                        "message": "no eligible rows to archive",
                        "batches": [],
                        "remaining": list(range(len(records))),
                    }

        # Group selected rows by rules version, preserving original order.
        by_version: dict[int, list[int]] = {}
        for pos, record in enumerate(records):
            if pos in selected:
                by_version.setdefault(record["version"], []).append(pos)
        grouped = sorted(
            by_version.items(), key=lambda item: min(item[1])
        )
        next_sequence = self._next_sequence()
        batches: list[dict] = []
        for offset, (version, positions) in enumerate(grouped):
            batch_records = [records[pos] for pos in positions]
            start_date = min(record["pt_date"] for record in batch_records)
            end_date = max(record["pt_date"] for record in batch_records)
            sequence = next_sequence + offset
            name = (
                f"journal_{sequence:04d}_v{version}_"
                f"{start_date:%Y%m%d}-{end_date:%Y%m%d}.jsonl"
            )
            data = b"".join(record["raw"] for record in batch_records)
            batches.append(
                {
                    "name": name,
                    "sequence": sequence,
                    "version": version,
                    "start_date": start_date.isoformat(),
                    "end_date": end_date.isoformat(),
                    "positions": positions,
                    "lines": len(batch_records),
                    "bytes": len(data),
                    "data": data,
                    "sha256": _sha256(data),
                }
            )
        remaining = [pos for pos in range(len(records)) if pos not in selected]
        remaining_data = b"".join(records[pos]["raw"] for pos in remaining)
        old_data = b"".join(record["raw"] for record in records)
        return {
            "status": "planned",
            "reason": reason,
            "message": f"archive {len(selected)} rows in {len(batches)} file(s)",
            "batches": batches,
            "remaining": remaining,
            "remaining_data": remaining_data,
            "old_data": old_data,
            "old_count": len(records),
            "old_sha256": _sha256(old_data),
            "new_count": len(remaining),
            "new_sha256": _sha256(remaining_data),
            "today": today.isoformat(),
        }

    @staticmethod
    def _public_batches(batches: list[dict]) -> list[dict]:
        return [
            {
                key: batch[key]
                for key in (
                    "name",
                    "sequence",
                    "version",
                    "start_date",
                    "end_date",
                    "lines",
                    "bytes",
                    "sha256",
                )
            }
            for batch in batches
        ]

    def rotate(
        self,
        *,
        dry_run: bool = False,
        reason: str = "threshold",
        force: bool = False,
        now: datetime | None = None,
    ) -> dict:
        """Rotate eligible journal rows into versioned archives.

        ``reason='threshold'`` archives complete prior Pacific days when the
        active file is over the line threshold (or always with ``force``).
        ``reason='rules'`` archives rows from older rules versions, including
        any on the current Pacific day (with ``force`` it also falls back to
        complete prior days). Dry runs report the plan without writing.
        """
        if reason not in ("threshold", "rules"):
            raise ValueError(f"unknown rotation reason: {reason}")
        stamp = now or datetime.now(timezone.utc)
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        today = stamp.astimezone(PACIFIC).date()
        with _journal_lock(self.path):
            if self.marker_path.exists():
                if dry_run:
                    raise JournalRecoveryError(
                        f"pending rotation marker {self.marker_path}; "
                        "run `journal rotate` to recover"
                    )
                self._recover_locked()
            if self._cycle_lock_live():
                raise JournalLockedError(
                    f"live cycle lock exists ({self.cycle_lock_path}); "
                    "refusing journal rotation while a desk cycle is running"
                )
            raw, records = self._parse_active()
            plan = self._plan_rotation(
                records, reason=reason, force=force, today=today
            )
            result = {
                "ok": True,
                "rotated": False,
                "dry_run": bool(dry_run),
                "reason": reason,
                "force": bool(force),
                "status": plan["status"],
                "message": plan["message"],
                "archives": self._public_batches(plan["batches"]),
                "backup": str(self.backup_path),
                "before": {
                    "lines": len(records),
                    "bytes": len(raw),
                    "sha256": _sha256(raw),
                },
                "active": {
                    "lines": plan.get("new_count", len(records)),
                    "bytes": len(plan.get("remaining_data", raw)),
                    "sha256": plan.get(
                        "new_sha256", _sha256(raw)
                    ),
                },
            }
            if plan["status"] != "planned":
                return result
            if dry_run:
                result["status"] = "dry_run"
                result["would_rotate"] = True
                result["old_sha256"] = plan["old_sha256"]
                result["new_sha256"] = plan["new_sha256"]
                return result

            self._execute_plan(plan, raw)
            result["rotated"] = True
            result["status"] = "rotated"
            result["verified"] = True
            result["old_sha256"] = plan["old_sha256"]
            result["new_sha256"] = plan["new_sha256"]
            return result

    def _write_marker(self, marker: dict, token: str) -> None:
        temp = self.path.parent / f"{ROTATION_MARKER_NAME}.{token}.tmp"
        data = json.dumps(marker, indent=2, ensure_ascii=True).encode("utf-8")
        _write_sync(temp, data)
        os.replace(temp, self.marker_path)

    def _execute_plan(self, plan: dict, raw: bytes) -> None:
        token = uuid.uuid4().hex
        self.archive_dir.mkdir(parents=True, exist_ok=True)
        backup_created = False
        temps: list[Path] = []
        marker_written = False
        try:
            if not self.backup_path.exists():
                backup_tmp = self.archive_dir / f".{BACKUP_FILENAME}.{token}.tmp"
                temps.append(backup_tmp)
                _write_sync(backup_tmp, raw)
                if not self.backup_path.exists():
                    os.replace(backup_tmp, self.backup_path)
                    backup_created = True
                else:
                    _unlink_quiet(backup_tmp)

            old_tmp = self.path.parent / f".{self.path.name}.old.{token}.tmp"
            new_tmp = self.path.parent / f".{self.path.name}.new.{token}.tmp"
            temps.extend([old_tmp, new_tmp])
            _write_sync(old_tmp, raw)
            _write_sync(new_tmp, plan["remaining_data"])
            if _sha256(new_tmp.read_bytes()) != plan["new_sha256"]:
                raise JournalError("new active journal temp failed hash verification")

            marker_archives: list[dict] = []
            for batch in plan["batches"]:
                final = self.archive_dir / batch["name"]
                if final.exists():
                    raise JournalError(
                        f"archive already exists, refusing to overwrite: {final}"
                    )
                temp = self.archive_dir / f".{batch['name']}.{token}.tmp"
                temps.append(temp)
                _write_sync(temp, batch["data"])
                written = temp.read_bytes()
                if len(written) != batch["bytes"] or _sha256(written) != batch["sha256"]:
                    raise JournalError(
                        f"archive temp failed verification: {batch['name']}"
                    )
                marker_archives.append(
                    {
                        "name": batch["name"],
                        "path": str(final),
                        "tmp": str(temp),
                        "lines": batch["lines"],
                        "bytes": batch["bytes"],
                        "sha256": batch["sha256"],
                    }
                )
            if plan["old_count"] != plan["new_count"] + sum(
                batch["lines"] for batch in plan["batches"]
            ):
                raise JournalError("rotation plan lost or duplicated lines")

            marker = {
                "version": 1,
                "created_at": utc_now(),
                "reason": plan.get("reason", "threshold"),
                "journal": str(self.path.resolve()),
                "old_active": {
                    "path": str(old_tmp),
                    "bytes": len(raw),
                    "sha256": _sha256(raw),
                    "lines": plan["old_count"],
                },
                "new_active": {
                    "path": str(self.path),
                    "tmp": str(new_tmp),
                    "lines": plan["new_count"],
                    "bytes": len(plan["remaining_data"]),
                    "sha256": plan["new_sha256"],
                },
                "archives": marker_archives,
                "phase": "prepared",
            }
            self._write_marker(marker, token)
            marker_written = True
            for item in marker_archives:
                os.replace(item["tmp"], item["path"])
            os.replace(new_tmp, self.path)
            # Verify the committed files before dropping the recovery marker.
            for item in marker_archives:
                data = Path(item["path"]).read_bytes()
                if len(data) != item["bytes"] or _sha256(data) != item["sha256"]:
                    raise JournalError(
                        f"committed archive failed verification: {item['name']}"
                    )
            active = self.path.read_bytes()
            if _sha256(active) != plan["new_sha256"]:
                raise JournalError("committed active journal failed hash verification")
            if plan["new_count"] != sum(
                1 for line in active.splitlines() if line.strip()
            ):
                raise JournalError("committed active journal failed line-count verification")
            _unlink_quiet(old_tmp)
            _unlink_quiet(self.marker_path)
            return
        except Exception as exc:
            if marker_written and self.marker_path.exists():
                try:
                    recovery = self._recover_locked()
                except Exception as recovery_exc:
                    raise JournalRecoveryError(
                        f"rotation failed ({exc}); recovery pending: {recovery_exc}"
                    ) from exc
                if recovery and recovery.get("action") == "completed":
                    return
                raise JournalError(f"rotation failed and was rolled back: {exc}") from exc
            for temp in temps:
                _unlink_quiet(temp)
            raise

    def recover(self) -> dict | None:
        """Finish or roll back an interrupted rotation if a marker exists."""
        with _journal_lock(self.path):
            return self._recover_locked()

    def _file_matches(self, path_value, sha256: str) -> bool:
        if not path_value or not sha256:
            return False
        path = Path(path_value)
        try:
            return _sha256(path.read_bytes()) == sha256
        except OSError:
            return False

    def _cleanup_marker_temps(self, marker: dict) -> None:
        for item in marker.get("archives") or []:
            _unlink_quiet(Path(item.get("tmp"))) if item.get("tmp") else None
        new_active = marker.get("new_active") or {}
        if new_active.get("tmp"):
            _unlink_quiet(Path(new_active["tmp"]))
        old_active = marker.get("old_active") or {}
        if old_active.get("path"):
            _unlink_quiet(Path(old_active["path"]))
        _unlink_quiet(self.marker_path)

    def _recover_locked(self) -> dict | None:
        marker_path = self.marker_path
        if not marker_path.exists():
            return None
        try:
            marker = json.loads(marker_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise JournalRecoveryError(
                f"cannot read rotation marker {marker_path}: {exc}"
            ) from exc
        if not isinstance(marker, dict):
            raise JournalRecoveryError(f"invalid rotation marker: {marker_path}")
        archives = marker.get("archives") or []
        new_active = marker.get("new_active") or {}
        old_active = marker.get("old_active") or {}
        journal_path = new_active.get("path") or str(self.path)

        archive_state: list[tuple[bool, bool]] = []
        can_forward = True
        for item in archives:
            final_ok = self._file_matches(item.get("path"), item.get("sha256"))
            tmp_ok = self._file_matches(item.get("tmp"), item.get("sha256"))
            archive_state.append((final_ok, tmp_ok))
            if not (final_ok or tmp_ok):
                can_forward = False
        new_final_ok = self._file_matches(journal_path, new_active.get("sha256"))
        new_tmp_ok = self._file_matches(new_active.get("tmp"), new_active.get("sha256"))
        if not (new_final_ok or new_tmp_ok):
            can_forward = False

        if can_forward:
            for item, (final_ok, _tmp_ok) in zip(archives, archive_state):
                if not final_ok:
                    os.replace(item["tmp"], item["path"])
                if not self._file_matches(item["path"], item["sha256"]):
                    raise JournalRecoveryError(
                        f"recovery failed verification for {item.get('name')}"
                    )
            if not new_final_ok:
                os.replace(new_active["tmp"], journal_path)
            if not self._file_matches(journal_path, new_active.get("sha256")):
                raise JournalRecoveryError(
                    "recovery failed verification for active journal"
                )
            self._cleanup_marker_temps(marker)
            return {"action": "completed", "marker": str(marker_path)}

        # Roll back to the prior active journal and remove new archive files.
        old_sha = old_active.get("sha256")
        old_rollback = old_active.get("path")
        active_is_old = self._file_matches(journal_path, old_sha)
        if not active_is_old:
            if not self._file_matches(old_rollback, old_sha):
                raise JournalRecoveryError(
                    "cannot roll back rotation: prior active copy is missing"
                )
            data = Path(old_rollback).read_bytes()
            restore_tmp = self.path.parent / f".{self.path.name}.restore.{uuid.uuid4().hex}.tmp"
            _write_sync(restore_tmp, data)
            os.replace(restore_tmp, journal_path)
            if not self._file_matches(journal_path, old_sha):
                raise JournalRecoveryError(
                    "cannot roll back rotation: restored active hash mismatch"
                )
        for item in archives:
            for key in ("path", "tmp"):
                value = item.get(key)
                if value:
                    _unlink_quiet(Path(value))
        removed = [str(item.get("name")) for item in archives]
        self._cleanup_marker_temps(marker)
        return {
            "action": "rolled_back",
            "archives_removed": removed,
            "marker": str(marker_path),
        }

    # -- integrity check ---------------------------------------------------
    def _inspect_file(
        self,
        path: Path,
        *,
        expected_version: int | None = None,
        expected_start: date | None = None,
        expected_end: date | None = None,
    ) -> dict:
        info: dict = {
            "path": str(path),
            "exists": path.exists(),
            "lines": 0,
            "bytes": 0,
            "sha256": "",
            "versions": {},
            "first_ts": None,
            "last_ts": None,
            "errors": [],
            "warnings": [],
        }
        if not path.exists():
            return info
        raw = path.read_bytes()
        info["bytes"] = len(raw)
        info["sha256"] = _sha256(raw)
        if not raw:
            return info
        parts = raw.split(b"\n")
        if raw.endswith(b"\n"):
            parts = parts[:-1]
        previous_ts: datetime | None = None
        first_ts: datetime | None = None
        last_ts: datetime | None = None
        versions: dict[str, int] = {}
        for index, raw_line in enumerate(parts, 1):
            line = raw_line[:-1] if raw_line.endswith(b"\r") else raw_line
            if not line.strip():
                info["errors"].append(f"{path.name}:{index}: blank line")
                continue
            try:
                entry = json.loads(line.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                info["errors"].append(f"{path.name}:{index}: invalid JSON ({exc})")
                continue
            if not isinstance(entry, dict):
                info["errors"].append(f"{path.name}:{index}: not a JSON object")
                continue
            info["lines"] += 1
            try:
                version = entry_rules_version(entry)
            except ValueError as exc:
                info["errors"].append(f"{path.name}:{index}: {exc}")
                version = None
            if version is not None:
                key = str(version)
                versions[key] = versions.get(key, 0) + 1
                if expected_version is not None and version != expected_version:
                    info["errors"].append(
                        f"{path.name}:{index}: rules v{version} in v{expected_version} archive"
                    )
            try:
                stamp = parse_ts(entry.get("ts"))
            except (TypeError, ValueError) as exc:
                info["errors"].append(f"{path.name}:{index}: invalid timestamp ({exc})")
                continue
            if first_ts is None:
                first_ts = stamp
            if previous_ts is not None and stamp < previous_ts:
                info["errors"].append(
                    f"{path.name}:{index}: timestamp goes backwards"
                )
            previous_ts = stamp
            last_ts = stamp
            local_date = stamp.astimezone(PACIFIC).date()
            if expected_start is not None and local_date < expected_start:
                info["errors"].append(
                    f"{path.name}:{index}: Pacific date {local_date} before archive start"
                )
            if expected_end is not None and local_date > expected_end:
                info["errors"].append(
                    f"{path.name}:{index}: Pacific date {local_date} after archive end"
                )
        info["versions"] = versions
        info["first_ts"] = first_ts.isoformat() if first_ts else None
        info["last_ts"] = last_ts.isoformat() if last_ts else None
        info["_first_dt"] = first_ts
        info["_last_dt"] = last_ts
        return info

    def check(self, include_archive: bool = False) -> dict:
        """Validate active JSONL plus archives/sequence/date continuity."""
        result: dict = {
            "ok": True,
            "current_rules_version": self.rules_version,
            "journal": str(self.path),
            "archive_dir": str(self.archive_dir),
            "active": None,
            "archives": [],
            "errors": [],
            "warnings": [],
        }
        active = self._inspect_file(self.path)
        result["active"] = {
            key: value for key, value in active.items() if not key.startswith("_")
        }
        result["errors"].extend(active["errors"])
        if self.marker_path.exists():
            result["errors"].append(
                f"pending rotation marker exists: {self.marker_path}"
            )
        if not include_archive:
            result["ok"] = not result["errors"]
            return result

        directory = self.archive_dir
        if directory.exists():
            for path in sorted(directory.iterdir()):
                if not path.is_file():
                    continue
                if path.name.startswith(".") or path.name == BACKUP_FILENAME:
                    continue
                if path.name.endswith(".tmp"):
                    result["warnings"].append(f"leftover temp file: {path.name}")
                    continue
                if not ARCHIVE_RE.match(path.name):
                    if path.name.endswith(".jsonl"):
                        result["errors"].append(
                            f"invalid archive filename: {path.name}"
                        )
                    continue
        archive_files = self._archive_files()
        totals_versions: dict[str, int] = {}
        previous_seq = 0
        previous_last: datetime | None = None
        for meta in archive_files:
            path: Path = meta["path"]
            if meta["sequence"] == previous_seq:
                result["errors"].append(
                    f"duplicate archive sequence {meta['sequence']}: {path.name}"
                )
            if meta["sequence"] != previous_seq + 1:
                result["errors"].append(
                    f"archive sequence gap/order: expected "
                    f"{previous_seq + 1:04d}, found {meta['sequence']:04d} ({path.name})"
                )
            previous_seq = meta["sequence"]
            start = date.fromisoformat(meta["start_date"])
            end = date.fromisoformat(meta["end_date"])
            if start > end:
                result["errors"].append(
                    f"{path.name}: archive start date is after end date"
                )
            inspected = self._inspect_file(
                path,
                expected_version=meta["version"],
                expected_start=start,
                expected_end=end,
            )
            if inspected["lines"] == 0:
                inspected["errors"].append(f"{path.name}: archive is empty")
            first_dt = inspected.get("_first_dt")
            last_dt = inspected.get("_last_dt")
            if first_dt is not None:
                first_date = first_dt.astimezone(PACIFIC).date()
                if first_date != start:
                    inspected["errors"].append(
                        f"{path.name}: first entry date {first_date} != filename start {start}"
                    )
            if last_dt is not None:
                last_date = last_dt.astimezone(PACIFIC).date()
                if last_date != end:
                    inspected["errors"].append(
                        f"{path.name}: last entry date {last_date} != filename end {end}"
                    )
            if previous_last is not None and first_dt is not None and first_dt < previous_last:
                inspected["errors"].append(
                    f"{path.name}: first timestamp precedes prior archive's last timestamp"
                )
            if last_dt is not None:
                previous_last = last_dt
            for key, count in inspected["versions"].items():
                totals_versions[key] = totals_versions.get(key, 0) + count
            archive_info = {
                key: value for key, value in inspected.items() if not key.startswith("_")
            }
            archive_info.update(
                {
                    "name": meta["name"],
                    "sequence": meta["sequence"],
                    "version": meta["version"],
                    "start_date": meta["start_date"],
                    "end_date": meta["end_date"],
                }
            )
            result["archives"].append(archive_info)
            result["errors"].extend(inspected["errors"])
            result["warnings"].extend(inspected["warnings"])
        for key, count in (active.get("versions") or {}).items():
            totals_versions[key] = totals_versions.get(key, 0) + count
        if archive_files:
            last_archive_last = result["archives"][-1].get("last_ts")
            active_first = active.get("_first_dt")
            if last_archive_last and active_first is not None:
                if active_first < parse_ts(last_archive_last):
                    result["errors"].append(
                        "active journal starts before the last archive ends"
                    )
        result["totals"] = {
            "lines": (active.get("lines") or 0)
            + sum(item.get("lines") or 0 for item in result["archives"]),
            "versions": totals_versions,
        }
        result["backup_exists"] = self.backup_path.exists()
        result["backup"] = str(self.backup_path)
        result["ok"] = not result["errors"]
        return result


__all__ = [
    "ARCHIVE_THRESHOLD_LINES",
    "CURRENT_RULES_VERSION",
    "DecisionJournal",
    "JournalEntry",
    "JournalError",
    "JournalFormatError",
    "JournalLockedError",
    "JournalRecoveryError",
    "RULES_VERSION_NOTES",
    "entry_rules_version",
    "new_cycle_id",
    "pacific_date",
    "parse_ts",
    "utc_now",
]
