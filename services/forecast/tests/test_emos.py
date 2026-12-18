"""Pure-Python EMOS inference must reproduce the NumPy/SciPy training code.

Run from services/forecast:  training/.venv/bin/python -m pytest tests -q
emos_reference.json is written by training/fit_emos.py from the final fitted model."""
import json
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "model"))
import emos  # noqa: E402

COEFFS = emos.load_coefficients(str(ROOT / "model" / "coefficients.json"))
REFERENCE = json.loads((Path(__file__).parent / "emos_reference.json").read_text())


@pytest.mark.parametrize("case", REFERENCE, ids=range(len(REFERENCE)))
def test_matches_training_code(case):
    out = emos.predict(case["features"], COEFFS)
    assert out["tminC"] == pytest.approx(case["tminC"], abs=1e-6)
    assert out["sdC"] == pytest.approx(case["sdC"], abs=1e-6)
    assert out["frostProb"] == pytest.approx(case["frostProb"], abs=1e-6)
    assert out["band"] == emos.band_for(case["frostProb"])


def test_reference_has_cold_nights():
    assert any(c["frostProb"] >= 0.5 for c in REFERENCE)


def test_bands():
    a, r = emos.AMBER_LINE, emos.RED_LINE
    assert 0 < a < r <= 1
    assert emos.band_for(0.0) == "green"
    assert emos.band_for(a - 1e-4) == "green"
    assert emos.band_for(a) == "amber"
    assert emos.band_for(r - 1e-4) == "amber"
    assert emos.band_for(r) == "red"
    assert emos.band_for(1.0) == "red"
    assert COEFFS["amberLine"] == a and COEFFS["redLine"] == r  # files regenerated after a line change


def test_cell_id():
    assert emos.cell_id(31.33, 75.58) == "31.25_75.50"
    assert emos.cell_id(31.0, 75.5) == "31.00_75.50"
    assert emos.cell_centre("31.00_75.50") == (31.125, 75.625)


def test_bias_shifts_probability():
    f = REFERENCE[0]["features"]
    base = emos.predict(f, COEFFS)
    colder = emos.predict(f, COEFFS, bias_c=-1.0)
    assert colder["tminC"] == pytest.approx(base["tminC"] - 1.0)
    assert colder["frostProb"] >= base["frostProb"]


def test_bias_updates():
    b = emos.update_bias(0.0, observed_tmin=1.0, predicted_mu=3.0, alpha=0.5)
    assert b == pytest.approx(-1.0)
    # frost reported on a night forecast warm -> correction goes colder
    assert emos.update_bias_from_report(0.0, True, 6.0, 1.5, 0.2) < 0
    # no frost on a night forecast cold -> correction goes warmer
    assert emos.update_bias_from_report(0.0, False, 2.0, 1.5, 0.2) > 0


def _hourly(start_day="2026-12-17", days=3):
    times, t, td, rh, cc, ws, pr = [], [], [], [], [], [], []
    for d in range(days):
        for h in range(24):
            day = 17 + d
            times.append(f"2026-12-{day:02d}T{h:02d}:00")
            t.append(10 + 8 * math.cos((h - 14) / 24 * 2 * math.pi))
            td.append(3.0)
            rh.append(70.0)
            cc.append(10.0)
            ws.append(5.0)
            pr.append(0.0)
    return {"time": times, "temperature_2m": t, "dew_point_2m": td, "relative_humidity_2m": rh,
            "cloud_cover": cc, "wind_speed_10m": ws, "precipitation": pr}


def test_features_from_forecast_response():
    resp = {"latitude": 31.0, "longitude": 75.5, "elevation": 240.0, "hourly": _hourly()}
    f = emos.features_from_forecast(resp, "2026-12-17", lat=31.125, lon=75.625)
    assert f["tmin_fc"] == pytest.approx(min(resp["hourly"]["temperature_2m"][18:24 + 9]))
    assert f["dew20"] == 3.0 and f["rh20"] == 70.0
    assert f["cloud_night"] == pytest.approx(10.0) and f["wind_night"] == pytest.approx(5.0)
    assert f["lat"] == 31.125 and f["elev"] == 240.0
    out = emos.predict(f, COEFFS)
    assert 0.0 <= out["frostProb"] <= 1.0 and out["sdC"] > 0
    # night not covered by the response
    assert emos.features_from_forecast(resp, "2026-12-19") is None
