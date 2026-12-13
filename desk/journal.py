"""Append-only decision journal for the desk (JSONL)."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_cycle_id() -> str:
    return uuid.uuid4().hex[:12]


@dataclass(frozen=True)
class JournalEntry:
    ts: str
    cycle_id: str
    stage: str
    status: str
    pair: str | None = None
    side: str | None = None
    payload: dict | None = None


class DecisionJournal:
    def __init__(self, path: Path):
        self.path = Path(path)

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
        )
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(asdict(entry), ensure_ascii=True) + "\n")
        return entry

    def read(self, limit: int | None = None) -> list[dict]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()
        entries = [json.loads(line) for line in lines if line.strip()]
        return entries[-limit:] if limit else entries
