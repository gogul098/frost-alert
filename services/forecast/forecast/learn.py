"""Area adjustment. Off unless `AREA_ADJUST=on` (set by the evidence rule, never by default).

Each area keeps one running correction of its forecast minimum, moved at most once per night:
- `apply_truth`: from the station's SYNOP minimum, `emos.update_bias` (the backtested loop);
- `apply`: from people's yes/no answers (volunteer and relayed only; never demo or visitor),
  `emos.update_bias_from_report`, when a night has at least 3 of them and a clear majority.
Both use the weight the fit script chose on training winters, read from accuracy.json, and the
night's mean without correction from its stored Risk.
"""
from __future__ import annotations

import os

import emos
from forecast import reports, score, sources, store
from frostkit import clock, log

MIN_REPORTS = 3
LOOKBACK_NIGHTS = 7  # a run also picks up nights it missed, up to a week back
DEFAULT_ALPHA = 0.1
LEARNING_SOURCES = ("volunteer", "relayed")


def enabled() -> bool:
    return os.environ.get("AREA_ADJUST", "off").strip().lower() == "on"


def alpha() -> float:
    """The weight backtested on the training winters (all strips, else today's source only)."""
    loop = sources.accuracy().get("loopBacktest", {})
    for key in ("allStrips", "currentSourceOnly"):
        if "alpha" in loop.get(key, {}):
            return float(loop[key]["alpha"])
    return DEFAULT_ALPHA


def correction_for(cell_id: str) -> dict:
    """What scoring adds to the mean: {areaCorrectionC, reportsUsed, correctionFrom, truthNightsUsed}."""
    state = store.get_area(cell_id) if enabled() else None
    if not state:
        return {"areaCorrectionC": 0.0, "reportsUsed": 0, "correctionFrom": None, "truthNightsUsed": 0}
    return {"areaCorrectionC": float(state["areaCorrectionC"]), "reportsUsed": int(state.get("reportsUsed", 0)),
            "correctionFrom": state.get("source"), "truthNightsUsed": int(state.get("nightsUsed", 0))}


def next_state(state: dict, yes: int, no: int, mean_model: float, sd: float, night: str, a: float) -> dict | None:
    """The area's state after one night of yes/no answers, or None when the night does not count
    (fewer than MIN_REPORTS answers, or a tie)."""
    if yes + no < MIN_REPORTS or yes == no:
        return None
    correction = emos.update_bias_from_report(state["areaCorrectionC"], yes > no, mean_model, sd, a)
    return {**state, "areaCorrectionC": round(correction, 6), "reportsUsed": state["reportsUsed"] + yes + no,
            "nightsApplied": state["nightsApplied"] + 1, "lastAppliedDate": night, "source": "reports"}


def next_state_from_reading(state: dict, observed_tmin: float, mean_model: float, night: str, a: float) -> dict:
    """The area's state after one station reading."""
    correction = emos.update_bias(state["areaCorrectionC"], observed_tmin, mean_model, a)
    return {**state, "areaCorrectionC": round(correction, 6), "nightsUsed": state["nightsUsed"] + 1,
            "nightsApplied": state["nightsApplied"] + 1, "lastAppliedDate": night, "source": "station"}


def _fresh(cell_id: str) -> dict:
    return {"cellId": cell_id, "areaCorrectionC": 0.0, "reportsUsed": 0, "nightsUsed": 0, "nightsApplied": 0,
            "lastAppliedDate": "", "source": None}


def _state(states: dict[str, dict], cell_id: str) -> dict:
    if cell_id not in states:
        states[cell_id] = {**_fresh(cell_id), **(store.get_area(cell_id) or {})}
    return states[cell_id]


def _nights(date: str) -> list[str]:
    return [clock.add_days(date, -back) for back in range(LOOKBACK_NIGHTS - 1, -1, -1)]


def _model_forecast(cell_id: str, night: str) -> tuple[float, float] | None:
    """The night's uncorrected mean and spread: from the stored Risk, else from the archive."""
    risk = store.get_risk(cell_id, night)
    if risk is None:
        found = sources.archive(cell_id, night)
        if found is None:
            return None
        risk = score.risk_from(found, computed_at=clock.iso())
    return float(risk["tminModelC"]), float(risk["sdC"])


def _save(changed: dict[str, dict], event: str, date: str, a: float) -> dict:
    stamp = clock.iso()
    store.put_areas({**state, "updatedAt": stamp} for state in changed.values())
    log.event(event, date=date, areas=len(changed), alpha=a)
    return {"areaAdjust": "on", "areasUpdated": len(changed)}


def apply(date: str) -> dict:
    """Fold people's yes/no answers of every night up to `date` that an area has not used yet.
    Idempotent: a night at or before an area's `lastAppliedDate` is never used again."""
    if not enabled():
        return {"areaAdjust": "off", "areasUpdated": 0}
    a, states, changed = alpha(), {}, {}
    for night in _nights(date):
        for cell_id, counts in reports.counts_by_area(night).items():
            yes = sum(counts["bySource"][s]["yes"] for s in LEARNING_SOURCES)
            no = sum(counts["bySource"][s]["no"] for s in LEARNING_SOURCES)
            if yes + no < MIN_REPORTS:
                continue
            state = _state(states, cell_id)
            if state["lastAppliedDate"] >= night:
                continue
            forecast = _model_forecast(cell_id, night)
            new = forecast and next_state(state, yes, no, *forecast, night, a)
            if new:
                states[cell_id] = changed[cell_id] = new
    return _save(changed, "areas_adjusted_from_reports", date, a)


def apply_truth(date: str) -> dict:
    """Fold each station area's SYNOP minimum of every night up to `date` that the area has not
    used yet, oldest first. Idempotent."""
    if not enabled():
        return {"areaAdjust": "off", "areasUpdated": 0}
    a, states, changed = alpha(), {}, {}
    areas = {area["cellId"] for area in sources.station_areas()}
    for night in _nights(date):
        for risk in store.risks_for_date(night):
            cell_id = risk["cellId"]
            if (cell_id not in areas or risk["observedSource"] != "synop" or risk["observedTminC"] is None
                    or risk.get("tminModelC") is None):
                continue
            state = _state(states, cell_id)
            if state["lastAppliedDate"] >= night:
                continue
            states[cell_id] = changed[cell_id] = next_state_from_reading(
                state, float(risk["observedTminC"]), float(risk["tminModelC"]), night, a)
    return _save(changed, "areas_adjusted_from_station", date, a)
