"""India time. Every `date` in Frost Alert is the evening a night starts, `YYYY-MM-DD`, IST.

`FROST_NOW` (an ISO timestamp, e.g. `2026-12-18T16:30:00+05:30`) pins `now()` for tests and local runs.
"""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone

# A fixed offset: India has no daylight saving, and Lambda images may lack the tz database.
IST = timezone(timedelta(hours=5, minutes=30), "IST")
NIGHT_ROLLOVER_HOUR = 12


def now() -> datetime:
    pinned = os.environ.get("FROST_NOW")
    if pinned:
        return datetime.fromisoformat(pinned).astimezone(IST)
    return datetime.now(IST)


def iso(at: datetime | None = None) -> str:
    """`2026-12-18T18:15:02+05:30` (IST, whole seconds)."""
    return (at or now()).astimezone(IST).replace(microsecond=0).isoformat()


def today(at: datetime | None = None) -> str:
    return (at or now()).astimezone(IST).date().isoformat()


def night_date(at: datetime | None = None) -> str:
    """The night a person means: before 12:00 IST it is last night (yesterday's evening), from 12:00 tonight."""
    local = (at or now()).astimezone(IST)
    if local.hour < NIGHT_ROLLOVER_HOUR:
        local -= timedelta(days=1)
    return local.date().isoformat()


def parse_date(value: str) -> date:
    """Strict `YYYY-MM-DD`; raises ValueError otherwise."""
    if not isinstance(value, str) or len(value) != 10:
        raise ValueError(f"not a YYYY-MM-DD date: {value!r}")
    return date.fromisoformat(value)


def add_days(day: str, n: int) -> str:
    return (parse_date(day) + timedelta(days=n)).isoformat()
