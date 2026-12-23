"""Market-anchored schedule tests (Pacific time, DST aware)."""

from datetime import datetime, timezone

from desk.config import DeskConfig
from desk.schedule import match_scan, upcoming_events


def _utc(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


def test_us_pre_open_pst():
    # Monday 2026-12-14 05:30 PST
    event = match_scan(_utc("2026-12-14T13:30:00"))
    assert event is not None and event.label == "us_pre_open"


def test_us_post_open_pst():
    # Monday 2026-12-14 07:30 PST
    event = match_scan(_utc("2026-12-14T15:30:00"))
    assert event is not None and event.label == "us_post_open"


def test_tokyo_post_open_sunday_pst():
    # Sunday 2026-12-13 17:00 PST = Monday 10:00 JST
    event = match_scan(_utc("2026-12-14T01:00:00"))
    assert event is not None and event.label == "tokyo_post_open"


def test_tokyo_monday_pre_open():
    # Sunday 2026-12-13 15:00 PST = Monday 08:00 JST
    event = match_scan(_utc("2026-12-13T23:00:00"))
    assert event is not None and event.label == "tokyo_monday_pre_open"


def test_tokyo_events_shift_with_dst():
    # Monday 2026-07-06 18:00 PDT = Tuesday 10:00 JST
    event = match_scan(_utc("2026-07-07T01:00:00"))
    assert event is not None and event.label == "tokyo_post_open"


def test_us_events_stay_0530_and_0730_pacific():
    # Monday 2026-07-06 05:30 PDT = 08:30 EDT
    event = match_scan(_utc("2026-07-06T12:30:00"))
    assert event is not None and event.label == "us_pre_open"


def test_no_match():
    assert match_scan(_utc("2026-12-14T20:00:00")) is None


def test_hourly_off_by_default():
    assert match_scan(_utc("2026-12-14T14:04:00")) is None


def test_hourly_event_matches_just_after_the_close():
    event = match_scan(_utc("2026-12-14T14:04:00"), hourly=True)
    assert event is not None and event.label == "hourly"


def test_hourly_does_not_match_before_the_close():
    assert match_scan(_utc("2026-12-14T14:58:00"), hourly=True) is None


def test_hourly_matches_within_the_post_close_grace():
    event = match_scan(_utc("2026-12-14T14:12:00"), hourly=True)
    assert event is not None and event.label == "hourly"
    assert match_scan(_utc("2026-12-14T14:14:00"), hourly=True) is None


def test_seconds_until_hourly_only_for_an_early_tick():
    from desk import __main__ as cli

    assert cli._seconds_until_hourly(_utc("2026-12-14T14:55:00")) == 360
    assert cli._seconds_until_hourly(_utc("2026-12-14T14:50:00")) is None
    assert cli._seconds_until_hourly(_utc("2026-12-14T14:05:00")) is None


def test_market_window_wins_over_hourly_at_overlap():
    # Tokyo post-open is 01:00 UTC; the hourly event at 01:01 also matches.
    event = match_scan(_utc("2026-12-14T01:02:00"), hourly=True)
    assert event is not None and event.label == "tokyo_post_open"


def test_upcoming_events_can_include_hourly():
    events = upcoming_events(_utc("2026-12-13T12:00:00"), days=1, hourly=True)
    assert "hourly" in [event.label for event in events]


def test_upcoming_events_sorted():
    events = upcoming_events(_utc("2026-12-13T12:00:00"), days=2)
    assert events
    assert all(
        events[i].when_utc <= events[i + 1].when_utc for i in range(len(events) - 1)
    )


def test_wait_for_lock_returns_true_when_free(monkeypatch):
    from desk import __main__ as cli

    monkeypatch.setattr(cli, "_cycle_locked", lambda config: False)
    assert cli._wait_for_lock(DeskConfig()) is True


def test_wait_for_lock_gives_up_when_window_closes(monkeypatch):
    from desk import __main__ as cli

    monkeypatch.setattr(cli, "_cycle_locked", lambda config: True)
    monkeypatch.setattr(cli, "match_scan", lambda now: None)
    assert cli._wait_for_lock(DeskConfig()) is False


def test_wait_for_lock_sleeps_until_the_lock_frees(monkeypatch):
    from desk import __main__ as cli

    state = {"locked": True}
    sleeps: list[int] = []

    def sleep(seconds: int) -> None:
        sleeps.append(seconds)
        state["locked"] = False

    monkeypatch.setattr(cli, "_cycle_locked", lambda config: state["locked"])
    monkeypatch.setattr(cli, "match_scan", lambda now: object())

    assert cli._wait_for_lock(DeskConfig(), sleep=sleep) is True
    assert sleeps == [cli.CYCLE_RETRY_SEC]
