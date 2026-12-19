"""Benchmark candidate C1's export (training/experiments/export/): the standard-library inference
must reproduce the training-side (NumPy) predictions to 1e-6. Not deployed; emos-v1 stays live until
the lead switches. Standard library only.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

EXPORT = Path(__file__).resolve().parents[1] / "training" / "experiments" / "export"
TOL = 1e-6


def _infer():
    spec = importlib.util.spec_from_file_location("benchmark_c1_infer", EXPORT / "c1_infer.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def c1():
    return _infer()


@pytest.fixture(scope="module")
def coeffs(c1):
    return c1.load(str(EXPORT / "c1_coefficients.json"))


def test_matches_training_predictions(c1, coeffs):
    ref = json.loads((EXPORT / "c1_reference.json").read_text())
    assert len(ref) >= 200 and any(r["features"]["prev_missing"] == 1 for r in ref)
    for r in ref:
        o = c1.predict(r["features"], coeffs)
        assert abs(o["frostProb"] - r["frostProb"]) <= TOL
        assert abs(o["tminC"] - r["tminC"]) <= TOL
        assert abs(o["sdC"] - r["sdC"]) <= TOL


def test_deployed_predict_reads_the_file_unchanged(coeffs):
    import emos
    ref = json.loads((EXPORT / "c1_reference.json").read_text())
    for r in ref[:50]:
        assert abs(emos.predict(r["features"], coeffs)["frostProb"] - r["frostProb"]) <= TOL


def test_schema_and_missing_rule(c1, coeffs):
    assert coeffs["meanCoefs"]["dpd20"] == 0.0
    assert set(coeffs["sdFeatures"]) <= set(coeffs["features"])
    assert {"t20", "prev_obs", "prev_err", "prev_missing", "dpd20"} <= set(coeffs["features"])
    base = {"dew20": 3.0}
    x = c1.c1_features(base, 10.0, None, 7.0)
    assert (x["prev_obs"], x["prev_err"], x["prev_missing"], x["dpd20"]) == (0.0, 0.0, 1, 7.0)
    x = c1.c1_features(base, 10.0, 2.5, 6.0)
    assert (x["prev_obs"], x["prev_err"], x["prev_missing"]) == (2.5, 3.5, 0)


def test_export_check_passed():
    chk = json.loads((EXPORT / "export_check.json").read_text())
    assert chk["pass"] is True
    assert max(chk["maxAbsDiff"].values()) <= TOL
    assert chk["msPerArea"] < chk["limitMsPerArea"] == 50.0
