"""POST /v1/replay ("Run this evening") and GET /v1/runs?date=&runId= (run progress).

A replay sends an archived night through the real nightly pipeline. The account runs at most 10 Lambda
executions at once, so starts are limited to one a minute for everyone, a night that already has a
run in progress is refused rather than run twice, only one replay runs at a time (whatever its night),
and none starts while a live run is in progress or from 16:15 to 17:00 IST, around the 16:30 run.
Starts are also capped per address per hour and for everyone per day, which bounds what a script can
spend on Step Functions and Lambda. A night of the live period is never replayed, so a replay can never
rewrite a live call.
"""

from __future__ import annotations

import math
from datetime import datetime
from datetime import time as clock_time

from frostapi import common, pipeline
from frostkit import clock, http, limits, runs
from frostkit.errors import ApiError, RateLimited
from frostkit.http import Request

REPLAY_LIMIT = "replay"
REPLAY_EVERY_SEC = 60
REPLAYS_PER_ADDRESS = 6  # an hour
REPLAYS_PER_DAY = 150  # everyone together: about $2 of pipeline a day at most
RUN_STUCK_AFTER_SEC = 300  # a run still RUNNING after this long no longer blocks a new one
LIVE_RUN_BLOCKS_SEC = 1800  # a live run blocks replays this long at most (a stuck one stops blocking)
EVENING_PAUSE = (clock_time(16, 15), clock_time(17, 0))  # IST: the scheduled run starts at 16:30

RUN_FIELDS = (
    "runId",
    "date",
    "mode",
    "trigger",
    "status",
    "cellsTotal",
    "cellsScored",
    "cellsDone",
    "alertsWritten",
    "startedAt",
    "finishedAt",
    "executionArn",
)


def replay(req: Request) -> dict:
    night = common.night(req.json().get("date"))
    _require_replayable(night)
    running = runs.active(night, within_sec=RUN_STUCK_AFTER_SEC)
    if running is not None:
        raise RateLimited(_seconds_left(running), f"a run for {night} is already in progress")
    _require_pipeline_free()
    limits.allow(f"{REPLAY_LIMIT}#{req.source_ip or 'unknown'}", 3600, max_calls=REPLAYS_PER_ADDRESS)
    limits.allow(REPLAY_LIMIT, REPLAY_EVERY_SEC)
    limits.allow(f"{REPLAY_LIMIT}-day", 86_400, max_calls=REPLAYS_PER_DAY)  # counts only starts past the minute
    run = pipeline.start(night, mode="replay", trigger="button")
    return http.reply(202, public_run(run))


def run_status(req: Request) -> dict:
    """One run by `runId`, or the latest run for `date`. Never cached: the app polls it."""
    if req.arg("runId"):
        run_id = common.run_id(req.arg("runId"))
        night = common.run_night(run_id)
        if req.arg("date") is not None and common.night(req.arg("date")) != night:
            raise ApiError.bad_request(f"runId {run_id} is a run for {night}")
        run = runs.get(night, run_id)
    else:
        night = common.night(req.require("date"))
        run = runs.latest(night)
    if run is None:
        raise ApiError.not_found(f"no run for {night}")
    return http.reply(200, public_run(run))


def public_run(run: dict) -> dict:
    """The run as contracts/run.response.json shows it, and nothing more (no internal error text)."""
    return {field: run.get(field) for field in RUN_FIELDS}


def run_summary(run: dict | None) -> dict | None:
    """The short form a card carries."""
    if run is None:
        return None
    return {field: run.get(field) for field in ("runId", "status", "mode", "finishedAt")}


def _require_replayable(night: str) -> None:
    """Only a night with an archived forecast (the replay file or any square of a winter strip) can run, and
    never a night of the live period, even if an archive came to cover it."""
    if not common.is_archived(night):
        raise ApiError.bad_request(f"no archived forecast for the night of {night}; only archived nights replay")
    if night >= common.live_since():
        raise ApiError.bad_request(f"the night of {night} is in the live period; only archived nights replay")


def _require_pipeline_free() -> None:
    """429 around the 16:30 run, while a live run is in progress, or while another replay runs: the account's
    10 Lambda executions are shared, and tonight's run must never wait for a replay."""
    now = clock.now()
    start, end = EVENING_PAUSE
    if start <= now.time() < end:
        reopens = datetime.combine(now.date(), end, clock.IST).timestamp()
        raise RateLimited(max(1, math.ceil(reopens - now.timestamp())), "replays pause around tonight's 16:30 run")
    live = _running(runs.latest(mode="live"), LIVE_RUN_BLOCKS_SEC)
    if live is not None:
        wait = min(REPLAY_EVERY_SEC, _seconds_left(live, LIVE_RUN_BLOCKS_SEC))
        raise RateLimited(wait, "tonight's run is in progress")
    other = _running(runs.latest(mode="replay"), RUN_STUCK_AFTER_SEC)
    if other is not None:
        raise RateLimited(_seconds_left(other), "another replay is in progress; one runs at a time")


def _running(run: dict | None, within_sec: int) -> dict | None:
    """The run if it is still RUNNING and started less than `within_sec` ago (older ones count as stuck)."""
    if run is None or run.get("status") != runs.RUNNING or not run.get("startedAt"):
        return None
    stuck = datetime.fromisoformat(run["startedAt"]).timestamp() + within_sec <= clock.now().timestamp()
    return None if stuck else run


def _seconds_left(run: dict, within_sec: int = RUN_STUCK_AFTER_SEC) -> int:
    """Seconds until a running run stops blocking a new one (at most `within_sec`)."""
    started = datetime.fromisoformat(run["startedAt"]).timestamp()
    return max(1, math.ceil(started + within_sec - clock.now().timestamp()))
