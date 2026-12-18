"""Request checks shared by the routes: identifiers, dates, and which nights are archived."""

from __future__ import annotations

import re
from typing import Any

from frostkit import clock, contracts, deps, runs
from frostkit.errors import ApiError
from frostkit.http import Request

_FARMER_ID = re.compile(r"f_[A-Za-z0-9_]{1,40}")
_RUN_ID = re.compile(r"r_(\d{8})_\d{6}_[0-9a-f]{4}")


def farmer_id(value: Any) -> str:
    if not isinstance(value, str) or not _FARMER_ID.fullmatch(value):
        raise ApiError.bad_request("farmerId must be f_ followed by up to 40 letters, digits or _")
    return value


def night(value: Any, field: str = "date") -> str:
    """A night's date, strict `YYYY-MM-DD`."""
    try:
        return clock.parse_date(value).isoformat()
    except (TypeError, ValueError):
        raise ApiError.bad_request(f"{field} must be a date written YYYY-MM-DD") from None


def run_id(value: Any) -> str:
    if not isinstance(value, str) or not _RUN_ID.fullmatch(value):
        raise ApiError.bad_request("runId must look like r_20230116_181502_9f3a")
    return value


def run_night(run: str) -> str:
    """The night a run ID belongs to (its `yyyymmdd` part)."""
    digits = _RUN_ID.fullmatch(run).group(1)
    return f"{digits[:4]}-{digits[4:6]}-{digits[6:]}"


def requested_night(req: Request) -> str:
    """`?date=`, or tonight when it is absent. Nights that have not started yet are refused, except
    today's once a live run for it exists (before 12:00 IST `night_date()` is still yesterday)."""
    value = req.arg("date")
    tonight = clock.night_date()
    if value is None:
        return tonight
    asked = night(value)
    if asked > tonight and not (asked == clock.today() and runs.latest(asked, mode="live")):
        raise ApiError.bad_request(f"date {asked} is after tonight ({tonight})")
    return asked


def live_since() -> str:
    """The first live night (contracts/demo.json, set at the evidence gate)."""
    return contracts.demo()["liveSince"]


def is_archived(day: str) -> bool:
    """A night some area has an archived forecast for (the replay file or a winter strip): it can be
    replayed, and its card is built on request. Live nights are never archived."""
    return deps.forecast().is_archived(day)
