"""Morning reports: "Did frost hit your field?" Yes / No / Not sure, one per farmer per night.

Every report says who gave it (`source`): `volunteer` (a recruited volunteer on their own
phone), `relayed` (a volunteer's chat answer typed in by a teammate), `visitor` (anyone else on
the public link: never called a farmer) or `demo` (seeded or simulated; `simulated` is true).
Counts are kept apart by source. `unsure` is stored and counted, never used to adjust anything.
An area's counts are marked `simulated` when any report in them is simulated.
"""
from __future__ import annotations

from collections.abc import Iterable

import emos
from forecast import score, sources, store
from frostkit import clock, ids
from frostkit.errors import ApiError

FROST_SEEN = ("yes", "no", "unsure")
MODES = ("live", "replay")
SOURCES = ("volunteer", "relayed", "visitor", "demo")


def source_of(item: dict) -> str:
    """A report's source; reports stored before sources existed count as demo or visitor."""
    return item.get("source") or ("demo" if item.get("simulated") else "visitor")


def _counts(cell_id: str, items: Iterable[dict]) -> dict:
    out = {"cellId": cell_id, "yes": 0, "no": 0, "unsure": 0, "simulated": False,
           "bySource": {s: dict.fromkeys(FROST_SEEN, 0) for s in SOURCES}}
    for item in items:
        out[item["frostSeen"]] += 1
        out["bySource"][source_of(item)][item["frostSeen"]] += 1
        out["simulated"] = out["simulated"] or bool(item.get("simulated"))
    return out


def _validate(report: dict) -> None:
    """Raises ApiError 400, so the API can pass the message on as it is."""
    for field in ("farmerId", "cellId", "date", "frostSeen", "reportedAt"):
        if not report.get(field):
            raise ApiError.bad_request(f"report needs {field}")
    try:
        clock.parse_date(report["date"])
    except ValueError as err:
        raise ApiError.bad_request(str(err)) from err
    if report["frostSeen"] not in FROST_SEEN:
        raise ApiError.bad_request(f"frostSeen must be one of {', '.join(FROST_SEEN)}")
    if report.get("mode", "live") not in MODES:
        raise ApiError.bad_request(f"mode must be one of {', '.join(MODES)}")
    if report.get("source", "visitor") not in SOURCES:
        raise ApiError.bad_request(f"source must be one of {', '.join(SOURCES)}")


def save_report(report: dict) -> dict:
    """Store the report (`contracts/frost-report.request.json`), replacing this farmer's earlier
    one for the same night. `source` defaults to visitor; a demo report is always simulated.
    -> {reportId, source, area} with the area's counts including this report."""
    _validate(report)
    item = {"simulated": False, "lowLying": False, "mode": "live", "source": "visitor", **report}
    if item["source"] == "demo":
        item["simulated"] = True
    item = store.put_report(item)
    # counted from the query plus this item, so a lagging read can never miss the new report
    others = [r for r in store.reports_for_area(item["cellId"], item["date"]) if r["farmerId"] != item["farmerId"]]
    return {
        "reportId": ids.report_id(item["cellId"], item["date"], item["farmerId"]),
        "source": item["source"],
        "area": _counts(item["cellId"], [*others, item]),
    }


def report_status(cell_id: str, date: str, farmer_id: str) -> dict:
    """-> {frostSeen: this farmer's answer or None, area: the area's counts}."""
    items = store.reports_for_area(cell_id, date)
    mine = next((r for r in items if r["farmerId"] == farmer_id), None)
    return {"frostSeen": mine["frostSeen"] if mine else None, "area": _counts(cell_id, items)}


def _by_area(items: Iterable[dict]) -> dict[str, dict]:
    by_cell: dict[str, list[dict]] = {}
    for item in items:
        by_cell.setdefault(item["cellId"], []).append(item)
    return {cell_id: _counts(cell_id, rows) for cell_id, rows in sorted(by_cell.items())}


def counts_by_area(date: str) -> dict[str, dict]:
    """cellId -> {cellId, yes, no, unsure, simulated, bySource: {source: {yes, no, unsure}}}."""
    return _by_area(store.reports_for_date(date))


def reports_for_date(date: str) -> dict:
    """Every report of one night by area, plus one point per report
    (`contracts/reports.by-date.response.json`)."""
    items = store.reports_for_date(date)
    cells = []
    for cell_id, counts in _by_area(items).items():
        lat, lon = emos.cell_centre(cell_id)
        cells.append({"cellId": cell_id, "lat": lat, "lon": lon, **{k: v for k, v in counts.items() if k != "cellId"}})
    totals = {seen: sum(c[seen] for c in cells) for seen in FROST_SEEN}
    return {
        "date": date,
        "totals": {"reports": len(items), **totals},
        "cells": cells,
        "points": [_point(r) for r in items],
    }


def _point(report: dict) -> dict:
    return {"lat": report.get("lat"), "lon": report.get("lon"), "frostSeen": report["frostSeen"],
            "simulated": bool(report.get("simulated"))}


def what_we_said(risk: dict | None, low_lying: bool) -> dict | None:
    """The chance and band that farmer was given: the 5 C line for a low-lying field."""
    if risk is None:
        return None
    prob = risk["frostProbLowLying"] if low_lying else risk["frostProb"]
    return {"chancePct": score.chance_pct(prob), "band": risk["bandLowLying"] if low_lying else risk["band"]}


def recent_reports(limit: int = 50) -> list[dict]:
    """The latest morning taps, newest first, each with what we said that night. Archived nights
    with no stored Risk are re-scored from the archive (nothing is written)."""
    items = store.recent_reports(limit)
    risks = store.get_risks((r["cellId"], r["date"]) for r in items)
    rows = []
    for r in items:
        key = (r["cellId"], r["date"])
        if key not in risks:
            found = sources.archive(*key)
            if found is not None:
                risks[key] = score.risk_from(found, computed_at=clock.iso())
        risk = risks.get(key)
        rows.append({
            "date": r["date"],
            "mode": r.get("mode", "live"),
            "town": sources.area_label(r["cellId"]),  # curated, never the stored Risk's towns
            "cellId": r["cellId"],
            "frostSeen": r["frostSeen"],
            "source": source_of(r),
            "reportedAt": r["reportedAt"],
            "simulated": bool(r.get("simulated")),
            "lowLying": bool(r.get("lowLying")),
            "weSaid": what_we_said(risk, bool(r.get("lowLying"))),
        })
    return rows
