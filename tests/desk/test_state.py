"""Desk state tests: daily loss lock persistence and resume."""

from desk.state import DeskState


def test_roll_day_resets_baseline_once():
    state = DeskState(day="2026-12-18", day_start_equity=10_000.0)

    state.roll_day(9_800.0, today="2026-12-19")
    assert state.day == "2026-12-19"
    assert state.day_start_equity == 9_800.0

    state.roll_day(9_700.0, today="2026-12-19")  # same day: baseline kept
    assert state.day_start_equity == 9_800.0


def test_daily_lock_persists_and_resumes(tmp_path):
    path = tmp_path / "state.json"
    state = DeskState(day="2026-12-19", day_start_equity=10_000.0)

    assert state.update_daily_lock(9_600.0, 0.03) is True
    state.save(path)

    loaded = DeskState.load(path)
    assert loaded.daily_locked is True

    loaded.resume_requested = True
    assert loaded.update_daily_lock(9_600.0, 0.03) is False
    assert loaded.day_start_equity == 9_600.0


def test_load_missing_file_is_default_state(tmp_path):
    state = DeskState.load(tmp_path / "nope.json")
    assert state.day == ""
    assert state.daily_locked is False
