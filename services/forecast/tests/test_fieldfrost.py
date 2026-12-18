"""The field-frost model on SIMULATED farmer answers: does the monthly loop learn a known area bias?

Nothing here is a result about real farmers. The simulation plants one area where frost is seen
more often than the station model expects, and checks the loop finds it and only promotes a
model that beats the reference on a month it never saw.
"""
import math
import random

import pytest

from forecast import fieldfrost

COLD = "30.75_75.75"
OTHERS = ["31.25_75.50", "31.50_74.75", "30.25_76.25", "29.00_75.50", "30.00_74.50"]


def test_the_planted_area_bias_is_found_and_the_other_areas_stay_near_zero(simulate):
    model = fieldfrost.fit(simulate())
    offsets = {cell: a["offset"] for cell, a in model["areas"].items()}
    assert offsets[COLD] > 0.6
    assert all(abs(offsets[c]) < 0.6 for c in OTHERS)
    assert all(offsets[COLD] > offsets[c] + 0.5 for c in OTHERS)
    assert model["weights"]["margin"] > 0.8 and model["weights"]["cloud"] < 0
    assert model["areas"][COLD]["nights"] == 90


def test_an_area_with_few_nights_barely_moves(simulate):
    rows = simulate()
    few = [r for r in rows if r["cellId"] != COLD] + [r for r in rows if r["cellId"] == COLD][:4]
    full, short = fieldfrost.fit(rows), fieldfrost.fit(few)
    assert abs(short["areas"][COLD]["offset"]) < abs(full["areas"][COLD]["offset"])
    assert short["areas"][COLD]["nights"] == 4


def test_an_area_the_model_never_saw_gets_no_offset(simulate):
    model = fieldfrost.fit(simulate())
    row = {**simulate()[1], "cellId": "28.00_77.00"}
    known = {**row, "cellId": OTHERS[0]}
    shift = model["areas"][OTHERS[0]]["offset"]
    seen, unseen = fieldfrost.predict(model, known), fieldfrost.predict(model, row)
    assert math.log(seen / (1 - seen)) - math.log(unseen / (1 - unseen)) == pytest.approx(shift, abs=1e-6)


def test_only_one_kind_of_answer_cannot_be_fitted(simulate):
    rows = [{**r, "frost": 0} for r in simulate(nights=10)]
    with pytest.raises(ValueError, match="both"):
        fieldfrost.fit(rows)


def test_monthly_cycle_promotes_a_model_that_beats_the_station_chance_on_the_held_out_month(simulate):
    out = fieldfrost.retrain(simulate(), "2027-02")
    assert out["decision"] == "promote"
    assert out["brier"]["candidate"] < out["brier"]["baseline"]
    assert out["trainNights"] == 62 * 6 and out["testNights"] == 28 * 6
    assert all(r < "2027-02" for r in (out["candidate"]["trainedOn"]["from"], out["candidate"]["trainedOn"]["to"]))


def test_a_candidate_no_better_than_the_model_in_use_is_not_promoted(simulate):
    rows = simulate()
    current = fieldfrost.retrain(rows, "2027-02")["candidate"]
    out = fieldfrost.retrain(rows, "2027-02", current)
    assert out["decision"] == "keep" and out["brier"]["current"] == out["brier"]["candidate"]


def test_with_no_real_field_effect_the_station_chance_is_kept(simulate):
    """Answers drawn straight from the station model's own chance: there is nothing to add."""
    rng = random.Random(3)
    rows = [{**r, "frost": int(rng.random() < r["frostProbModel"])} for r in simulate(planted=0.0)]
    out = fieldfrost.retrain(rows, "2027-02")
    assert out["decision"] == "keep" and out["candidate"] is not None


def test_a_small_test_month_is_never_judged(simulate):
    rows = [r for r in simulate() if r["date"] < "2027-02-04"]
    out = fieldfrost.retrain(rows, "2027-02")
    assert out["decision"] == "keep" and out["candidate"] is None and "too small" in out["reason"]


def test_too_few_earlier_nights_are_never_fitted(simulate):
    rows = [r for r in simulate() if r["date"] >= "2027-01-10"]
    out = fieldfrost.retrain(rows, "2027-02")
    assert out["decision"] == "keep" and out["candidate"] is None and "too few earlier nights" in out["reason"]
    assert out["trainNights"] < fieldfrost.MIN_TRAIN_NIGHTS


def test_a_fit_that_says_colder_means_less_frost_is_refused(simulate):
    rows = [{**r, "frost": 1 - r["frost"]} for r in simulate()]
    out = fieldfrost.retrain(rows, "2027-02")
    assert out["candidate"]["weights"]["margin"] < 0
    assert out["decision"] == "keep" and "refused" in out["reason"]


def _worse(model: dict) -> dict:
    """The same model, wildly over-warning: clearly worse than the station model's chance."""
    return {**model, "intercept": model["intercept"] + 4.0}


def test_a_candidate_replaces_a_bad_model_in_use_only_by_beating_the_station_chance_too(simulate):
    rows = simulate()
    good = fieldfrost.retrain(rows, "2027-02")["candidate"]
    out = fieldfrost.retrain(rows, "2027-02", _worse(good))
    assert out["brier"]["current"] > out["brier"]["baseline"] > out["brier"]["candidate"]
    assert out["decision"] == "promote"


def test_a_model_in_use_that_does_worse_than_the_station_chance_is_retired(simulate):
    import random
    rows = simulate()
    bad = _worse(fieldfrost.retrain(rows, "2027-02")["candidate"])
    rng = random.Random(3)  # answers with no field effect: the candidate beats `bad` but not the station chance
    flat = [{**r, "frost": int(rng.random() < r["frostProbModel"])} for r in simulate(planted=0.0)]
    out = fieldfrost.retrain(flat, "2027-02", bad)
    assert out["brier"]["current"] > out["brier"]["candidate"] > out["brier"]["baseline"] * (1 - fieldfrost.MIN_GAIN)
    assert out["decision"] == "retire" and "retired" in out["reason"]
    thin = [r for r in rows if r["date"] >= "2027-01-10"]  # nothing to fit on, yet the month can still judge `bad`
    out = fieldfrost.retrain(thin, "2027-02", bad)
    assert out["decision"] == "retire" and out["candidate"] is None
    assert out["brier"]["current"] > out["brier"]["baseline"]


def test_a_model_in_use_that_still_beats_the_station_chance_is_kept_when_no_candidate_qualifies(simulate):
    rows = simulate()
    good = fieldfrost.retrain(rows, "2027-02")["candidate"]
    out = fieldfrost.retrain([r for r in rows if r["date"] >= "2027-01-10"], "2027-02", good)
    assert out["decision"] == "keep" and out["brier"]["current"] < out["brier"]["baseline"]
