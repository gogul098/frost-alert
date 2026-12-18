"""Pipeline steps of `frost-forecast-steps`, dispatched on `event["op"]`:

- `plan` (LoadAreas): the areas to score tonight; creates the run record.
- `closeNight` (CloseLastNight, and the 07:30 schedule): counts last night's morning reports.
- `scoreCell` (ScoreArea, inside the Map): one area's Risk, saved.
- `fetchTruth` (09:30 and 11:00 schedules): each station's SYNOP minimum for last night.
- `retrainField` (monthly schedule, Lambda `frost-field-retrain`): the field-frost model's monthly
  fit, test and promote-or-keep (`fieldmodel.monthly`).

Event shapes are the binding ones in shared/frostkit/README.md; outputs are the contract samples.
"""
from __future__ import annotations

import emos
from forecast import fieldmodel, learn, reports, score, sources, store, truth
from frostkit import clock, deps, ids, log, runs

MODES = ("live", "replay")
CLOSE_NIGHT_TRUTH_BUDGET_S = 30.0
# Sign-ups are public, so the plan is bounded whatever they do: the Step Functions payload (256 KB) and
# history (25,000 events) and tonight's time must hold. Station areas always stay; the other areas go
# by most farmers. An area's place names are the curated ones from the model files (sources.area_names),
# never the villages typed at sign-up, and at most a few.
MAX_AREAS = 150
MAX_TOWNS_PER_AREA = 5


def score_area(cell: dict, date: str, mode: str, run_id: str | None = None) -> dict:
    """Forecast (archive or Open-Meteo) -> Risk, saved. The area correction applies only while
    AREA_ADJUST is on."""
    cell_id = cell["cellId"]
    if mode == "replay":
        found = sources.archive(cell_id, date)
        if found is None:
            raise ValueError(f"no archived forecast for area {cell_id} on {date}")
    elif mode == "live":
        found = sources.live(cell_id, date)
    else:
        raise ValueError(f"mode must be one of {', '.join(MODES)}, not {mode!r}")
    towns = found["towns"] or sources.area_names(cell_id)  # never a village typed at sign-up
    risk = score.risk_from(found, computed_at=clock.iso(), run_id=run_id, correction=learn.correction_for(cell_id),
                           towns=towns)
    field = fieldmodel.for_risk(risk)  # None unless FIELD_MODEL is on and a model was promoted
    if field is not None:
        risk["fieldFrost"] = field
    return store.put_risk(risk)


def plan(event: dict) -> dict:
    """-> `contracts/step.loadareas.output.json`. Replay keeps the areas with farmers and archived
    data for that date and refuses dates that are not archived. Live makes the call for the
    coming evening, today's India date, whatever the hour (a run at 01:54 calls tonight; the
    16:30 run re-scores the same night), for every area with farmers and every station area
    (with `farmers: 0` where none signed up). Reading "last night" stays `clock.night_date()`."""
    mode = event.get("mode", "live")
    if mode == "live":
        date = clock.today()
    elif mode == "replay":
        date = event.get("date") or ""
        clock.parse_date(date)
        if not sources.is_archived(date):
            raise ValueError(f"{date} is not an archived night")
    else:
        raise ValueError(f"mode must be one of {', '.join(MODES)}, not {mode!r}")
    cells = deps.farmers().list_cells()["cells"]
    if mode == "replay":
        archived = sources.archived_cells(date)
        cells = [c for c in cells if c["cellId"] in archived]
    else:
        have = {c["cellId"] for c in cells}
        cells += [{"cellId": a["cellId"], "towns": a["towns"], "farmers": 0}
                  for a in sources.station_areas() if a["cellId"] not in have]
    cells = [{"cellId": c["cellId"], "lat": c.get("lat", emos.cell_centre(c["cellId"])[0]),
              "lon": c.get("lon", emos.cell_centre(c["cellId"])[1]),
              "towns": sources.area_names(c["cellId"])[:MAX_TOWNS_PER_AREA],
              "farmers": c.get("farmers", 0)} for c in cells]
    cells = _bounded(cells, date)
    run_id = event.get("runId") or ids.run_id(date)
    trigger = event.get("trigger", "schedule")
    runs.create(date, run_id, mode, trigger, cells_total=len(cells))
    log.event("run_planned", runId=run_id, date=date, mode=mode, trigger=trigger, cells=len(cells))
    return {"runId": run_id, "date": date, "mode": mode, "trigger": trigger, "cells": cells, "cellsTotal": len(cells)}


def _bounded(cells: list[dict], date: str) -> list[dict]:
    """At most MAX_AREAS areas, in plan order: every station area, then the areas with the most farmers."""
    if len(cells) <= MAX_AREAS:
        return cells
    stations = {a["cellId"] for a in sources.station_areas()}
    others = sorted((c for c in cells if c["cellId"] not in stations), key=lambda c: -c["farmers"])
    room = max(0, MAX_AREAS - sum(1 for c in cells if c["cellId"] in stations))
    kept = stations | {c["cellId"] for c in others[:room]}
    out = [c for c in cells if c["cellId"] in kept]
    log.event("areas_capped", level="error", date=date, areas=len(cells), kept=len(out), cap=MAX_AREAS)
    return out


def close_night(event: dict) -> dict:
    """Count last night's morning reports per area (and, with AREA_ADJUST on, learn from them).
    In the pipeline `date` is the run's evening and the night before it is closed; the 07:30
    schedule sends no date and closes last night. A live close also fetches any station reading
    the morning runs missed (short budget, so the evening run is not held up). Idempotent."""
    closed = clock.add_days(event["date"], -1) if event.get("date") else clock.night_date()
    by_area = reports.counts_by_area(closed)
    totals = {seen: sum(c[seen] for c in by_area.values()) for seen in reports.FROST_SEEN}
    by_source = {src: sum(sum(c["bySource"][src].values()) for c in by_area.values()) for src in reports.SOURCES}
    log.event("night_closed", date=closed, areas=len(by_area), **totals)
    out = {"closedDate": closed, "reports": totals, "reportsBySource": by_source,
           "areaAdjust": "on" if learn.enabled() else "off"}
    if event.get("mode", "live") == "live":
        out["truth"] = truth.fetch_truth(closed, budget_s=CLOSE_NIGHT_TRUTH_BUDGET_S)
    if learn.enabled():
        out["areasUpdated"] = learn.apply(closed)["areasUpdated"]
    return out


def fetch_truth(event: dict) -> dict:
    """Station readings for `date` (default: last night) -> truth.fetch_truth's summary."""
    return truth.fetch_truth(event.get("date") or clock.night_date())


def score_cell(event: dict) -> dict:
    """-> `contracts/step.scorearea.output.json`."""
    cell = event.get("cell") or {"cellId": event["cellId"]}
    run_id, date, mode = event.get("runId"), event["date"], event["mode"]
    scored_before = (store.get_risk(cell["cellId"], date) or {}).get("runId") == run_id
    risk = score_area(cell, date, mode, run_id)
    if run_id and not scored_before:  # a retried step never counts an area twice
        runs.add_progress(date, run_id, cellsScored=1)
    log.event("area_scored", runId=run_id, date=date, cell=risk["cellId"], band=risk["band"],
              frostProb=risk["frostProb"], source=risk["source"])
    return {"runId": run_id, "date": date, "mode": mode, "risk": risk}


def retrain_field(event: dict) -> dict:
    """`{"op": "retrainField", "testMonth"?: "YYYY-MM", "force"?: bool}` -> the month's record.
    No `testMonth`: the month before this one. Safe to repeat: a month already judged is returned as it was."""
    return fieldmodel.monthly(event.get("testMonth"), force=bool(event.get("force")))


STEPS = {"plan": plan, "closeNight": close_night, "scoreCell": score_cell, "fetchTruth": fetch_truth,
         "retrainField": retrain_field}


def handler(event: dict, context: object = None) -> dict:
    op = event.get("op")
    if op not in STEPS:
        raise ValueError(f"unknown op {op!r}; expected one of {', '.join(STEPS)}")
    return STEPS[op](event)
