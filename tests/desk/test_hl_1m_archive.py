"""Archive lock, manifest merge, and open-bar drop. No network."""

from __future__ import annotations

import importlib.util
import json
import threading
from pathlib import Path

import pandas as pd
import pytest


SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "hl_1m_archive.py"


def load_archive():
    spec = importlib.util.spec_from_file_location("hl_1m_archive_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _frame(close: float = 1.0) -> pd.DataFrame:
    opened = pd.Timestamp("2026-12-25 17:00", tz="UTC")
    return pd.DataFrame(
        {
            "open_time": [opened],
            "open": [close],
            "high": [close],
            "low": [close],
            "close": [close],
            "volume": [1.0],
        }
    )


def test_write_manifest_keeps_other_coins(tmp_path):
    mod = load_archive()
    path = tmp_path / "_manifest.json"
    path.write_text(
        json.dumps(
            {
                "updated": "old",
                "dry_run": False,
                "coins": {"ETH": {"coin": "ETH", "rows": 3}},
                "failed": [{"coin": "SOL", "error": "old"}],
            }
        ),
        encoding="utf-8",
    )

    merged = mod.write_manifest(
        {
            "updated": "new",
            "dry_run": False,
            "coins": {"SUPER": {"coin": "SUPER", "rows": 1}},
            "failed": [],
        },
        path,
    )

    assert set(merged["coins"]) == {"ETH", "SUPER"}
    assert merged["failed"] == [{"coin": "SOL", "error": "old"}]
    assert list(tmp_path.glob("*.tmp")) == []


def test_write_archive_replaces_and_leaves_no_temp(tmp_path):
    mod = load_archive()
    path = tmp_path / "SUPER.parquet"
    mod.write_archive(path, _frame(1.0))
    mod.write_archive(path, _frame(2.0))

    got = pd.read_parquet(path)
    assert float(got.loc[0, "close"]) == 2.0
    assert list(tmp_path.glob("*.tmp")) == []


def test_lock_blocks_a_second_holder(tmp_path):
    mod = load_archive()
    path = tmp_path / "_archive.lock"
    held = threading.Event()
    release = threading.Event()

    def holder():
        with mod.ArchiveLock(path, timeout=2):
            held.set()
            assert release.wait(5)

    thread = threading.Thread(target=holder)
    thread.start()
    assert held.wait(5)
    with pytest.raises(mod.ArchiveBusy):
        with mod.ArchiveLock(path, timeout=0):
            pass
    release.set()
    thread.join(5)
    with mod.ArchiveLock(path, timeout=1):
        pass


def test_main_exits_busy_without_fetching(tmp_path, monkeypatch):
    mod = load_archive()
    monkeypatch.setattr(mod, "LOCK_PATH", tmp_path / "_archive.lock")

    def fail_fetch(*args, **kwargs):
        raise AssertionError("busy archive must not fetch")

    monkeypatch.setattr(mod, "fetch_1m", fail_fetch)
    with mod.ArchiveLock(tmp_path / "_archive.lock", timeout=1):
        assert mod.main(["--coins", "BTC", "--lock-wait", "0"]) == mod.EXIT_BUSY


def test_dry_run_does_not_need_the_lock(tmp_path, monkeypatch):
    mod = load_archive()
    monkeypatch.setattr(mod, "run_archive", lambda coins, dry_run: 0)
    with mod.ArchiveLock(tmp_path / "_archive.lock", timeout=1):
        assert mod.main(["--coins", "BTC", "--dry-run", "--lock-wait", "0"]) == 0


def test_main_rejects_a_path_like_coin():
    mod = load_archive()
    assert mod.main(["--coins", "../BTC"]) == 1
