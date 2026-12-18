"""The winter test: one town, one past winter, every evening's call beside the next morning's
station reading. Also the morning truth for any archived or live area-night."""
from __future__ import annotations

import emos
from forecast import sources, store
from forecast.score import chance_pct, outcome
from frostkit import contracts
from frostkit.errors import ApiError

STRIP_KEYS = (
    "date", "forecastTminC", "predictedTminC", "sdC", "frostProb", "band", "observedTminC",
    "frostObserved", "simpleRuleAlert", "frostProbCorrectedYesNoReports", "bandCorrectedYesNoReports",
    "truthSource", "truthQuotable",
)
SUMMARY_SKIP = ("winter", "coefficients", "nightsDetail")
SOURCE_LABELS = {
    "synop": "08:30 weather report (SYNOP), tenths of a degree",
    "metar": "Airport report (METAR), whole degrees",
    "typed": "Typed by hand from the weather bulletin",
    "archive": "Station minimum from the model files",
}
ARCHIVE_LABELS = {  # the model files say which source each archived reading came from
    "synop": "08:30 weather report (SYNOP), from the archive",
    "meteostat": "Meteostat daily minimum (SYNOP missing that morning)",
}


def strip_row(row: dict) -> dict:
    """One evening of the strip: the fit script's fields, plus the chance and the outcome
    (for the plain call and for the call corrected by stand-in morning reports)."""
    out = {k: row[k] for k in STRIP_KEYS if k in row}
    out["chancePct"] = chance_pct(row["frostProb"])
    out["outcome"] = outcome(row["band"], row["frostObserved"])
    if "bandCorrectedYesNoReports" in row:
        out["chancePctCorrectedYesNoReports"] = chance_pct(row["frostProbCorrectedYesNoReports"])
        out["outcomeCorrectedYesNoReports"] = outcome(row["bandCorrectedYesNoReports"], row["frostObserved"])
    return out


def season(town: str, winter: str) -> dict:
    """The strip for `/data/season/<town>_<winter>.json` (`contracts/season.response.json`).
    Called by the export script, not by the API. Unknown town or winter -> ApiError 404."""
    doc = sources.season_file(town)
    if doc is None:
        raise ApiError.not_found(f"no season file for town {town!r}")
    chosen = next((w for w in doc["winters"] if w["winter"] == winter), None)
    if chosen is None:
        raise ApiError.not_found(f"no winter {winter!r} for town {town!r}")
    coeffs_file = chosen.get("coefficients")
    return {
        "town": town,
        "station": doc["station"],
        "name": doc["name"],
        "state": doc["state"],
        "lat": doc["lat"],
        "lon": doc["lon"],
        "cellId": emos.cell_id(doc["lat"], doc["lon"]),
        "winter": winter,
        "method": doc["method"],
        "modelVersion": sources.coefficients(coeffs_file)["modelVersion"] if coeffs_file else doc["modelVersion"],
        "thresholdC": doc["thresholdC"],
        "ruleC": doc["ruleC"],
        "summary": {k: v for k, v in chosen.items() if k not in SUMMARY_SKIP},
        "availableTowns": sources.season_towns(),
        "availableWinters": [w["winter"] for w in doc["winters"]],
        "demoFarmerIds": dict(contracts.demo().get("demoFarmers", {})),
        "nights": [strip_row(r) for r in chosen["nightsDetail"]],
    }


def truth(cell_id: str, date: str) -> dict | None:
    """The station's morning minimum for that area-night: from the model files for archived
    nights (`archive`); for live nights, the reading on the Risk (`synop`, `metar` or `typed`).
    -> {observedTminC, frostRisk, station, source, sourceLabel, typedByHand, observedSource,
        observedStation, observedAt, metarMinC} or None. `source` = `observedSource`."""
    reading = sources.station_reading(cell_id, date)
    if reading is not None:
        out = _truth({"observedTminC": reading["observedTminC"], "observedSource": "archive",
                      "observedStation": reading["stationId"]}, reading["station"])
        out["sourceLabel"] = ARCHIVE_LABELS.get(reading["truthSource"], out["sourceLabel"])
        out["quotable"] = reading["quotable"]
        return out
    risk = store.get_risk(cell_id, date)
    if risk and risk["observedTminC"] is not None:
        station = sources.station_name(risk["observedStation"]) or sources.area_label(cell_id)
        return _truth(risk, station)
    return None


def _truth(reading: dict, station: str | None) -> dict:
    source = reading["observedSource"]
    return {
        "observedTminC": reading["observedTminC"],
        "frostRisk": reading["observedTminC"] <= emos.THRESHOLD_C,
        "station": station,
        "source": source,
        "sourceLabel": SOURCE_LABELS.get(source, source),
        "typedByHand": source == "typed",
        "quotable": True,
        **{f: reading.get(f) for f in store.TRUTH_FIELDS if f != "observedTminC"},
    }
