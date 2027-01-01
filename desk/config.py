"""Desk brain configuration, read from environment variables.

Every setting has a safe default so the brain runs against the local dry-run
bot without extra setup. The Freqtrade API password defaults to the one in the
gitignored user_data/config.json when DESK_FT_API_PASSWORD is not set.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FT_CONFIG = ROOT / "user_data" / "config.json"
DEFAULT_JOURNAL = ROOT / "user_data" / "desk" / "journal.jsonl"


def _env_str(name: str, default: str) -> str:
    return os.environ.get(name, default)


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return float(raw)


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return int(raw)


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def default_api_password() -> str:
    """DESK_FT_API_PASSWORD, else the local gitignored Freqtrade config."""
    raw = os.environ.get("DESK_FT_API_PASSWORD")
    if raw:
        return raw
    try:
        cfg = json.loads(DEFAULT_FT_CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    return str((cfg.get("api_server") or {}).get("password") or "")


@dataclass(frozen=True)
class DeskConfig:
    ft_api_url: str = "http://127.0.0.1:8080"
    ft_api_user: str = "desk"
    ft_api_password: str = ""
    journal_path: Path = DEFAULT_JOURNAL
    opencode_bin: str = "opencode"
    agent_timeout_sec: int = 600
    # Retry-with-fallback: when an analysis agent times out or errors, try the
    # next model in desk/agent_models.json. Never applied to the executor.
    agent_attempt_timeout_sec: int = 360
    agent_max_attempts: int = 6
    archive_agent_sessions: bool = False
    # The technician's continuation reads have been anti-predictive, so the
    # desk trades the mirrored setup (same zone, inverted side and target).
    fade_setups: bool = True
    max_leverage: float = 5.0
    max_equity_fraction: float = 0.10
    max_positions: int = 4
    max_risk_per_trade: float = 0.025
    max_daily_loss: float = 0.03
    max_open_r: float = 8.0
    max_correlated_r: float = 4.0
    loss_cooldown_minutes: int = 60
    min_backtest_trades: int = 30
    # Entry guard: a stale 1m snapshot (age above this many minutes since the
    # last closed bar) is refreshed for the coin once, then rejected; the
    # market mark must also sit inside the planned entry zone or within this
    # fraction of its nearest edge.
    max_snapshot_age_min: float = 2.0
    max_entry_zone_drift: float = 0.005
    submit_orders: bool = True

    @classmethod
    def from_env(cls) -> "DeskConfig":
        return cls(
            ft_api_url=_env_str("DESK_FT_API_URL", "http://127.0.0.1:8080"),
            ft_api_user=_env_str("DESK_FT_API_USER", "desk"),
            ft_api_password=default_api_password(),
            journal_path=Path(_env_str("DESK_JOURNAL_PATH", str(DEFAULT_JOURNAL))),
            opencode_bin=_env_str("DESK_OPENCODE_BIN", "opencode"),
            agent_timeout_sec=_env_int("DESK_AGENT_TIMEOUT_SEC", 600),
            agent_attempt_timeout_sec=_env_int("DESK_AGENT_ATTEMPT_TIMEOUT_SEC", 360),
            agent_max_attempts=_env_int("DESK_AGENT_MAX_ATTEMPTS", 6),
            archive_agent_sessions=_env_bool("DESK_ARCHIVE_SESSIONS", False),
            fade_setups=_env_bool("DESK_FADE_SETUPS", True),
            max_leverage=_env_float("DESK_MAX_LEVERAGE", 5.0),
            max_equity_fraction=_env_float("DESK_MAX_EQUITY_FRACTION", 0.10),
            max_positions=_env_int("DESK_MAX_POSITIONS", 4),
            max_risk_per_trade=_env_float("DESK_MAX_RISK_PER_TRADE", 0.025),
            max_daily_loss=_env_float("DESK_MAX_DAILY_LOSS", 0.03),
            max_open_r=_env_float("DESK_MAX_OPEN_R", 8.0),
            max_correlated_r=_env_float("DESK_MAX_CORRELATED_R", 4.0),
            loss_cooldown_minutes=_env_int("DESK_LOSS_COOLDOWN_MINUTES", 60),
            max_snapshot_age_min=_env_float("DESK_MAX_SNAPSHOT_AGE_MIN", 2.0),
            max_entry_zone_drift=_env_float("DESK_MAX_ENTRY_ZONE_DRIFT", 0.005),
            submit_orders=_env_bool("DESK_SUBMIT_ORDERS", True),
        )

    def envelope(self) -> "RiskEnvelope":
        from .risk import RiskEnvelope

        return RiskEnvelope(
            max_leverage=self.max_leverage,
            max_equity_fraction=self.max_equity_fraction,
            max_positions=self.max_positions,
            max_risk_per_trade=self.max_risk_per_trade,
            max_open_r=self.max_open_r,
            max_correlated_r=self.max_correlated_r,
        )
