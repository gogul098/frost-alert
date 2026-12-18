"""GET /v1/live: the live part of the score page (cached 30 seconds).

`liveNights`: every scheduled night since the live period began, one row per station town and volunteer area
with the call, the morning reading and the outcome; `totals` over those nights; `recentReports`: the latest
morning taps with who answered and what we said; `lastRun`: the newest live pipeline run. Every number comes
from `forecast.live_nights`; the API never totals rows itself.
"""

from __future__ import annotations

from frostapi import common
from frostkit import deps, http, runs
from frostkit.http import Request

RECENT_REPORTS = 50


def live(req: Request) -> dict:
    forecast = deps.forecast()
    nights, totals = _nights_and_totals(forecast.live_nights(since=common.live_since()))
    body = {
        "liveNights": nights,
        "totals": totals,
        "recentReports": forecast.recent_reports(limit=RECENT_REPORTS),
        "lastRun": _last_run(runs.latest(mode="live")),
    }
    return http.reply(200, body, max_age=http.CACHE_LIVE_SEC)


def _nights_and_totals(record: list | dict) -> tuple[list, dict | None]:
    """`live_nights` gives `{"liveNights", "totals"}` (contract C5), or a bare list of nights without totals."""
    if isinstance(record, dict):
        return record["liveNights"], record.get("totals")
    return record, None


def _last_run(run: dict | None) -> dict | None:
    if run is None:
        return None
    return {field: run.get(field) for field in ("date", "mode", "status", "finishedAt")}
