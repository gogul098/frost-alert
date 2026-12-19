"""The benchmark's data table: the emos-v1 table from fit_emos.load(), plus the C1 inputs.

Added columns (protocol, "Data and inputs"):
  t20           forecast 2 m temperature at 20:00 IST on D (temperature_2m_previous_day1, cached
                Open-Meteo previous-runs files written by download.py; no new download)
  dpd20         t20 - dew20 (dew-point depression at 20:00)
  prev_obs      official minimum in the 03 UTC SYNOP of the morning of D (data/raw/synop_tn.csv,
                morningDate == D). SYNOP only: a Meteostat calendar-day value can include hours after
                16:30 IST on D, so it is never used here.
  prev_err      forecast minimum for night D-1 (station_nights.csv) minus prev_obs
  prev_missing  1 if either is unavailable; then prev_obs = prev_err = 0 (same rule in every fold)
Provenance columns (for the leakage check): prev_obs_time, prev_fc_night.
"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
TRAINING = HERE.parent
sys.path.insert(0, str(TRAINING))
sys.path.insert(0, str(HERE))
import download  # noqa: E402
import feature_sources  # noqa: E402
import fit_emos  # noqa: E402

FEATURES = list(fit_emos.FEATURES)          # emos-v1 mean inputs (12)
SD_FEATURES = list(fit_emos.SD_FEATURES)    # emos-v1 spread inputs (3)
C1_MEAN = FEATURES + ["t20", "prev_obs", "prev_err", "prev_missing"]
C1_SD = SD_FEATURES + ["dpd20"]
C5_INPUTS = C1_MEAN + ["dpd20"]             # coordinates (lat, lon, elev) are already in FEATURES


def _t20_lookup() -> dict[tuple[str, str], float]:
    meta = download.station_meta()
    out = {}
    for sid, _, _ in download.STATIONS:
        loc = meta[sid]["location"]
        for y in download.WINTERS:
            start, end = download.window(y)
            resp = json.loads((download.OM_DIR / f"prev_st{sid}_{start}_{end}.json").read_text())
            assert abs(resp["latitude"] - loc["latitude"]) < 0.2, (sid, y)
            h = resp["hourly"]
            for t, v in zip(h["time"], h["temperature_2m_previous_day1"], strict=True):
                if t.endswith("T20:00") and v is not None:
                    out[(sid, t[:10])] = float(v)
    return out


def build() -> tuple[pd.DataFrame, dict]:
    df, meta = fit_emos.load()
    t20 = _t20_lookup()
    df["t20"] = [t20.get((s, d), np.nan) for s, d in zip(df.station, df.date, strict=True)]
    if df.t20.isna().any():
        raise SystemExit(f"t20 missing on {int(df.t20.isna().sum())} nights that have the other inputs")
    df["dpd20"] = df.t20 - df.dew20

    syn = pd.read_csv(download.RAW / "synop_tn.csv", dtype={"station": str}).dropna(subset=["tn"])
    tn = {(s, m): float(v) for s, m, v in zip(syn.station, syn.morningDate, syn.tn, strict=True)}
    raw = pd.read_csv(download.RAW / "station_nights.csv", dtype={"station": str}).dropna(subset=["tmin_fc"])
    fc = {(s, d): float(v) for s, d, v in zip(raw.station, raw.date, raw.tmin_fc, strict=True)}

    obs, err, miss, obs_time, fc_night = [], [], [], [], []
    for s, d in zip(df.station, df.date, strict=True):
        prev_night = (date.fromisoformat(d) - timedelta(days=1)).isoformat()
        o = tn.get((s, d))                  # SYNOP whose morningDate is D (night D-1 -> D)
        f = fc.get((s, prev_night))
        if o is None or f is None:
            obs.append(0.0)
            err.append(0.0)
            miss.append(1)
        else:
            obs.append(o)
            err.append(f - o)
            miss.append(0)
        obs_time.append(f"{d}T08:30" if o is not None else None)
        fc_night.append(prev_night if f is not None else None)
    df["prev_obs"], df["prev_err"], df["prev_missing"] = obs, err, miss
    df["prev_obs_time"], df["prev_fc_night"] = obs_time, fc_night
    info = {"rows": int(len(df)), "prevMissing": int(df.prev_missing.sum()),
            "prevMissingSourceSubset": int(df[df.src_gfs == 0].prev_missing.sum()),
            "prevObsMissingSynop": int(sum(t is None for t in obs_time)),
            "prevForecastMissing": int(sum(n is None for n in fc_night))}
    return df, {**meta, "benchmarkFeatures": info}


def check_provenance(df: pd.DataFrame) -> None:
    """Fail loudly if any added input could not have been known by 16:30 IST on evening D."""
    used = sorted(set(C1_MEAN + C1_SD + C5_INPUTS))
    days = sorted({date.fromisoformat(d) for d in df.date})
    feature_sources.check_inputs(used, days)
    for d, t, n in zip(df.date, df.prev_obs_time, df.prev_fc_night, strict=True):
        feature_sources.check_row_provenance(d, t if isinstance(t, str) else None,
                                             n if isinstance(n, str) else None)
    # the previous-morning reading is the truth of the previous night, never of this night
    prev = df.set_index(["station", "date"])
    for s, d, o, m in zip(df.station, df.date, df.prev_obs, df.prev_missing, strict=True):
        if m:
            continue
        pn = (date.fromisoformat(d) - timedelta(days=1)).isoformat()
        if (s, pn) in prev.index and prev.loc[(s, pn), "truth_source"] == "synop":
            assert abs(prev.loc[(s, pn), "obs"] - o) < 1e-9, (s, d)
