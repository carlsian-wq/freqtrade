"""Small persisted desk state: daily loss lock, cooldowns and close sync.

The journal is append-only history; this file is the mutable bookkeeping that
must survive restarts - a restart must never bypass the daily loss lock or
forget which trades were already synced. Equity comes from the bot API, so
the lock reacts to realized PnL only (the same caveat the reference engines
have). Written atomically so a dashboard reading it never sees half a file.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STATE_PATH = ROOT / "user_data" / "desk" / "desk_state.json"


def utc_today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


@dataclass
class DeskState:
    day: str = ""
    day_start_equity: float = 0.0
    daily_locked: bool = False
    resume_requested: bool = False

    @classmethod
    def load(cls, path: Path = DEFAULT_STATE_PATH) -> "DeskState":
        path = Path(path)
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return cls()
        known = {
            field: data[field] for field in cls.__dataclass_fields__ if field in data
        }
        return cls(**known)

    def save(self, path: Path = DEFAULT_STATE_PATH) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        tmp.replace(path)

    def roll_day(self, equity: float, today: str | None = None) -> None:
        """Reset the daily baseline on a UTC date change (never on restart)."""
        today = today or utc_today()
        if self.day != today:
            self.day = today
            self.day_start_equity = equity
            self.daily_locked = False
        elif self.day_start_equity <= 0 and equity > 0:
            self.day_start_equity = equity

    def update_daily_lock(self, equity: float, max_daily_loss: float) -> bool:
        """Arm the lock on realized equity loss; honor a one-shot resume."""
        if self.resume_requested:
            self.resume_requested = False
            self.daily_locked = False
            self.day_start_equity = equity
        if (
            self.day_start_equity > 0
            and equity <= self.day_start_equity * (1 - max_daily_loss)
        ):
            self.daily_locked = True
        return self.daily_locked
