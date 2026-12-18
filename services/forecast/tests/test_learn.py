"""learn.apply: the area adjustment from morning reports, behind AREA_ADJUST."""
import json
from pathlib import Path

import pytest

import emos
from forecast import api, learn, sources, steps, store

LUDHIANA = "30.75_75.75"  # a season area: consecutive archived nights all winter


@pytest.fixture
def adjust_on(monkeypatch):
    monkeypatch.setenv("AREA_ADJUST", "on")


def _reports(report, date, answers, cell=LUDHIANA, source="volunteer"):
    for i, seen in enumerate(answers):
        api.save_report(report(f"f_{source}_{i}", cell, date, seen, source=source))


def _score(date):
    return steps.score_area({"cellId": LUDHIANA}, date, "replay")


def test_does_nothing_when_the_flag_is_off(aws, report):
    _reports(report, "2023-01-18", ["yes"] * 5)
    assert learn.apply("2023-01-18") == {"areaAdjust": "off", "areasUpdated": 0}
    assert store.get_area(LUDHIANA) is None
    store.put_areas([{"cellId": LUDHIANA, "areaCorrectionC": -2.0, "reportsUsed": 9, "nightsApplied": 3,
                      "lastAppliedDate": "2023-01-18"}])
    risk = _score("2023-01-19")
    assert risk["areaCorrectionC"] == 0.0 and risk["frostProb"] == risk["frostProbModel"]


def test_yes_reports_on_a_warm_call_make_the_next_chance_higher(aws, report, adjust_on):
    _reports(report, "2023-01-18", ["yes", "yes", "yes", "no", "unsure"])
    assert learn.apply("2023-01-18") == {"areaAdjust": "on", "areasUpdated": 1}
    state = store.get_area(LUDHIANA)
    assert state["areaCorrectionC"] < 0 and state["reportsUsed"] == 4 and state["lastAppliedDate"] == "2023-01-18"
    found = sources.archive(LUDHIANA, "2023-01-18")
    model = emos.predict(found["features"], found["coefficients"])
    want = emos.update_bias_from_report(0.0, True, model["tminC"], model["sdC"], learn.alpha())
    assert state["areaCorrectionC"] == pytest.approx(want, abs=1e-3)  # Risk keeps the mean to 4 decimals
    risk = _score("2023-01-19")
    assert risk["areaCorrectionC"] == pytest.approx(state["areaCorrectionC"], abs=1e-4)
    assert risk["reportsUsed"] == 4 and risk["correctionFrom"] == "reports"
    assert risk["frostProb"] > risk["frostProbModel"]


def test_no_reports_on_a_red_call_make_the_next_chance_lower(aws, report, adjust_on):
    _score("2023-01-16")  # a stored Risk is used when there is one
    _reports(report, "2023-01-16", ["no", "no", "no"])
    learn.apply("2023-01-16")
    assert store.get_area(LUDHIANA)["areaCorrectionC"] > 0
    risk = _score("2023-01-17")
    assert risk["frostProb"] < risk["frostProbModel"]


@pytest.mark.parametrize("answers", [["yes", "yes"], ["yes", "yes", "no", "no"], ["unsure"] * 4,
                                     ["yes", "unsure", "unsure"]])
def test_needs_three_yes_or_no_answers_and_a_majority(aws, report, adjust_on, answers):
    _reports(report, "2023-01-18", answers)
    assert learn.apply("2023-01-18")["areasUpdated"] == 0
    assert store.get_area(LUDHIANA) is None


def test_idempotent(aws, report, adjust_on):
    _reports(report, "2023-01-18", ["yes"] * 3)
    learn.apply("2023-01-18")
    first = store.get_area(LUDHIANA)
    assert learn.apply("2023-01-18")["areasUpdated"] == 0
    again = store.get_area(LUDHIANA)
    assert again["areaCorrectionC"] == first["areaCorrectionC"] and again["nightsApplied"] == 1


def test_a_missed_night_is_picked_up_in_order(aws, report, adjust_on):
    _reports(report, "2023-01-17", ["no"] * 3)
    _reports(report, "2023-01-18", ["yes"] * 3)
    assert learn.apply("2023-01-18")["areasUpdated"] == 1
    state = store.get_area(LUDHIANA)
    assert state["nightsApplied"] == 2 and state["reportsUsed"] == 6 and state["lastAppliedDate"] == "2023-01-18"


def test_close_night_runs_learn_when_on(aws, report, adjust_on):
    _reports(report, "2023-01-18", ["yes"] * 3)
    out = steps.handler({"op": "closeNight", "date": "2023-01-19"})
    assert out["areaAdjust"] == "on" and out["areasUpdated"] == 1


def test_next_state_is_pure():
    state = {"cellId": "x", "areaCorrectionC": 0.0, "reportsUsed": 0, "nightsApplied": 0, "lastAppliedDate": ""}
    assert learn.next_state(state, 2, 0, 6.0, 1.5, "2023-01-01", 0.1) is None
    assert learn.next_state(state, 2, 2, 6.0, 1.5, "2023-01-01", 0.1) is None
    new = learn.next_state(state, 3, 1, 6.0, 1.5, "2023-01-01", 0.1)
    assert new["areaCorrectionC"] < 0 and new["reportsUsed"] == 4 and state["reportsUsed"] == 0


@pytest.mark.parametrize("source", ["demo", "visitor"])
def test_demo_and_visitor_answers_never_move_a_correction(aws, report, adjust_on, source):
    _reports(report, "2023-01-18", ["yes"] * 5, source=source)
    assert learn.apply("2023-01-18")["areasUpdated"] == 0
    assert store.get_area(LUDHIANA) is None


def test_relayed_answers_count_with_volunteers(aws, report, adjust_on):
    _reports(report, "2023-01-18", ["yes"] * 2, source="relayed")
    _reports(report, "2023-01-18", ["yes"], source="volunteer")
    assert learn.apply("2023-01-18")["areasUpdated"] == 1


# ---------------------------------------------------------------- station readings (F6)
LIVE = "31.50_74.75"  # Amritsar's area


def _live_risk(date, mean_model, observed=None, source="synop"):
    store.put_risk({"cellId": LIVE, "date": date, "band": "green", "bandLowLying": "green", "frostProb": 0.01,
                    "tminC": mean_model, "tminModelC": mean_model, "sdC": 1.3, "areaCorrectionC": 0.0})
    if observed is not None:
        store.put_truth(LIVE, date, {"observedTminC": observed, "observedSource": source, "observedStation": "42071"})


def test_apply_truth_does_nothing_when_off(aws):
    _live_risk("2026-12-18", 6.0, observed=2.0)
    assert learn.apply_truth("2026-12-18") == {"areaAdjust": "off", "areasUpdated": 0}
    assert store.get_area(LIVE) is None


def test_a_colder_morning_lowers_the_next_mean(aws, adjust_on, at, monkeypatch):
    _live_risk("2026-12-17", 6.0, observed=2.0)
    assert learn.apply_truth("2026-12-17") == {"areaAdjust": "on", "areasUpdated": 1}
    state = store.get_area(LIVE)
    assert state["areaCorrectionC"] == pytest.approx(emos.update_bias(0.0, 2.0, 6.0, learn.alpha()))
    assert state["source"] == "station" and state["nightsUsed"] == 1 and state["lastAppliedDate"] == "2026-12-17"
    recorded = json.loads((Path(__file__).resolve().parent / "data" / "open-meteo-amritsar.json").read_text())
    monkeypatch.setattr(sources, "fetch_live", lambda lat, lon: recorded)
    risk = steps.score_area({"cellId": LIVE}, "2026-12-18", "live")
    assert risk["tminC"] == pytest.approx(risk["tminModelC"] + state["areaCorrectionC"], abs=1e-3)
    assert risk["tminC"] < risk["tminModelC"] and risk["frostProb"] >= risk["frostProbModel"]
    assert risk["correctionFrom"] == "station" and risk["truthNightsUsed"] == 1


def test_apply_truth_is_idempotent_and_keeps_night_order(aws, adjust_on):
    _live_risk("2026-12-16", 6.0, observed=2.0)
    _live_risk("2026-12-17", 5.0, observed=7.0)
    learn.apply_truth("2026-12-17")
    a = learn.alpha()
    want = emos.update_bias(emos.update_bias(0.0, 2.0, 6.0, a), 7.0, 5.0, a)
    state = store.get_area(LIVE)
    assert state["areaCorrectionC"] == pytest.approx(want) and state["nightsUsed"] == 2
    assert learn.apply_truth("2026-12-17")["areasUpdated"] == 0
    assert store.get_area(LIVE)["areaCorrectionC"] == state["areaCorrectionC"]


@pytest.mark.parametrize("source", ["metar", "typed"])
def test_only_synop_readings_correct(aws, adjust_on, source):
    _live_risk("2026-12-17", 6.0, observed=2.0, source=source)
    assert learn.apply_truth("2026-12-17")["areasUpdated"] == 0
