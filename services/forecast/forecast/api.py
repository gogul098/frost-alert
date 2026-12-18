"""The forecast package's interface (BUILD_PLAN 3.5). Other packages use only these functions.

Shapes are the samples in contracts/: Risk = risk.response.json, stored report =
frost-report.request.json, reports.by-date.response.json, season.response.json, and the
`liveNights` rows of live.response.json.
"""
from __future__ import annotations

from forecast import live, reports, sources, steps, store
from forecast import season as _season


def get_risk(cell_id: str, date: str) -> dict | None:
    return store.get_risk(cell_id, date)


def risk_for_date(date: str) -> list[dict]:
    return store.risks_for_date(date)


def score_now(cell_id: str, date: str) -> dict | None:
    """Score and save one archived area-night without a run (a strip square opened with no run
    behind it). None if that area-night is not archived."""
    if not sources.has_archive(cell_id, date):
        return None
    return steps.score_area({"cellId": cell_id}, date, "replay")


def archive_dates() -> dict:
    """`replayDates`: the nights of the 50-area replay files; `seasonDates`: every evening of
    every winter strip. Both can be sent through the pipeline (see `is_archived`)."""
    return {
        "replayDates": sources.replay_dates(),
        "seasonTowns": sources.season_towns(),
        "seasonDates": sources.season_dates(),
    }


def is_archived(date: str) -> bool:
    """True if some area has an archived forecast for that night (replay or season strip)."""
    return sources.is_archived(date)


def towns() -> list[dict]:
    """[{name, lat, lon, cellId}] for every named place with archived data, sorted by name."""
    return sources.towns()


def save_report(report: dict) -> dict:
    """-> {reportId, source, area}. `report["source"]`: volunteer, relayed, visitor (default) or
    demo (always simulated). A second report by the same farmer for the same night replaces it."""
    return reports.save_report(report)


def report_status(cell_id: str, date: str, farmer_id: str) -> dict:
    """-> {frostSeen, area}."""
    return reports.report_status(cell_id, date, farmer_id)


def reports_for_date(date: str) -> dict:
    return reports.reports_for_date(date)


def recent_reports(limit: int = 50) -> list[dict]:
    """Newest first, each joined with what we said to that farmer that night (`weSaid`)."""
    return reports.recent_reports(limit)


def truth(cell_id: str, date: str) -> dict | None:
    """-> {observedTminC, frostRisk, station, source, sourceLabel, typedByHand, observedSource,
    observedStation, observedAt, metarMinC} or None."""
    return _season.truth(cell_id, date)


def season(town: str, winter: str) -> dict:
    return _season.season(town, winter)


def accuracy() -> dict:
    """`model/accuracy.json`, unchanged."""
    return sources.accuracy()


def run_check(date: str) -> dict:
    """-> {date, runState, failed, run} for an evening's live run: runState is done, running,
    failed, missing (no run by 17:30 IST) or notYet. `failed` is true for failed and missing."""
    return live.run_check(date)


def live_nights(since: str) -> dict:
    """`{liveNights, totals}` for `GET /v1/live` (C5)."""
    return live.live_nights(since)
