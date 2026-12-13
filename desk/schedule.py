"""Market-anchored scan schedule for the desk (Pacific time).

Events are computed in each market's local time and then compared in UTC, so
they stay correct across US daylight-saving changes:

- US open (09:30 America/New_York) minus 1h, weekdays
- US open plus 1h, weekdays
- Tokyo open (09:00 Asia/Tokyo) plus 1h, weekdays
- Tokyo Monday open minus 1h (Sunday afternoon/evening in Pacific)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")
NEW_YORK = ZoneInfo("America/New_York")
TOKYO = ZoneInfo("Asia/Tokyo")

TOLERANCE_MINUTES = 7.5

EVENT_LABELS = {
    "us_pre_open": "US pre-open (1h before US open)",
    "us_post_open": "US post-open (1h after US open)",
    "tokyo_post_open": "Tokyo post-open (1h after Tokyo open)",
    "tokyo_monday_pre_open": "Tokyo Monday pre-open (Sunday PT)",
}


@dataclass(frozen=True)
class ScanEvent:
    label: str
    when_utc: datetime

    @property
    def when_pacific(self) -> datetime:
        return self.when_utc.astimezone(PACIFIC)

    @property
    def description(self) -> str:
        return EVENT_LABELS.get(self.label, self.label)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _us_events(now: datetime, days: int) -> list[ScanEvent]:
    events: list[ScanEvent] = []
    first: date = now.astimezone(NEW_YORK).date() - timedelta(days=2)
    for offset in range(days + 5):
        day = first + timedelta(days=offset)
        if day.weekday() >= 5:
            continue
        open_dt = datetime.combine(day, time(9, 30), tzinfo=NEW_YORK)
        events.append(ScanEvent("us_pre_open", open_dt - timedelta(hours=1)))
        events.append(ScanEvent("us_post_open", open_dt + timedelta(hours=1)))
    return events


def _tokyo_events(now: datetime, days: int) -> list[ScanEvent]:
    events: list[ScanEvent] = []
    first: date = now.astimezone(TOKYO).date() - timedelta(days=2)
    for offset in range(days + 5):
        day = first + timedelta(days=offset)
        if day.weekday() >= 5:
            continue
        open_dt = datetime.combine(day, time(9, 0), tzinfo=TOKYO)
        events.append(ScanEvent("tokyo_post_open", open_dt + timedelta(hours=1)))
        if day.weekday() == 0:
            events.append(ScanEvent("tokyo_monday_pre_open", open_dt - timedelta(hours=1)))
    return events


def _events(now: datetime, days: int) -> list[ScanEvent]:
    events = _us_events(now, days) + _tokyo_events(now, days)
    return sorted(events, key=lambda event: event.when_utc)


def match_scan(now: datetime, tolerance_minutes: float = TOLERANCE_MINUTES) -> ScanEvent | None:
    """The scan event happening now (within tolerance), or None."""
    now = _aware(now)
    for event in _events(now, days=0):
        if abs((now - event.when_utc).total_seconds()) <= tolerance_minutes * 60:
            return event
    return None


def upcoming_events(now: datetime, days: int = 7) -> list[ScanEvent]:
    """Scan events in the next `days` days, in order."""
    now = _aware(now)
    return [event for event in _events(now, days=days) if event.when_utc >= now]
