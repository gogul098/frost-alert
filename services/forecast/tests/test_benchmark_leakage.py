"""Protocol leakage test for the model benchmark (services/forecast/RESEARCH.md, "Data and inputs").

Written before any candidate was fitted. It must fail if an input's source time is later than
16:30 IST on evening D. The declaration check is standard library only; the check on the built
table needs the training virtualenv (numpy, pandas, scipy) and the raw data, and skips without them.
"""
from __future__ import annotations

import importlib.util
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

EXP = Path(__file__).resolve().parents[1] / "training" / "experiments"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"benchmark_{name}", EXP / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


fs = _load("feature_sources")
WINTER_DAYS = [date(2022, 12, 1) + timedelta(days=i) for i in range(90)] + \
              [date(2025, 12, 1) + timedelta(days=i) for i in range(90)]
CANDIDATE_INPUTS = ["tmin_fc", "dew20", "rh20", "cloud_night", "wind_night", "tmax_day", "doy_sin",
                    "doy_cos", "lat", "lon", "elev", "src_gfs", "t20", "dpd20", "prev_obs", "prev_err",
                    "prev_missing"]


def test_every_candidate_input_is_known_by_1630_ist():
    fs.check_inputs(CANDIDATE_INPUTS, WINTER_DAYS)


def test_undeclared_input_fails():
    with pytest.raises(fs.LeakageError):
        fs.check_inputs(["tmin_obs_tonight"], WINTER_DAYS[:1])


def test_a_late_source_fails():
    # the 12 UTC GEFS run on D starts at 17:30 IST: the check must reject it
    with pytest.raises(fs.LeakageError):
        fs.check_inputs(["gefs_sd_12utc"], WINTER_DAYS[:1], {**fs.SOURCES, **fs.NOT_BUILT})
    # this night's own minimum (08:30 IST on D+1) must be rejected too
    tonight = fs.Source("observation", lambda d: datetime(d.year, d.month, d.day, 8, 30) + timedelta(days=1), "tonight")
    with pytest.raises(fs.LeakageError):
        fs.check_inputs(["obs_tonight"], WINTER_DAYS[:1], {"obs_tonight": tonight})


def test_row_provenance_rejects_a_shifted_reading():
    fs.check_row_provenance("2025-01-10", "2025-01-10T08:30", "2025-01-09")
    with pytest.raises(fs.LeakageError):
        fs.check_row_provenance("2025-01-10", "2025-01-11T08:30", "2025-01-09")   # tomorrow's minimum
    with pytest.raises(fs.LeakageError):
        fs.check_row_provenance("2025-01-10", "2025-01-10T08:30", "2025-01-10")   # tonight's forecast error


def test_built_table_has_no_late_inputs():
    pytest.importorskip("numpy")
    pytest.importorskip("pandas")
    pytest.importorskip("scipy")
    features = _load("features")
    if not (features.download.RAW / "station_nights.csv").exists():
        pytest.skip("raw training data not downloaded (data/raw is gitignored)")
    df, _ = features.build()
    features.check_provenance(df)
    assert set(features.C1_MEAN + features.C1_SD + features.C5_INPUTS) <= set(CANDIDATE_INPUTS)
