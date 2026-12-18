import pytest

from advisory import decide
from frostkit import contracts

FARMER = {"crop": "potato", "stage": "mid", "lowLying": False}


def risk(prob=0.66, band="red", prob_low=0.71, band_low="red", rain=False):
    r = contracts.load("risk.response")
    r.update(
        frostProb=prob,
        band=band,
        frostProbLowLying=prob_low,
        bandLowLying=band_low,
        rainOrCloudyNight=rain,
        frostProbModel=prob,
        frostProbModelLowLying=prob_low,
    )
    return r


@pytest.mark.parametrize(
    ("band", "rain", "expected"),
    [
        ("green", False, "NO_ACTION"),
        ("green", True, "NO_ACTION"),
        ("amber", False, "COVER_AND_CHECK"),
        ("amber", True, "COVER_AND_CHECK"),
        ("red", False, "WATER_TONIGHT"),
        ("red", True, "SKIP_RAIN"),
    ],
)
@pytest.mark.parametrize("low_lying", [False, True])
def test_every_band_rain_and_low_lying_case(band, rain, expected, low_lying):
    probs = {"green": 0.12, "amber": 0.35, "red": 0.71}
    # the other line is set to a different band, so a farmer reading the wrong line would fail
    other = "green" if band != "green" else "red"
    r = risk(
        prob=probs[band] if not low_lying else 0.9,
        band=band if not low_lying else other,
        prob_low=probs[band] if low_lying else 0.9,
        band_low=band if low_lying else other,
        rain=rain,
    )
    d = decide.decide(r, {**FARMER, "lowLying": low_lying})
    assert d["actionCode"] == expected
    assert d["band"] == band
    assert d["chancePct"] == round(probs[band] * 100)
    assert d["thresholdC"] == (5.0 if low_lying else 4.0)
    assert d["lowLyingApplied"] is low_lying
    assert d["doBy"] == ("20:00" if expected in ("WATER_TONIGHT", "COVER_AND_CHECK") else None)


def test_amber_never_waters_and_red_rain_skips():
    assert decide.action_for("amber", False) != "WATER_TONIGHT"
    assert decide.action_for("red", True) == "SKIP_RAIN"


def test_sample_risk_for_the_sample_low_lying_farmer():
    d = decide.decide(contracts.load("risk.response"), contracts.load("farmers.create.response"))
    assert (d["band"], d["chancePct"], d["actionCode"], d["doBy"]) == ("red", 71, "WATER_TONIGHT", "20:00")
    assert d["frostProbModel"] == 0.71 and d["thresholdC"] == 5.0
    assert d["source"]["url"].startswith("https://")


def test_band_comes_from_the_risk_only():
    r = risk()
    del r["band"]
    with pytest.raises(ValueError):
        decide.decide(r, FARMER)
    # a moved amber line (say 10%) is honoured: the band on the Risk wins over any line in advisory
    d = decide.decide(risk(prob=0.12, band="amber"), FARMER)
    assert (d["actionCode"], d["chancePct"]) == ("COVER_AND_CHECK", 12)


def test_unknown_crop_stage_band_are_refused():
    with pytest.raises(ValueError):
        decide.decide(risk(), {**FARMER, "crop": "wheat"})
    with pytest.raises(ValueError):
        decide.decide(risk(), {**FARMER, "stage": "ripe"})
    with pytest.raises(ValueError):
        decide.action_for("purple", False)


def test_facts_for_a_quiet_night_carry_no_chance():
    d = decide.decide(risk(prob=0.1, band="green"), FARMER)
    assert decide.facts(d) == {"chancePct": None, "doBy": None, "actionCode": "NO_ACTION", "crop": "potato"}
