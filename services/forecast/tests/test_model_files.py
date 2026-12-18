"""Parity: the committed model files can be re-scored by the pure-Python runtime exactly.

- every season-strip night: emos.predict(row.features, winters[].coefficients) reproduces the
  stored predictedTminC, sdC, frostProb, band, and both corrected probabilities (with the row's
  bias); the winter's summary counts equal the rows
- every replay night: emos.predict(night.features, top-level coefficients) reproduces the stored
  prediction; nights[].mainModel reproduces with coefficients.json
Run from services/forecast:  training/.venv/bin/python -m pytest tests -q
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "model"
sys.path.insert(0, str(MODEL))
import emos  # noqa: E402

SEASON_FILES = sorted((MODEL / "season").glob("*.json")) + sorted((MODEL / "season_extra").glob("*.json"))
INDEX = json.loads((MODEL / "season_index.json").read_text())
REPLAY = json.loads((MODEL / "replay" / "2023-01-16.json").read_text())
_coef_cache: dict = {}


def coeffs(ref: str) -> dict:
    if ref not in _coef_cache:
        _coef_cache[ref] = emos.load_coefficients(str(MODEL / ref))
    return _coef_cache[ref]


def test_season_files_exist():
    names = {p.stem for p in SEASON_FILES}
    assert {"amritsar", "hisar", "patiala", "ludhiana", "sri-ganganagar"} <= names
    assert len(SEASON_FILES) == 20


def test_season_index_matches_files():
    assert len(INDEX["towns"]) == 20 and INDEX["totals"]["townWinters"] == 80
    for t in INDEX["towns"]:
        season = json.loads((MODEL / t["file"]).read_text())
        assert season["station"] == t["station"]
        for wi, w in zip(t["winters"], season["winters"], strict=True):
            assert wi["winter"] == w["winter"] and wi["coldNights"] == w["coldNights"]
            assert wi["caught"] == w["amberOrRed"]["hits"] and wi["alerts"] == w["amberOrRed"]["alerts"]
            assert wi["caught"] + wi["missed"] == wi["coldNights"]
    assert sum(t["totals"]["coldNights"] for t in INDEX["towns"]) == INDEX["totals"]["coldNights"]


def test_truth_flags():
    for path in SEASON_FILES:
        for w in json.loads(path.read_text())["winters"]:
            for n in w["nightsDetail"]:
                assert n["truthSource"] in ("synop", "meteostat")
                assert n["truthQuotable"] == (n["truthSource"] == "synop" or n["observedTminC"] > 0.0)
                assert ("truthNote" in n) == (not n["truthQuotable"])


@pytest.mark.parametrize("path", SEASON_FILES, ids=lambda p: p.stem)
def test_season_rows_rescore_exactly(path):
    season = json.loads(path.read_text())
    assert len(season["winters"]) == 4
    for w in season["winters"]:
        c = coeffs(w["coefficients"])
        assert c["excludedWinter"] == w["winter"]
        assert c["excludedStation"] == season["station"]
        assert w["nights"] == len(w["nightsDetail"])
        for n in w["nightsDetail"]:
            out = emos.predict(n["features"], c)
            assert out["tminC"] == pytest.approx(n["predictedTminC"], abs=1e-4)
            assert out["sdC"] == pytest.approx(n["sdC"], abs=1e-4)
            assert out["frostProb"] == pytest.approx(n["frostProb"], abs=1e-6)
            assert out["band"] == n["band"]
            t = emos.predict(n["features"], c, bias_c=n["biasTempReportsC"])
            assert t["frostProb"] == pytest.approx(n["frostProbCorrectedTempReports"], abs=1e-6)
            assert t["band"] == n["bandCorrectedTempReports"]
            y = emos.predict(n["features"], c, bias_c=n["biasYesNoReportsC"])
            assert y["frostProb"] == pytest.approx(n["frostProbCorrectedYesNoReports"], abs=1e-6)
            assert y["band"] == n["bandCorrectedYesNoReports"]
            assert n["frostObserved"] == (n["observedTminC"] <= 4.0)
            assert n["simpleRuleAlert"] == (n["features"]["tmin_fc"] <= 5.0)


@pytest.mark.parametrize("path", SEASON_FILES, ids=lambda p: p.stem)
def test_season_summary_matches_rows(path):
    season = json.loads(path.read_text())
    for w in season["winters"]:
        rows = w["nightsDetail"]
        assert w["coldNights"] == sum(n["frostObserved"] for n in rows)
        for band in ("green", "amber", "red"):
            in_band = [n for n in rows if n["band"] == band]
            assert w["byBand"][band]["nights"] == len(in_band)
            assert w["byBand"][band]["coldNights"] == sum(n["frostObserved"] for n in in_band)
        alerts = [n for n in rows if n["band"] != "green"]
        assert w["amberOrRed"]["alerts"] == len(alerts)
        assert w["amberOrRed"]["hits"] == sum(n["frostObserved"] for n in alerts)
        rule = [n for n in rows if n["simpleRuleAlert"]]
        assert w["rule"]["alerts"] == len(rule)
        assert w["rule"]["hits"] == sum(n["frostObserved"] for n in rule)
        t_alerts = [n for n in rows if n["bandCorrectedTempReports"] != "green"]
        assert w["withTempReports"]["amberOrRed"]["alerts"] == len(t_alerts)
        y_alerts = [n for n in rows if n["bandCorrectedYesNoReports"] != "green"]
        assert w["withYesNoReports"]["amberOrRed"]["alerts"] == len(y_alerts)


def test_replay_names_its_coefficients():
    c = coeffs(REPLAY["coefficients"])
    assert c["excludedWinter"] == "2022-23"
    assert REPLAY["mainModelCoefficients"] == "coefficients.json"


@pytest.mark.parametrize("cell", REPLAY["cells"], ids=lambda c: c["cellId"])
def test_replay_rescores_exactly(cell):
    held_out = coeffs(REPLAY["coefficients"])
    main = coeffs(REPLAY["mainModelCoefficients"])
    assert emos.cell_id(cell["lat"], cell["lon"]) == cell["cellId"]
    assert len(cell["nights"]) == 4
    for n in cell["nights"]:
        assert n["features"]["src_gfs"] == 1  # Jan 2023 archive is GFS-era input
        out = emos.predict(n["features"], held_out)
        assert out["tminC"] == pytest.approx(n["tminC"], abs=1e-4)
        assert out["sdC"] == pytest.approx(n["sdC"], abs=1e-4)
        assert out["frostProb"] == pytest.approx(n["frostProb"], abs=1e-6)
        assert out["band"] == n["band"]
        m = emos.predict(n["features"], main)
        assert m["frostProb"] == pytest.approx(n["mainModel"]["frostProb"], abs=1e-6)
        assert m["band"] == n["mainModel"]["band"]
        assert n["rainOrCloudyNight"] == emos.rain_or_cloudy_night(n["features"])


def test_replay_band_counts_match_cells():
    for nd, counts in REPLAY["bandCounts"].items():
        got = {"red": 0, "amber": 0, "green": 0}
        for c in REPLAY["cells"]:
            for n in c["nights"]:
                if n["date"] == nd:
                    got[n["band"]] += 1
        assert got == counts
