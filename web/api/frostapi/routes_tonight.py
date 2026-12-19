"""GET /v1/tonight?farmerId=&date=&runId=: one farmer's card for one night.

`status` is `ready` (the alert is in the card), `pending` (a run is still working towards it), `failed` (a live
night's run failed, or none had started by 17:30 IST: no call tonight, which must never look like a green
night) or `no_run`.
No `date` means tonight. With `runId` the caller is waiting for that run: until the run has reached the
farmer's area, an older alert does not count and the card is `pending`. An archived night with no alert
yet is built on the spot (score the area, then make this farmer's alert), so every square of the winter
strip opens a real card without a run.
"""

from __future__ import annotations

from datetime import datetime, time

from frostapi import common
from frostapi.routes_runs import run_summary
from frostkit import clock, deps, http, log, runs
from frostkit.errors import ApiError
from frostkit.http import Request

READY, PENDING, FAILED, NO_RUN = "ready", "pending", "failed", "no_run"
RUN_DEADLINE = time(17, 30)  # IST; the scheduled run starts at 16:30


def tonight(req: Request) -> dict:
    farmer_id = common.farmer_id(req.require("farmerId"))
    run_id = common.run_id(req.arg("runId")) if req.arg("runId") else None
    night = _night(req, run_id)
    farmer = _farmer_on(farmer_id, night)
    archived = common.is_archived(night)
    run = runs.get(night, run_id) if run_id else runs.latest(night)
    status, alert = _alert(farmer, night, run_id, run, archived)
    forecast = deps.forecast()
    card = {
        "status": status,
        "date": night,
        "mode": "replay" if archived else "live",
        "farmer": farmer,
        "alert": alert,
        "truth": forecast.truth(farmer["cellId"], night),
        "report": forecast.report_status(farmer["cellId"], night, farmer_id),
        "run": run_summary(run),
    }
    # the card holds the farmer's profile: private, so it never sits in a shared cache
    return http.reply(200, card, max_age=_max_age(status, archived), private=True)


def _night(req: Request, run_id: str | None) -> str:
    """The night asked for; with only a `runId`, the run's own night."""
    if run_id is None:
        return common.requested_night(req)
    run_night = common.run_night(run_id)
    asked = req.arg("date")
    if asked is not None and common.night(asked) != run_night:
        raise ApiError.bad_request(f"runId {run_id} is a run for {run_night}, not {asked}")
    return run_night


def _farmer_on(farmer_id: str, night: str) -> dict:
    """The farmer with the growth stage of that night (a replayed winter shifts the sowing date back)."""
    farmer = deps.farmers().get_farmer(farmer_id, on_date=night)
    if farmer is None:
        raise ApiError.not_found(f"no farmer {farmer_id}")
    return farmer


def _alert(farmer: dict, night: str, run_id: str | None, run: dict | None, archived: bool) -> tuple[str, dict | None]:
    alert = deps.advisory().get_alert(farmer["farmerId"], night)
    running = run is not None and run.get("status") == runs.RUNNING
    if run_id and running and (alert is None or alert.get("runId") != run_id):
        return PENDING, None  # the run the caller waits for has not reached this area yet
    if alert is not None:
        return READY, alert
    if archived:
        alert = _build_now(farmer, night)
        return (READY, alert) if alert else (NO_RUN, None)
    if running:
        return PENDING, None
    return (FAILED, None) if _call_missed(night, run) else (NO_RUN, None)


def _call_missed(night: str, run: dict | None) -> bool:
    """A scheduled night's run failed, or no run had started by 17:30 IST that evening."""
    if night < common.live_since():
        return False  # before the schedule was armed there was no call to miss
    if run is not None:
        return run.get("status") == runs.FAILED
    return clock.now() >= datetime.combine(clock.parse_date(night), RUN_DEADLINE, clock.IST)


def _build_now(farmer: dict, night: str) -> dict | None:
    """An archived night's card made in this request: the stored Risk, else score the one area now."""
    forecast = deps.forecast()
    risk = forecast.get_risk(farmer["cellId"], night) or forecast.score_now(farmer["cellId"], night)
    if risk is None:
        log.event("card_unavailable", farmerId=farmer["farmerId"], cellId=farmer["cellId"], date=night)
        return None  # no archived forecast covers this area on this night
    alert = deps.advisory().make_alert(risk, farmer)
    log.event("card_built", farmerId=farmer["farmerId"], cellId=farmer["cellId"], date=night, band=alert.get("band"))
    return alert


def _max_age(status: str, archived: bool) -> int:
    """Archived cards 5 minutes, live cards 30 seconds, and nothing that is still changing."""
    if status != READY:
        return 0
    return http.CACHE_ARCHIVED_SEC if archived else http.CACHE_LIVE_SEC
