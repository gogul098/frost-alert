"""score.make_risk on fixed inputs: the 4 C and 5 C lines, the area correction, next nights."""
import math

import pytest

import emos
from forecast.score import LOW_LYING_THRESHOLD_C, chance_pct, make_risk, outcome

META = {
    "cellId": "29.00_75.50", "date": "2023-01-16", "lat": 29.125, "lon": 75.625, "towns": ["Hisar"],
    "source": "replay", "computedAt": "2026-12-18T18:15:09+05:30", "runId": "r_20230116_181502_9f3a",
}
FEATURES = {
    "tmin_fc": 5.1, "dew20": 2.9, "rh20": 73.0, "cloud_night": 0.0, "wind_night": 8.81, "tmax_day": 18.9,
    "doy_sin": 0.271777, "doy_cos": 0.96236, "lat": 29.1667, "lon": 75.7333, "elev": 215.0, "src_gfs": 1,
    "precip_night": 0.0,
}


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


@pytest.fixture
def coeffs():
    from forecast import sources

    return sources.coefficients()


def test_fixed_inputs_give_both_lines(coeffs):
    """Features whose mean is 3 C with spread 1 C: P(T <= 4) = Phi(1), P(T <= 5) = Phi(2)."""
    p = emos.predict(FEATURES, coeffs)
    shifted = make_risk(FEATURES, coeffs, 3.0 - p["tminC"], META)  # move the mean to exactly 3 C
    sd = p["sdC"]  # unrounded
    assert shifted["tminC"] == pytest.approx(3.0, abs=1e-4)
    assert shifted["frostProb"] == pytest.approx(phi(1.0 / sd), abs=1e-6)
    assert shifted["frostProbLowLying"] == pytest.approx(phi(2.0 / sd), abs=1e-6)
    assert shifted["band"] == emos.band_for(phi(1.0 / sd))


def test_low_lying_line_is_five_degrees_from_the_same_distribution(coeffs):
    risk = make_risk(FEATURES, coeffs, 0.0, META)
    p = emos.predict(FEATURES, coeffs)
    assert LOW_LYING_THRESHOLD_C == 5.0
    assert risk["frostProb"] == pytest.approx(p["frostProb"], abs=1e-6)
    assert risk["band"] == p["band"]
    assert risk["frostProbLowLying"] == pytest.approx(emos.normal_cdf((5.0 - p["tminC"]) / p["sdC"]), abs=1e-6)
    assert risk["frostProbLowLying"] > risk["frostProb"]
    assert risk["tminC"] == pytest.approx(p["tminC"], abs=1e-4)
    assert risk["sdC"] == pytest.approx(p["sdC"], abs=1e-4)


def test_area_correction_moves_the_mean_but_not_the_model_chance(coeffs):
    plain = make_risk(FEATURES, coeffs, 0.0, META)
    colder = make_risk(FEATURES, coeffs, -1.0, META)
    assert colder["tminC"] == pytest.approx(plain["tminC"] - 1.0, abs=1e-4)
    assert colder["tminModelC"] == plain["tminModelC"]
    assert colder["frostProb"] > plain["frostProb"]
    assert colder["frostProbLowLying"] > plain["frostProbLowLying"]
    assert colder["frostProbModel"] == plain["frostProb"]
    assert colder["frostProbModelLowLying"] == plain["frostProbLowLying"]
    assert colder["frostProb"] == pytest.approx(emos.predict(FEATURES, coeffs, bias_c=-1.0)["frostProb"], abs=1e-6)
    assert colder["areaCorrectionC"] == -1.0


def test_risk_has_the_contract_fields(coeffs, contract):
    from forecast.store import TRUTH_FIELDS  # the station reading is added later, by fetchTruth

    risk = make_risk(FEATURES, coeffs, 0.0, META)
    assert set(contract("risk.response.json")) - {"_note", *TRUTH_FIELDS} <= set(risk)
    assert risk["correctionFrom"] is None and risk["truthNightsUsed"] == 0
    assert risk["runId"] == META["runId"] and risk["towns"] == ["Hisar"]
    assert risk["inputs"] == {"tmin_fc": 5.1, "dew20": 2.9, "rh20": 73.0, "cloud_night": 0.0,
                              "wind_night": 8.81, "tmax_day": 18.9, "precip_night": 0.0}
    assert risk["modelVersion"] == coeffs["modelVersion"]


def test_next_three_nights_start_tonight_and_carry_both_lines(coeffs):
    warmer = {**FEATURES, "tmin_fc": 9.0, "tmax_day": 21.0}
    meta = {**META, "following": [
        {"date": "2023-01-17", "features": warmer},
        {"date": "2023-01-18", "features": warmer},
        {"date": "2023-01-19", "features": warmer},
    ]}
    risk = make_risk(FEATURES, coeffs, 0.0, meta)
    nights = risk["next3Nights"]
    assert [n["date"] for n in nights] == ["2023-01-16", "2023-01-17", "2023-01-18"]
    assert nights[0]["frostProb"] == risk["frostProb"] and nights[0]["band"] == risk["band"]
    assert nights[0]["frostProbLowLying"] == risk["frostProbLowLying"]
    for n in nights:
        assert n["chancePct"] == chance_pct(n["frostProb"])
        assert n["chancePctLowLying"] == chance_pct(n["frostProbLowLying"])
        assert n["band"] == emos.band_for(n["frostProb"])
    assert nights[1]["frostProb"] < nights[0]["frostProb"]


def test_next_nights_only_tonight_when_nothing_follows(coeffs):
    assert len(make_risk(FEATURES, coeffs, 0.0, META)["next3Nights"]) == 1


@pytest.mark.parametrize(("cloud", "rain", "expected"), [(0.0, 0.0, False), (75.0, 0.0, True), (10.0, 2.5, True)])
def test_rain_or_cloudy_night(coeffs, cloud, rain, expected):
    features = {**FEATURES, "cloud_night": cloud, "precip_night": rain}
    assert make_risk(features, coeffs, 0.0, META)["rainOrCloudyNight"] is expected


@pytest.mark.parametrize(("band", "frost", "expected"), [
    ("red", True, "hit"), ("amber", True, "hit"), ("green", True, "miss"),
    ("red", False, "falseAlarm"), ("amber", False, "falseAlarm"), ("green", False, "quiet"),
])
def test_outcome_all_four_cases(band, frost, expected):
    assert outcome(band, frost) == expected


def test_chance_pct_is_the_rounded_percentage():
    assert chance_pct(0.7102) == 71 and chance_pct(0.0) == 0 and chance_pct(1.0) == 100
