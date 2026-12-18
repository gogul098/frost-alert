"""The live record: every scheduled night since the first one. One row per score-town area (all
station areas) plus every area where a volunteer answered, with our call, the station's reading
and its outcome, and the morning answers kept apart by who gave them."""
from __future__ import annotations

import emos
from forecast import reports, sources, store
from forecast.score import chance_pct, outcome
from frostkit import clock, contracts, runs

BANDS = ("green", "amber", "red")
PEOPLE = ("volunteer", "relayed", "visitor")
OUTCOMES = ("hit", "miss", "falseAlarm", "quiet")
# whole-degree airport readings cannot settle a night this close to the line
METAR_UNSURE_C = (emos.THRESHOLD_C - 1.0, emos.THRESHOLD_C + 1.0)
RUN_DEADLINE = "17:30"  # IST: a night with no finished or running call by then has failed
FAILED_STATES = ("failed", "missing")


def run_state(date: str, run: dict | None) -> str:
    """`done`, `running`, `failed` (the run failed), `missing` (no run by 17:30 IST that evening)
    or `notYet` (no run, and it is not 17:30 yet). `failed` and `missing` must never look green."""
    if run:
        return {runs.DONE: "done", runs.FAILED: "failed"}.get(run["status"], "running")
    return "missing" if clock.iso() >= f"{date}T{RUN_DEADLINE}:00+05:30" else "notYet"


def run_check(date: str) -> dict:
    """-> {date, runState, failed, run}: the latest live run for that evening and what it means."""
    run = runs.latest(date, mode="live")
    state = run_state(date, run)
    return {"date": date, "runState": state, "failed": state in FAILED_STATES, "run": run}


def night_outcome(risk: dict | None) -> str | None:
    """hit / miss / falseAlarm / quiet from the reading; `unscored` for a METAR reading near the
    line; None until there is both a call and a reading."""
    if not risk or risk.get("band") is None or risk.get("observedTminC") is None:
        return None
    observed = risk["observedTminC"]
    if risk.get("observedSource") == "metar" and METAR_UNSURE_C[0] <= observed <= METAR_UNSURE_C[1]:
        return "unscored"
    return outcome(risk["band"], observed <= emos.THRESHOLD_C)


def area_row(area: dict, risk: dict | None, counts: dict | None) -> dict:
    """One area on one night. `area`: {cellId, towns, station}."""
    called = bool(risk and risk.get("band"))
    by_source = (counts or {}).get("bySource", {})
    reading = risk or {}
    return {
        "town": area["towns"][0] if area["towns"] else None,
        "towns": list(area["towns"]),
        "cellId": area["cellId"],
        "station": area.get("station"),
        "chancePct": chance_pct(risk["frostProb"]) if called else None,
        "band": risk["band"] if called else None,
        "frostProbModel": risk.get("frostProbModel") if called else None,
        "areaCorrectionC": risk.get("areaCorrectionC") if called else None,
        "observedTminC": reading.get("observedTminC"),
        "observedSource": reading.get("observedSource"),
        "observedAt": reading.get("observedAt"),
        "outcome": night_outcome(risk),
        "reports": {seen: (counts or {}).get(seen, 0) for seen in reports.FROST_SEEN},
        "reportsBySource": {src: dict(by_source.get(src) or dict.fromkeys(reports.FROST_SEEN, 0)) for src in PEOPLE},
    }


def score_areas() -> list[dict]:
    """The areas every night shows, from demo.json `scoreTowns` (all station towns), in that
    order; two towns in one area make one row."""
    stations = {a["cellId"]: a for a in sources.station_areas()}
    by_name = {t["name"]: t for t in sources.towns()}
    names = contracts.demo().get("scoreTowns") or [n for a in stations.values() for n in a["towns"]]
    areas: dict[str, dict] = {}
    for name in names:
        if name in by_name:
            cell_id = by_name[name]["cellId"]
            area = areas.setdefault(cell_id, {"cellId": cell_id, "towns": [],
                                              "station": stations.get(cell_id, {}).get("station")})
            area["towns"].append(name)
    return list(areas.values())


def night_row(date: str, run: dict | None, risks: list[dict], counts: dict[str, dict], areas: list[dict]) -> dict:
    by_cell = {r["cellId"]: r for r in risks}
    shown = {a["cellId"] for a in areas}
    volunteered = [
        {"cellId": cell_id, "towns": sources.area_names(cell_id) or [sources.area_label(cell_id)], "station": None}
        for cell_id, c in counts.items()
        if cell_id not in shown and any(sum(c["bySource"][src].values()) for src in ("volunteer", "relayed"))
    ]
    called = [r for r in risks if r.get("band")]
    state = run_state(date, run)
    return {
        "date": date,
        "runStatus": run["status"] if run else None,
        "runId": run["runId"] if run else None,
        "issuedAt": run.get("finishedAt") if run and run["status"] == runs.DONE else None,
        "trigger": run.get("trigger") if run else None,
        "runState": state,
        "failed": state in FAILED_STATES,
        "areas": {band: sum(1 for r in called if r["band"] == band) for band in BANDS},
        "rows": [area_row(a, by_cell.get(a["cellId"]), counts.get(a["cellId"])) for a in [*areas, *volunteered]],
    }


def totals(nights: list[dict]) -> dict:
    """Totals over the rows: calls made, calls checked against a reading, outcomes, answers."""
    rows = [row for night in nights for row in night["rows"]]
    out = {"nights": len(nights), "calls": sum(1 for r in rows if r["band"]),
           "checked": sum(1 for r in rows if r["outcome"] in OUTCOMES)}
    for name, key in (("hits", "hit"), ("misses", "miss"), ("falseAlarms", "falseAlarm"), ("quiet", "quiet")):
        out[name] = sum(1 for r in rows if r["outcome"] == key)
    for src in PEOPLE:
        out[f"{src}Answers"] = sum(sum(r["reportsBySource"][src].values()) for r in rows)
    return out


def live_nights(since: str) -> dict:
    """From `since` to today, oldest first, with totals over the rows. A past night with no run still
    gets a row (runState `missing`); today's night appears as soon as its run exists (at any hour, so
    also a run started by hand before 12:00 IST), or from 17:30 IST without one (`missing`, `failed:
    true`). `issuedAt` is when the night's run finished, `trigger` what started it.
    -> {liveNights, totals}"""
    areas = score_areas()
    last = clock.today()
    nights = []
    day = since
    while day <= last:
        run = runs.latest(day, mode="live")
        if day == last and run_state(day, run) == "notYet":
            break
        nights.append(night_row(day, run, store.risks_for_date(day), reports.counts_by_area(day), areas))
        day = clock.add_days(day, 1)
    return {"liveNights": nights, "totals": totals(nights)}
