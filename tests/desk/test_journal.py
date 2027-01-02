"""Decision journal tests for the desk brain - append, archives, rotation."""

from __future__ import annotations

import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

from desk import __main__ as cli
from desk.journal import (
    ARCHIVE_THRESHOLD_LINES,
    CURRENT_RULES_VERSION,
    DecisionJournal,
    JournalFormatError,
    JournalLockedError,
    entry_rules_version,
)


def _entry(
    ts: str,
    cycle_id: str,
    stage: str = "scan",
    status: str = "ok",
    *,
    version: int | None = None,
    pair: str | None = None,
    payload: dict | None = None,
) -> dict:
    row = {
        "ts": ts,
        "cycle_id": cycle_id,
        "stage": stage,
        "status": status,
        "pair": pair,
        "side": None,
        "payload": payload or {"cycle": cycle_id},
    }
    if version is not None:
        row["rules_version"] = version
    return row


def _write_lines(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=True) + "\n")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_append_and_read_roundtrip(tmp_path):
    journal = DecisionJournal(tmp_path / "desk" / "journal.jsonl")
    journal.append(cycle_id="c1", stage="scan", status="ok", payload={"n": 1})
    journal.append(
        cycle_id="c1", stage="committee", status="agree",
        pair="BTC/USDC:USDC", side="long", payload={"decision": "agree"},
    )

    entries = journal.read()
    assert len(entries) == 2
    assert entries[0]["stage"] == "scan"
    assert entries[1]["pair"] == "BTC/USDC:USDC"
    assert entries[1]["payload"] == {"decision": "agree"}
    assert entries[1]["rules_version"] == CURRENT_RULES_VERSION == 10

    last = journal.read(limit=1)
    assert len(last) == 1
    assert last[0]["stage"] == "committee"
    assert not journal.lock_path.exists()


def test_rules_rotation_to_v10_archives_v9_rows_and_keeps_v10(tmp_path):
    path = tmp_path / "journal.jsonl"
    now = datetime(2027, 1, 2, 2, 30, tzinfo=timezone.utc)  # Jan 1 18:30 PST
    _write_lines(
        path,
        [
            _entry("2027-01-02T01:00:00+00:00", "v9-a", version=9),
            _entry("2027-01-02T01:01:00+00:00", "v9-b", version=9),
            _entry("2027-01-02T02:05:00+00:00", "v10-a", version=10),
        ],
    )
    journal = DecisionJournal(path)
    result = journal.rotate(reason="rules", now=now)
    assert result["rotated"] is True
    assert result["archives"][0]["name"] == "journal_0001_v9_20270101-20270101.jsonl"
    assert [e["cycle_id"] for e in journal.read()] == ["v10-a"]
    assert journal.check(include_archive=True)["ok"] is True


def test_read_missing_file_is_empty(tmp_path):
    journal = DecisionJournal(tmp_path / "missing.jsonl")
    assert journal.read() == []


def test_historical_rows_without_version_count_as_v1(tmp_path):
    path = tmp_path / "journal.jsonl"
    _write_lines(path, [_entry("2026-12-22T20:00:00+00:00", "c1")])
    assert entry_rules_version(_entry("2026-12-22T20:00:00+00:00", "c1")) == 1
    assert entry_rules_version({"rules_version": "2"}) == 2
    with pytest.raises(ValueError):
        entry_rules_version({"rules_version": 0})
    inspected = DecisionJournal(path).check()
    assert inspected["ok"] is True
    assert inspected["active"]["versions"] == {"1": 1}


def test_threshold_constant_and_default_boundary(tmp_path):
    assert ARCHIVE_THRESHOLD_LINES == 2500
    path = tmp_path / "journal.jsonl"
    journal = DecisionJournal(path)
    now = datetime(2026, 12, 23, 23, 0, tzinfo=timezone.utc)
    prior = _entry("2026-12-22T20:00:00+00:00", "prior")
    current_rows = [
        _entry("2026-12-23T20:00:00+00:00", f"cur-{index}")
        for index in range(ARCHIVE_THRESHOLD_LINES - 1)
    ]
    _write_lines(path, [prior, *current_rows])
    result = journal.rotate(reason="threshold", now=now)
    assert result["status"] == "noop"
    assert not journal.archive_dir.exists()

    current_rows.append(_entry("2026-12-23T20:00:01+00:00", "cur-last"))
    _write_lines(path, [prior, *current_rows])
    result = journal.rotate(reason="threshold", now=now)
    assert result["rotated"] is True
    assert len(result["archives"]) == 1
    archive = result["archives"][0]
    assert archive["name"] == "journal_0001_v1_20261222-20261222.jsonl"
    assert archive["lines"] == 1
    assert journal.read()[-1]["cycle_id"] == "cur-last"
    assert len(journal.read()) == ARCHIVE_THRESHOLD_LINES
    assert journal.backup_path.exists()
    assert journal.check(include_archive=True)["ok"] is True


def test_threshold_rotation_archives_prior_day_and_keeps_current(tmp_path):
    path = tmp_path / "journal.jsonl"
    journal = DecisionJournal(path, threshold=3)
    now = datetime(2026, 12, 23, 23, 0, tzinfo=timezone.utc)
    prior = [
        _entry("2026-12-22T20:00:00+00:00", "old-a"),
        _entry("2026-12-22T20:01:00+00:00", "old-b"),
    ]
    current = [
        _entry("2026-12-23T20:00:00+00:00", "new-a"),
        _entry("2026-12-23T20:01:00+00:00", "new-b"),
    ]
    _write_lines(path, prior + current)

    result = journal.rotate(reason="threshold", now=now)
    assert result["rotated"] is True
    assert result["archives"][0]["name"] == "journal_0001_v1_20261222-20261222.jsonl"
    assert result["archives"][0]["lines"] == 2
    assert [e["cycle_id"] for e in journal.read()] == ["new-a", "new-b"]
    archived = list(journal.iter_entries(include_archive=True))
    assert [e["cycle_id"] for e in archived] == ["old-a", "old-b", "new-a", "new-b"]
    assert journal.check(include_archive=True)["ok"] is True
    assert not journal.marker_path.exists()
    assert not journal.lock_path.exists()


def test_threshold_rotation_does_not_split_a_cycle_across_midnight(tmp_path):
    path = tmp_path / "journal.jsonl"
    journal = DecisionJournal(path, threshold=2)
    now = datetime(2026, 12, 23, 23, 0, tzinfo=timezone.utc)
    rows = [
        _entry("2026-12-22T18:00:00+00:00", "old-complete"),
        _entry("2026-12-23T06:58:00+00:00", "straddles"),  # Dec 22 22:58 PST
        _entry("2026-12-23T08:02:00+00:00", "straddles"),  # Dec 23 00:02 PST
    ]
    _write_lines(path, rows)
    result = journal.rotate(reason="threshold", now=now)
    assert result["rotated"] is True
    assert result["archives"][0]["lines"] == 1
    active = journal.read()
    assert [e["cycle_id"] for e in active] == ["straddles", "straddles"]
    assert journal.check(include_archive=True)["ok"] is True


def test_rules_rotation_separates_v1_and_v2_even_on_current_pt_day(tmp_path):
    path = tmp_path / "journal.jsonl"
    journal = DecisionJournal(path, rules_version=2)
    now = datetime(2026, 12, 24, 4, 0, tzinfo=timezone.utc)  # Dec 23 20:00 PST
    rows = [
        _entry("2026-12-24T02:50:00+00:00", "v1-a"),
        _entry("2026-12-24T02:55:00+00:00", "v1-b"),
        _entry("2026-12-24T03:01:00+00:00", "v2-a", version=2),
        _entry("2026-12-24T03:02:00+00:00", "v2-b", version=2),
    ]
    _write_lines(path, rows)
    result = journal.rotate(reason="rules", now=now)
    assert result["rotated"] is True
    assert result["archives"][0]["name"] == "journal_0001_v1_20261223-20261223.jsonl"
    assert result["archives"][0]["lines"] == 2
    assert [e["cycle_id"] for e in journal.read()] == ["v2-a", "v2-b"]
    archived = list(journal.iter_entries(include_archive=True))
    assert [e["cycle_id"] for e in archived] == ["v1-a", "v1-b", "v2-a", "v2-b"]
    assert journal.check(include_archive=True)["ok"] is True
    assert journal.backup_path.exists()


def test_rules_rotation_makes_one_archive_per_version(tmp_path):
    path = tmp_path / "journal.jsonl"
    journal = DecisionJournal(path, rules_version=3)
    now = datetime(2026, 12, 24, 4, 0, tzinfo=timezone.utc)
    rows = [
        _entry("2026-12-23T20:00:00+00:00", "v1"),
        _entry("2026-12-23T20:01:00+00:00", "v2", version=2),
        _entry("2026-12-23T20:02:00+00:00", "v3", version=3),
    ]
    _write_lines(path, rows)
    result = journal.rotate(reason="rules", now=now)
    assert [item["name"] for item in result["archives"]] == [
        "journal_0001_v1_20261223-20261223.jsonl",
        "journal_0002_v2_20261223-20261223.jsonl",
    ]
    assert len(journal.read()) == 1
    assert journal.read()[0]["cycle_id"] == "v3"
    assert journal.check(include_archive=True)["ok"] is True

    noop = journal.rotate(reason="rules", now=now)
    assert noop["status"] == "noop"
    assert noop["rotated"] is False


def test_recent_reads_span_archives_and_include_archive_reads_history(tmp_path):
    path = tmp_path / "journal.jsonl"
    journal = DecisionJournal(path, rules_version=2)
    now = datetime(2026, 12, 24, 4, 0, tzinfo=timezone.utc)
    rows = [
        _entry("2026-12-23T20:00:00+00:00", "old-1"),
        _entry("2026-12-23T20:01:00+00:00", "old-2"),
        _entry("2026-12-23T20:02:00+00:00", "old-3"),
        _entry("2026-12-23T20:03:00+00:00", "new-1", version=2),
        _entry("2026-12-23T20:04:00+00:00", "new-2", version=2),
    ]
    _write_lines(path, rows)
    journal.rotate(reason="rules", now=now)
    assert [e["cycle_id"] for e in journal.read()] == ["new-1", "new-2"]
    assert [e["cycle_id"] for e in journal.read(limit=3)] == [
        "old-3", "new-1", "new-2"
    ]
    assert len(journal.read(limit=10)) == 5
    assert [e["cycle_id"] for e in journal.read(include_archive=True)] == [
        "old-1", "old-2", "old-3", "new-1", "new-2"
    ]
    assert [e["cycle_id"] for e in journal.read(limit=2, include_archive=True)] == [
        "new-1", "new-2"
    ]


def test_pt_day_boundary_handles_dst(tmp_path):
    path = tmp_path / "journal.jsonl"
    journal = DecisionJournal(path, threshold=1)
    # Before and after the 2026-03-08 US spring-forward change, all on Mar 8 PDT/PST.
    rows = [
        _entry("2026-03-08T07:30:00+00:00", "prior-day"),       # Mar 7 23:30 PST
        _entry("2026-03-08T09:30:00+00:00", "current-1"),       # Mar 8 01:30 PST
        _entry("2026-03-08T10:30:00+00:00", "current-2"),       # Mar 8 03:30 PDT
    ]
    _write_lines(path, rows)
    now = datetime(2026, 3, 8, 20, 0, tzinfo=timezone.utc)  # Mar 8 13:00 PDT
    result = journal.rotate(reason="threshold", now=now)
    assert result["archives"][0]["name"] == "journal_0001_v1_20260307-20260307.jsonl"
    assert [e["cycle_id"] for e in journal.read()] == ["current-1", "current-2"]
    assert journal.check(include_archive=True)["ok"] is True


def test_dry_run_reports_plan_without_writing(tmp_path):
    path = tmp_path / "journal.jsonl"
    journal = DecisionJournal(path, threshold=2)
    now = datetime(2026, 12, 23, 23, 0, tzinfo=timezone.utc)
    _write_lines(
        path,
        [
            _entry("2026-12-22T20:00:00+00:00", "old"),
            _entry("2026-12-23T20:00:00+00:00", "cur-1"),
            _entry("2026-12-23T20:01:00+00:00", "cur-2"),
        ],
    )
    before = path.read_bytes()
    result = journal.rotate(reason="threshold", dry_run=True, now=now)
    assert result["dry_run"] is True
    assert result["rotated"] is False
    assert result["status"] == "dry_run"
    assert result["would_rotate"] is True
    assert result["archives"][0]["name"] == "journal_0001_v1_20261222-20261222.jsonl"
    assert path.read_bytes() == before
    assert not journal.archive_dir.exists()
    assert not journal.backup_path.exists()
    assert not journal.marker_path.exists()
    assert not journal.lock_path.exists()


def test_rotation_refuses_live_cycle_lock_and_ignores_stale(tmp_path):
    path = tmp_path / "journal.jsonl"
    journal = DecisionJournal(path, threshold=2)
    now = datetime(2026, 12, 23, 23, 0, tzinfo=timezone.utc)
    _write_lines(
        path,
        [
            _entry("2026-12-22T20:00:00+00:00", "old"),
            _entry("2026-12-23T20:00:00+00:00", "cur-1"),
            _entry("2026-12-23T20:01:00+00:00", "cur-2"),
        ],
    )
    journal.cycle_lock_path.write_text("{}", encoding="utf-8")
    with pytest.raises(JournalLockedError):
        journal.rotate(reason="threshold", now=now)
    with pytest.raises(JournalLockedError):
        journal.rotate(reason="threshold", dry_run=True, now=now)
    assert not journal.archive_dir.exists()

    old = time.time() - 4 * 3600
    os.utime(journal.cycle_lock_path, (old, old))
    result = journal.rotate(reason="threshold", now=now)
    assert result["rotated"] is True


def test_malformed_input_refuses_rotation_without_touching_files(tmp_path):
    path = tmp_path / "journal.jsonl"
    journal = DecisionJournal(path, threshold=1)
    now = datetime(2026, 12, 23, 23, 0, tzinfo=timezone.utc)
    original = (
        json.dumps(_entry("2026-12-22T20:00:00+00:00", "old")) + "\n"
        + "{broken json\n"
    ).encode()
    path.write_bytes(original)
    with pytest.raises(JournalFormatError):
        journal.rotate(reason="threshold", now=now)
    assert path.read_bytes() == original
    assert not journal.archive_dir.exists()
    assert not journal.marker_path.exists()
    assert not journal.lock_path.exists()


def test_check_reports_active_and_archive_problems(tmp_path):
    path = tmp_path / "journal.jsonl"
    journal = DecisionJournal(path, threshold=2)
    now = datetime(2026, 12, 23, 23, 0, tzinfo=timezone.utc)
    _write_lines(
        path,
        [
            _entry("2026-12-22T20:00:00+00:00", "old"),
            _entry("2026-12-23T20:00:00+00:00", "cur-1"),
            _entry("2026-12-23T20:01:00+00:00", "cur-2"),
        ],
    )
    journal.rotate(reason="threshold", now=now)
    good = journal.check(include_archive=True)
    assert good["ok"] is True
    assert good["totals"]["lines"] == 3
    assert good["active"]["versions"] == {"1": 2}
    active_only = journal.check(include_archive=False)
    assert active_only["archives"] == []

    bad_archive = journal.archive_dir / "journal_0002_v2_20261223-20261223.jsonl"
    _write_lines(
        bad_archive,
        [_entry("2026-12-23T20:05:00+00:00", "bad-version")],
    )
    bad = journal.check(include_archive=True)
    assert bad["ok"] is False
    assert any("rules v1 in v2 archive" in error for error in bad["errors"])

    bad_archive.unlink()
    path.write_text("{not json}\n", encoding="utf-8")
    broken = journal.check()
    assert broken["ok"] is False
    assert any("invalid JSON" in error for error in broken["errors"])


def test_recovery_marker_rolls_back_when_forward_is_impossible(tmp_path):
    path = tmp_path / "journal.jsonl"
    journal = DecisionJournal(path)
    old_data = (json.dumps(_entry("2026-12-22T20:00:00+00:00", "old")) + "\n").encode()
    path.write_bytes(old_data)
    journal.archive_dir.mkdir(parents=True, exist_ok=True)
    old_tmp = path.parent / ".journal.jsonl.old.token.tmp"
    old_tmp.write_bytes(old_data)
    final = journal.archive_dir / "journal_0001_v1_20261222-20261222.jsonl"
    final_data = (json.dumps(_entry("2026-12-22T19:00:00+00:00", "other")) + "\n").encode()
    final.write_bytes(final_data)
    marker = {
        "version": 1,
        "journal": str(path.resolve()),
        "old_active": {
            "path": str(old_tmp),
            "bytes": len(old_data),
            "sha256": hashlib.sha256(old_data).hexdigest(),
            "lines": 1,
        },
        "new_active": {
            "path": str(path),
            "tmp": str(path.parent / ".missing.new.tmp"),
            "lines": 0,
            "bytes": 0,
            "sha256": "0" * 64,
        },
        "archives": [
            {
                "name": final.name,
                "path": str(final),
                "tmp": str(path.parent / ".missing.tmp"),
                "lines": 1,
                "bytes": len(final_data),
                "sha256": hashlib.sha256(final_data).hexdigest(),
            }
        ],
    }
    journal.marker_path.write_text(json.dumps(marker), encoding="utf-8")
    assert journal.check()["ok"] is False

    recovered = journal.recover()
    assert recovered["action"] == "rolled_back"
    assert path.read_bytes() == old_data
    assert not final.exists()
    assert not journal.marker_path.exists()
    assert not old_tmp.exists()


def test_rotation_commit_failure_recovers_forward(tmp_path, monkeypatch):
    path = tmp_path / "journal.jsonl"
    journal = DecisionJournal(path, threshold=2)
    now = datetime(2026, 12, 23, 23, 0, tzinfo=timezone.utc)
    _write_lines(
        path,
        [
            _entry("2026-12-22T20:00:00+00:00", "old"),
            _entry("2026-12-23T20:00:00+00:00", "cur-1"),
            _entry("2026-12-23T20:01:00+00:00", "cur-2"),
        ],
    )
    real_replace = os.replace
    failed = {"once": False}

    def flaky_replace(src, dst):
        if (
            not failed["once"]
            and Path(dst).resolve() == path.resolve()
            and ".new." in Path(src).name
        ):
            failed["once"] = True
            raise OSError("injected active replace failure")
        return real_replace(src, dst)

    monkeypatch.setattr("desk.journal.os.replace", flaky_replace)
    result = journal.rotate(reason="threshold", now=now)
    assert failed["once"] is True
    assert result["rotated"] is True
    assert [e["cycle_id"] for e in journal.read()] == ["cur-1", "cur-2"]
    assert journal.check(include_archive=True)["ok"] is True
    assert not journal.marker_path.exists()


def test_cli_journal_archives_check_rotate_and_history(tmp_path, monkeypatch, capsys):
    path = tmp_path / "journal.jsonl"
    journal = DecisionJournal(path, rules_version=2)
    _write_lines(
        path,
        [
            _entry("2026-12-23T20:00:00+00:00", "old-a"),
            _entry("2026-12-23T20:01:00+00:00", "old-b"),
            _entry("2026-12-23T20:02:00+00:00", "cur", version=2),
        ],
    )
    monkeypatch.setenv("DESK_JOURNAL_PATH", str(path))

    dry = cli.main(["journal", "rotate", "--reason", "rules", "--dry-run", "--json"])
    assert dry == 0
    dry_payload = json.loads(capsys.readouterr().out)
    assert dry_payload["status"] == "dry_run"
    assert not journal.archive_dir.exists()

    applied = cli.main(["journal", "rotate", "--reason", "rules", "--json"])
    assert applied == 0
    applied_payload = json.loads(capsys.readouterr().out)
    assert applied_payload["rotated"] is True

    assert cli.main(["journal", "archives", "--json"]) == 0
    archives_payload = json.loads(capsys.readouterr().out)
    assert archives_payload[0]["name"] == "journal_0001_v1_20261223-20261223.jsonl"
    assert archives_payload[0]["lines"] == 2

    assert cli.main(["journal", "check", "--include-archive"]) == 0
    check_out = capsys.readouterr().out
    assert "Journal check: OK" in check_out
    assert "Total: 3 lines" in check_out

    assert cli.main(["journal", "--limit", "2", "--include-archive"]) == 0
    printed = [
        json.loads(line)
        for line in capsys.readouterr().out.splitlines()
        if line.strip()
    ]
    assert [entry["cycle_id"] for entry in printed] == ["old-b", "cur"]


def test_historical_report_reads_archived_cycle(tmp_path, monkeypatch, capsys):
    path = tmp_path / "journal.jsonl"
    journal = DecisionJournal(path, threshold=1)
    rows = [
        _entry(
            "2026-12-22T20:00:00+00:00",
            "cycle-old",
            stage="technician",
            status="ok",
            payload={
                "agent": "desk-technician",
                "output": '{"pair": "BTC/USDC:USDC", "side": "long", "valid": true}',
            },
        ),
        _entry(
            "2026-12-22T20:01:00+00:00",
            "cycle-old",
            stage="committee",
            status="veto",
            payload={"decision": "veto", "reasons": ["low sample"]},
        ),
    ]
    _write_lines(path, rows)
    result = journal.rotate(
        reason="threshold",
        now=datetime(2026, 12, 23, 23, 0, tzinfo=timezone.utc),
    )
    assert result["rotated"] is True
    assert journal.read() == []
    monkeypatch.setenv("DESK_JOURNAL_PATH", str(path))
    # Report falls back across the archive boundary when active is empty.
    assert cli.main(["report"]) == 0
    output = capsys.readouterr().out
    assert "Decision: VETO by committee" in output
