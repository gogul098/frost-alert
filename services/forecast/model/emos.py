"""Frost Alert EMOS inference: pure Python (no NumPy), safe to ship inside a small Lambda.

Model (fitted offline by services/forecast/training/fit_emos.py, coefficients in coefficients.json):
    tonight's station-air minimum  T ~ Normal(mu, sd)
    mu     = a0 + sum_i a_i * z_i            z_i = (x_i - mean_i) / sd_i   (all FEATURES)
    log sd = b0 + b_cloud * z_cloud + b_wind * z_wind
    frostProb = P(T <= 4.0 C) = 0.5 * (1 + erf((4.0 - mu) / (sd * sqrt(2))))

Live input (decision 2026-12-17): features come from the DETERMINISTIC Open-Meteo forecast API
(https://api.open-meteo.com/v1/forecast, default best_match model, hourly HOURLY_VARS,
timezone Asia/Kolkata) - the same kind of single deterministic run the model was trained and
tested on (previous-day runs). The 82-member ensemble was never tested on past data, so it is NOT
the main input; `ensemble_tmin_spread` only returns an optional extra number, labelled untested,
and it is not used by `predict`.

Forecast source flag `src_gfs`: measured 2026-12-17, the Open-Meteo previous-day archive's default
(best_match) temperature equals plain GFS up to 28 Dec 2023 and is a different, newer blend from
20 Jan 2024 on (gap in between). GFS ran ~2 C warm here. The flag lets the fit use the old winters
without learning their warm bias as if it were today's. Live and anything from 2024 on: src_gfs = 0.
The 2023-01-16 replay uses archived GFS forecasts, so it sets src_gfs = 1.

Lead time: training used the run made the day before; a 16:30 IST live run for tonight uses a
fresher run, which should be at least as accurate, so the spread is if anything slightly wide.

Local correction ("loop"): morning reports (station tmin, or a farmer's yes/no frost report) can
nudge a cell's mean with an exponentially weighted running bias, see `update_bias*`. The backtest
of this lives in model/accuracy.json -> "loopBacktest".
"""
from __future__ import annotations

import json
import math
from datetime import date as _date, datetime, timedelta

THRESHOLD_C = 4.0
# Band lines: the ONLY place to change them. After an edit, run
#   cd services/forecast/training && .venv/bin/python fit_emos.py   (regenerates every output)
AMBER_LINE = 0.15   # amber from this frost chance (set by the written cost/loss rule, 2026-12-18)
RED_LINE = 0.50     # red from this frost chance
BANDS = (("green", 0.0), ("amber", AMBER_LINE), ("red", RED_LINE))  # band starts at this chance
HOURLY_VARS = ["temperature_2m", "dew_point_2m", "relative_humidity_2m", "cloud_cover",
               "wind_speed_10m", "precipitation"]
FEATURES = ["tmin_fc", "dew20", "rh20", "cloud_night", "wind_night", "tmax_day",
            "doy_sin", "doy_cos", "lat", "lon", "elev", "src_gfs"]
SD_FEATURES = ["cloud_night", "wind_night", "src_gfs"]
NIGHT_START_H, NIGHT_END_H = 18, 8   # 18:00 on the date .. 08:00 next morning, IST, inclusive
DAY_START_H, DAY_END_H = 8, 17       # daytime max window on the date, IST, inclusive
SQRT2 = math.sqrt(2.0)


# ---------------------------------------------------------------- grid / bands
def cell_id(lat: float, lon: float) -> str:
    """Latitude/longitude floored to the 0.25 deg grid, e.g. 31.33, 75.58 -> '31.25_75.50'."""
    flat = math.floor(lat * 4 + 1e-9) / 4
    flon = math.floor(lon * 4 + 1e-9) / 4
    return f"{flat:.2f}_{flon:.2f}"


def cell_centre(cid: str) -> tuple[float, float]:
    la, lo = cid.split("_")
    return float(la) + 0.125, float(lo) + 0.125


def band_for(prob: float) -> str:
    out = BANDS[0][0]
    for name, start in BANDS:
        if prob >= start:
            out = name
    return out


# ---------------------------------------------------------------- features
def _parse(t: str) -> datetime:
    return datetime.strptime(t[:16], "%Y-%m-%dT%H:%M")


def night_features(hourly: dict, night_date: str, lat: float, lon: float,
                   elevation: float, src_gfs: int = 0) -> dict | None:
    """Features for the night that starts on the evening of `night_date` (YYYY-MM-DD, IST).

    `hourly` is an Open-Meteo hourly block in Asia/Kolkata time with plain variable names
    (HOURLY_VARS). Returns None if the night is not covered.
    `src_gfs` = 1 only for archived forecasts from before 2024 (see module docstring); live = 0."""
    d = _date.fromisoformat(night_date)
    start = datetime(d.year, d.month, d.day, NIGHT_START_H)
    end = datetime(d.year, d.month, d.day, NIGHT_END_H) + timedelta(days=1)
    day0 = datetime(d.year, d.month, d.day, DAY_START_H)
    day1 = datetime(d.year, d.month, d.day, DAY_END_H)
    at20 = datetime(d.year, d.month, d.day, 20)
    night = {v: [] for v in HOURLY_VARS}
    tday, dew20, rh20 = [], None, None
    for i, t in enumerate(hourly["time"]):
        ts = _parse(t)
        if start <= ts <= end:
            for v in HOURLY_VARS:
                x = hourly.get(v, [None] * (i + 1))[i]
                if x is not None:
                    night[v].append(float(x))
        if day0 <= ts <= day1:
            x = hourly["temperature_2m"][i]
            if x is not None:
                tday.append(float(x))
        if ts == at20:
            dew20 = hourly.get("dew_point_2m", [None] * (i + 1))[i]
            rh20 = hourly.get("relative_humidity_2m", [None] * (i + 1))[i]
    n_hours = int((end - start).total_seconds() // 3600) + 1
    if (len(night["temperature_2m"]) < n_hours - 2 or len(tday) < 6 or dew20 is None
            or rh20 is None or len(night["cloud_cover"]) < n_hours - 2
            or len(night["wind_speed_10m"]) < n_hours - 2):
        return None
    doy = d.timetuple().tm_yday
    ang = 2 * math.pi * doy / 365.25
    return {
        "tmin_fc": min(night["temperature_2m"]),
        "dew20": float(dew20),
        "rh20": float(rh20),
        "cloud_night": sum(night["cloud_cover"]) / len(night["cloud_cover"]),
        "wind_night": sum(night["wind_speed_10m"]) / len(night["wind_speed_10m"]),
        "tmax_day": max(tday),
        "doy_sin": math.sin(ang),
        "doy_cos": math.cos(ang),
        "lat": float(lat),
        "lon": float(lon),
        "elev": float(elevation),
        "src_gfs": int(src_gfs),
        # not model inputs, used for advice ("skip watering if rain or cloudy night")
        "precip_night": sum(night["precipitation"]) if night["precipitation"] else 0.0,
    }


def features_from_forecast(response: dict, night_date: str, lat: float | None = None,
                           lon: float | None = None) -> dict | None:
    """Live: features from a deterministic api.open-meteo.com/v1/forecast response.

    Request: hourly=temperature_2m,dew_point_2m,relative_humidity_2m,cloud_cover,
    wind_speed_10m,precipitation & timezone=Asia/Kolkata & forecast_days>=3.
    Pass the cell centre as lat/lon (training used the requested point, not the model grid point)."""
    lat = response["latitude"] if lat is None else lat
    lon = response["longitude"] if lon is None else lon
    return night_features(response["hourly"], night_date, lat, lon, response["elevation"])


def ensemble_tmin_spread(response: dict, night_date: str) -> float | None:
    """UNTESTED extra: std-dev across ensemble members of the night minimum.

    `response` from https://ensemble-api.open-meteo.com/v1/ensemble with
    models=ecmwf_ifs025,gfs025 & hourly=temperature_2m & timezone=Asia/Kolkata.
    Never validated on past data and not used by `predict`; show it only as context."""
    h = response["hourly"]
    d = _date.fromisoformat(night_date)
    start = datetime(d.year, d.month, d.day, NIGHT_START_H)
    end = datetime(d.year, d.month, d.day, NIGHT_END_H) + timedelta(days=1)
    idx = [i for i, t in enumerate(h["time"]) if start <= _parse(t) <= end]
    mins = []
    for k, series in h.items():
        if not k.startswith("temperature_2m_"):
            continue
        vals = [series[i] for i in idx if series[i] is not None]
        if len(vals) >= len(idx) // 2 and vals:
            mins.append(min(vals))
    if len(mins) < 2:
        return None
    m = sum(mins) / len(mins)
    return math.sqrt(sum((x - m) ** 2 for x in mins) / (len(mins) - 1))


# ---------------------------------------------------------------- model
def load_coefficients(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / SQRT2))


def predict(features: dict, coeffs: dict, bias_c: float = 0.0) -> dict:
    """-> {tminC, sdC, frostProb, band}. `bias_c` = local running correction added to the mean."""
    names, means, sds = coeffs["features"], coeffs["featureMeans"], coeffs["featureSds"]
    z = {n: (float(features[n]) - means[i]) / sds[i] for i, n in enumerate(names)}
    mc = coeffs["meanCoefs"]
    mu = mc["intercept"] + sum(mc[n] * z[n] for n in names) + bias_c
    sc = coeffs["sdCoefs"]
    sd = math.exp(sc["intercept"] + sum(sc[n] * z[n] for n in coeffs["sdFeatures"]))
    thr = coeffs.get("thresholdC", THRESHOLD_C)
    p = normal_cdf((thr - mu) / sd)
    return {"tminC": mu, "sdC": sd, "frostProb": p, "band": band_for(p)}


def rain_or_cloudy_night(features: dict, cloud_pct: float = 60.0, rain_mm: float = 1.0) -> bool:
    return features["cloud_night"] >= cloud_pct or features.get("precip_night", 0.0) >= rain_mm


# ---------------------------------------------------------------- local correction ("loop")
def update_bias(prev_bias: float, observed_tmin: float, predicted_mu: float,
                alpha: float = 0.1) -> float:
    """Exponentially weighted running mean of (observed - predicted mean), from a temperature
    report (station or sensor). `predicted_mu` is the uncorrected model mean for that night."""
    return (1 - alpha) * prev_bias + alpha * (observed_tmin - predicted_mu)


def update_bias_from_report(prev_bias: float, frost_reported: bool, predicted_mu: float,
                            predicted_sd: float, alpha: float = 0.1,
                            threshold_c: float = THRESHOLD_C) -> float:
    """Same, from a farmer's yes/no morning report. The report is turned into a pseudo
    temperature error: the mean of the model's own (uncorrected) forecast distribution cut at
    the threshold on the reported side, minus the forecast mean (truncated-normal mean)."""
    a = (threshold_c - predicted_mu) / predicted_sd
    pdf = math.exp(-0.5 * a * a) / math.sqrt(2 * math.pi)
    cdf = min(max(normal_cdf(a), 1e-9), 1 - 1e-9)
    err = -predicted_sd * pdf / cdf if frost_reported else predicted_sd * pdf / (1 - cdf)
    return (1 - alpha) * prev_bias + alpha * err
