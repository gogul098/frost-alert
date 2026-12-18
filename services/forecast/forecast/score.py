"""Turn one area-night's forecast features into a Risk. Pure: no I/O, no clock, no environment.

`emos.predict` gives the mean and spread of the night's station-air minimum and the 4 C chance;
the low-lying 5 C chance is read off the same Normal distribution.
"""
from __future__ import annotations

import emos

LOW_LYING_THRESHOLD_C = 5.0  # stated assumption for low-lying fields, not a fitted value
INPUT_KEYS = ("tmin_fc", "dew20", "rh20", "cloud_night", "wind_night", "tmax_day", "precip_night")
NEXT_NIGHTS = 3  # tonight and the two nights after it


def chance_pct(frost_prob: float) -> int:
    """The one number on the card, in the text and in the voice note."""
    return round(frost_prob * 100)


def outcome(band: str, frost_observed: bool) -> str:
    """Score one night: amber or red counts as an alert; a frost-risk morning is a hit or a miss."""
    alerted = band != "green"
    if frost_observed:
        return "hit" if alerted else "miss"
    return "falseAlarm" if alerted else "quiet"


def _night(features: dict, coeffs: dict, correction: float) -> dict:
    """Mean, spread and the 4 C and 5 C chances, with and without the area correction."""
    model = emos.predict(features, coeffs)
    corrected = emos.predict(features, coeffs, bias_c=correction)
    sd = model["sdC"]
    return {
        "meanModel": model["tminC"],
        "mean": corrected["tminC"],
        "sd": sd,
        "p4": corrected["frostProb"],
        "p4Model": model["frostProb"],
        "p5": emos.normal_cdf((LOW_LYING_THRESHOLD_C - corrected["tminC"]) / sd),
        "p5Model": emos.normal_cdf((LOW_LYING_THRESHOLD_C - model["tminC"]) / sd),
    }


def _prob(p: float) -> float:
    return round(p, 6)


def _next_night(date: str, n: dict) -> dict:
    p4, p5 = _prob(n["p4"]), _prob(n["p5"])
    return {
        "date": date,
        "frostProb": p4,
        "chancePct": chance_pct(p4),
        "band": emos.band_for(n["p4"]),
        "frostProbLowLying": p5,
        "chancePctLowLying": chance_pct(p5),
        "bandLowLying": emos.band_for(n["p5"]),
    }


def make_risk(features: dict, coeffs: dict, area_correction: float, meta: dict) -> dict:
    """One area's Risk for one night (`contracts/risk.response.json`).

    features: `emos.FEATURES` (+ `precip_night`) for the night.
    coeffs: the coefficients the archive names, or the final model for live nights.
    area_correction: degrees C added to the mean (0.0 while the area adjustment is off).
    meta: cellId, date, lat, lon, towns, source, computedAt; optional runId, reportsUsed,
          correctionFrom ("station" | "reports"), truthNightsUsed and `following`:
          `[{"date", "features"}]` for the nights after this one.
    """
    tonight = _night(features, coeffs, area_correction)
    following = [_next_night(f["date"], _night(f["features"], coeffs, area_correction))
                 for f in meta.get("following", ())]
    return {
        "cellId": meta["cellId"],
        "date": meta["date"],
        "runId": meta.get("runId"),
        "lat": meta["lat"],
        "lon": meta["lon"],
        "towns": list(meta.get("towns", [])),
        "tminC": round(tonight["mean"], 4),
        "sdC": round(tonight["sd"], 4),
        "frostProb": _prob(tonight["p4"]),
        "band": emos.band_for(tonight["p4"]),
        "frostProbLowLying": _prob(tonight["p5"]),
        "bandLowLying": emos.band_for(tonight["p5"]),
        "frostProbModel": _prob(tonight["p4Model"]),
        "frostProbModelLowLying": _prob(tonight["p5Model"]),
        "tminModelC": round(tonight["meanModel"], 4),
        "areaCorrectionC": round(float(area_correction), 4),
        "reportsUsed": int(meta.get("reportsUsed", 0)),
        "correctionFrom": meta.get("correctionFrom") if area_correction else None,
        "truthNightsUsed": int(meta.get("truthNightsUsed", 0)),
        "rainOrCloudyNight": emos.rain_or_cloudy_night(features),
        "inputs": {k: round(float(features[k]), 2) for k in INPUT_KEYS if features.get(k) is not None},
        "next3Nights": [_next_night(meta["date"], tonight), *following][:NEXT_NIGHTS],
        "modelVersion": coeffs.get("modelVersion", "emos-v1"),
        "source": meta["source"],
        "computedAt": meta["computedAt"],
    }


def risk_from(found: dict, *, computed_at: str, run_id: str | None = None, correction: dict | None = None,
              towns: list[str] | None = None) -> dict:
    """make_risk over a forecast as `sources.archive` or `sources.live` return it. `correction`
    is `learn.correction_for(cell)`; None means no area correction."""
    correction = correction or {}
    meta = {
        "cellId": found["cellId"],
        "date": found["date"],
        "lat": found["lat"],
        "lon": found["lon"],
        "towns": found["towns"] if towns is None else towns,
        "source": found["source"],
        "following": found["following"],
        "runId": run_id,
        "reportsUsed": correction.get("reportsUsed", 0),
        "correctionFrom": correction.get("correctionFrom"),
        "truthNightsUsed": correction.get("truthNightsUsed", 0),
        "computedAt": computed_at,
    }
    return make_risk(found["features"], found["coefficients"], correction.get("areaCorrectionC", 0.0), meta)
