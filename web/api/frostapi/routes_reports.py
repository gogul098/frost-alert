"""POST /v1/frost-report: the morning tap, "Did frost hit your field?".

The browser sends `farmerId`, `date`, `frostSeen` and, from a volunteer's link, `volunteerCode`. The API adds
what the score needs from the farmer's profile (area, position rounded to about 1 km, low-lying), the time and
who answered (`source`), and replies with the area's counts and what we said that evening. A second report
for the same night replaces the first.

`source`: `demo` for the seeded demo farmers (never counted as people), `volunteer` when the code is one of
`VOLUNTEER_CODES` (comma-separated, set at deploy, never in the repo), else `visitor`: anyone on the public
link, whom we cannot verify. A wrong code is not an error. `relayed` (typed in by a teammate) is never set here.
Codes are checked at most CODE_TRIES_PER_HOUR times an hour from one address; past that a code counts as
`visitor` without being looked at, so the `source` in the reply cannot be used to guess codes.

A live night (one with no archived forecast) can be answered only from the morning after it until
LIVE_ANSWER_NIGHTS nights later, and never before the live period began: the public record of a closed
night cannot be added to after the fact.
"""

from __future__ import annotations

import hmac
import os

from frostapi import common
from frostkit import clock, deps, http, limits, log
from frostkit.errors import ApiError, RateLimited
from frostkit.http import Request

FROST_SEEN = ("yes", "no", "unsure")
POSITION_DECIMALS = 2
DEMO_FARMER_PREFIX = "f_demo_"
LIVE_ANSWER_NIGHTS = 2  # last night, or the night before it for a late answer
CODE_TRIES_PER_HOUR = 20


def frost_report(req: Request) -> dict:
    data = req.json()
    farmer_id = common.farmer_id(data.get("farmerId"))
    night = common.night(data.get("date"))
    frost_seen = data.get("frostSeen")
    if frost_seen not in FROST_SEEN:
        raise ApiError.bad_request(f"frostSeen must be one of: {', '.join(FROST_SEEN)}")
    if night >= clock.today():
        raise ApiError.bad_request(f"the night of {night} is not over yet; report it the next morning")
    archived = common.is_archived(night)
    if not archived and night < max(common.live_since(), clock.add_days(clock.today(), -LIVE_ANSWER_NIGHTS)):
        raise ApiError.bad_request(
            f"the night of {night} is closed; a live night takes answers for {LIVE_ANSWER_NIGHTS} mornings"
        )
    farmer = deps.farmers().get_farmer(farmer_id)
    if farmer is None:
        raise ApiError.not_found(f"no farmer {farmer_id}")

    source = _source(farmer_id, data.get("volunteerCode"), req.source_ip)
    report = {
        "farmerId": farmer_id,
        "cellId": farmer["cellId"],
        "date": night,
        "frostSeen": frost_seen,
        "reportedAt": clock.iso(),
        "simulated": source == "demo",
        "lat": round(farmer["lat"], POSITION_DECIMALS),
        "lon": round(farmer["lon"], POSITION_DECIMALS),
        "lowLying": bool(farmer.get("lowLying")),
        "mode": "replay" if archived else "live",
        "source": source,
    }
    saved = deps.forecast().save_report(report)
    log.event(
        "frost_reported", farmerId=farmer_id, cellId=farmer["cellId"], date=night, frostSeen=frost_seen, source=source
    )
    body = {
        "reportId": saved["reportId"],
        "area": saved["area"],
        "weSaid": _we_said(farmer_id, night),
        "source": source,
    }
    return http.reply(201, body)


def _we_said(farmer_id: str, night: str) -> dict | None:
    """The chance this farmer's card gave for that night, if a card was made."""
    alert = deps.advisory().get_alert(farmer_id, night)
    if alert is None:
        return None
    return {k: alert[k] for k in ("frostProb", "chancePct", "band")}


def _source(farmer_id: str, volunteer_code: object, source_ip: str = "") -> str:
    if farmer_id.startswith(DEMO_FARMER_PREFIX):
        return "demo"
    code = volunteer_code.strip() if isinstance(volunteer_code, str) else ""
    known = _volunteer_codes()
    if not code or not known:
        return "visitor"
    try:
        limits.allow(f"volunteer-code#{source_ip or 'unknown'}", 3600, max_calls=CODE_TRIES_PER_HOUR)
    except RateLimited:
        log.event("volunteer_code_not_checked", farmerId=farmer_id, reason="too many tries from one address")
        return "visitor"
    return "volunteer" if _is_volunteer_code(code, known) else "visitor"


def _volunteer_codes() -> list[str]:
    return [c.strip() for c in os.environ.get("VOLUNTEER_CODES", "").split(",") if c.strip()]


def _is_volunteer_code(code: str, known: list[str]) -> bool:
    given = code.encode("utf-8", "surrogatepass")  # a lone surrogate in the JSON is a wrong code, not a 500
    return any(hmac.compare_digest(given, k.encode()) for k in known)  # no timing hint about the codes
