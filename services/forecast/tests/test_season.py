"""The winter strips: outcome counts equal the fit script's summary; a strip night scored through
the runtime equals the strip's square; the morning truth."""
import json
from collections import Counter
from pathlib import Path

import pytest

from forecast import api, sources, store
from forecast.score import risk_from
from frostkit import contracts
from frostkit.errors import ApiError

MODEL = Path(__file__).resolve().parents[1] / "model"
INDEX = json.loads((MODEL / "season_index.json").read_text())
SLUG = {t["town"]: t["file"].rsplit("/", 1)[1][:-5] for t in INDEX["towns"]}
STRIPS = [(SLUG[t["town"]], w["winter"]) for t in INDEX["towns"] for w in t["winters"]]
INDEXED = {(SLUG[t["town"]], w["winter"]): w for t in INDEX["towns"] for w in t["winters"]}
SCORING_SLUG = {}  # area -> the strip that scores it (the first station listed in that area)
for _t in INDEX["towns"]:
    SCORING_SLUG.setdefault(_t["cellId"], SLUG[_t["town"]])


@pytest.mark.parametrize(("town", "winter"), STRIPS, ids=[f"{t}_{w}" for t, w in STRIPS])
def test_strip_outcomes_equal_the_file_summary(town, winter):
    strip = api.season(town, winter)
    summary = strip["summary"]
    assert len(strip["nights"]) == summary["nights"]
    counts = Counter(n["outcome"] for n in strip["nights"])
    alerts = summary["amberOrRed"]
    assert counts["hit"] == alerts["hits"]
    assert counts["miss"] == alerts["misses"]
    assert counts["falseAlarm"] == alerts["falseAlarms"]
    assert counts["quiet"] == summary["nights"] - alerts["alerts"] - alerts["misses"]
    corrected = Counter(n["outcomeCorrectedYesNoReports"] for n in strip["nights"])
    assert corrected["hit"] == summary["withYesNoReports"]["amberOrRed"]["hits"]
    assert corrected["falseAlarm"] == summary["withYesNoReports"]["amberOrRed"]["falseAlarms"]
    for n in strip["nights"]:
        assert n["chancePct"] == round(n["frostProb"] * 100)
    indexed = INDEXED[(town, winter)]
    assert (indexed["nights"], indexed["coldNights"]) == (summary["nights"], summary["coldNights"])
    assert (indexed["caught"], indexed["missed"]) == (counts["hit"], counts["miss"])
    assert (indexed["alerts"], indexed["falseAlarms"]) == (counts["hit"] + counts["falseAlarm"], counts["falseAlarm"])


def test_all_town_winters_of_the_index():
    assert len(STRIPS) == INDEX["totals"]["townWinters"]
    assert sum(len(api.season(t, w)["nights"]) for t, w in STRIPS) == INDEX["totals"]["nights"]


@pytest.mark.parametrize(("town", "winter"), STRIPS, ids=[f"{t}_{w}" for t, w in STRIPS])
def test_every_strip_night_rescored_equals_its_square(town, winter):
    """The card for any square (archive -> make_risk) shows the strip's chance and band."""
    strip = api.season(town, winter)
    if SCORING_SLUG[strip["cellId"]] != town:
        pytest.skip("this station shares its area with another; the area is scored once, from that one")
    for night in strip["nights"]:
        found = sources.archive(strip["cellId"], night["date"])
        assert found["archive"] == {"kind": "season", "town": town, "winter": winter}
        risk = risk_from(found, computed_at="t")
        assert risk["frostProb"] == pytest.approx(night["frostProb"], abs=1e-6)
        assert risk["band"] == night["band"]
        assert risk["modelVersion"] == strip["modelVersion"]


def test_demo_strip_through_score_now(aws):
    """score_now saves each night of the demo strip; the saved Risk equals the square."""
    demo = contracts.demo()
    strip = api.season(demo["seasonTown"], demo["seasonWinter"])
    for night in strip["nights"]:
        risk = api.score_now(strip["cellId"], night["date"])
        assert risk["frostProb"] == pytest.approx(night["frostProb"], abs=1e-6)
        assert risk["band"] == night["band"]
        assert risk["runId"] is None and risk["source"] == "replay"
    assert len(api.risk_for_date(strip["nights"][0]["date"])) == 1


def test_strip_has_the_contract_shape(contract):
    sample = contract("season.response.json")
    strip = api.season("hisar", "2022-23")
    assert set(sample) - {"_note"} <= set(strip)
    assert set(sample["summary"]) <= set(strip["summary"])
    assert set(sample["nights"][0]) <= set(strip["nights"][0])
    assert "features" not in strip["nights"][0] and "coefficients" not in strip["summary"]
    assert strip["cellId"] == "29.00_75.50"
    assert strip["modelVersion"] == "emos-v1-holdout-hisar-2022-23"
    assert strip["availableTowns"] == sources.season_towns() and len(strip["availableTowns"]) == 20
    assert strip["availableWinters"] == ["2022-23", "2023-24", "2024-25", "2025-26"]
    assert strip["demoFarmerIds"] == contracts.demo()["demoFarmers"]


@pytest.mark.parametrize(("town", "winter"), [("nowhere", "2022-23"), ("hisar", "1999-00")])
def test_unknown_strip(town, winter):
    with pytest.raises(ApiError) as err:
        api.season(town, winter)
    assert err.value.status == 404


def test_hero_night_scores_as_its_square(aws):
    """The evening of 10 Jan 2026 at Amritsar (demo.json heroDate): score_now equals the strip."""
    demo = contracts.demo()
    square = next(n for n in api.season("amritsar", "2025-26")["nights"] if n["date"] == demo["heroDate"])
    risk = api.score_now("31.50_74.75", demo["heroDate"])
    assert risk["frostProb"] == pytest.approx(square["frostProb"], abs=1e-6)
    assert risk["band"] == square["band"] and round(risk["frostProb"] * 100) == square["chancePct"]
    assert risk["bandLowLying"] and risk["frostProbLowLying"] >= risk["frostProb"]


def test_score_now_refuses_a_night_that_is_not_archived(aws):
    assert api.score_now("29.00_75.50", "2026-12-18") is None
    assert api.score_now("10.00_10.00", "2023-01-16") is None


def test_truth_from_the_strip_and_from_the_replay_station(aws):
    from forecast.season import ARCHIVE_LABELS

    row = next(n for n in api.season("hisar", "2022-23")["nights"] if n["date"] == "2023-01-16")
    assert api.truth("29.00_75.50", "2023-01-16") == {
        "observedTminC": row["observedTminC"], "frostRisk": row["frostObserved"], "station": "Hisar",
        "source": "archive", "sourceLabel": ARCHIVE_LABELS[row["truthSource"]], "typedByHand": False,
        "quotable": row["truthQuotable"], "observedSource": "archive", "observedStation": "42131",
        "observedAt": None, "metarMinC": None}
    ambala = api.truth("30.25_76.75", "2023-01-16")
    assert ambala["station"] == "Ambala" and ambala["frostRisk"] == (ambala["observedTminC"] <= 4.0)
    assert api.truth("31.25_75.50", "2023-01-16") is None  # no station in that area


def test_truth_on_a_live_night_is_the_typed_reading(aws):
    risk = {"cellId": "29.00_75.50", "date": "2026-12-18", "towns": ["Hisar"], "band": "amber",
            "frostProb": 0.3}
    store.put_risk(risk)
    assert api.truth("29.00_75.50", "2026-12-18") is None
    store.put_truth("29.00_75.50", "2026-12-18", {"observedTminC": 3.2, "observedSource": "typed"})
    typed = api.truth("29.00_75.50", "2026-12-18")
    assert (typed["observedTminC"], typed["frostRisk"], typed["station"]) == (3.2, True, "Hisar")
    assert typed["source"] == typed["observedSource"] == "typed" and typed["typedByHand"] is True
    reading = {"observedTminC": 4.6, "observedSource": "synop", "observedStation": "42131",
               "observedAt": "2026-12-19T09:30:00+05:30"}
    store.put_truth("29.00_75.50", "2026-12-18", reading)
    synop = api.truth("29.00_75.50", "2026-12-18")
    assert synop["frostRisk"] is False and synop["typedByHand"] is False
    assert (synop["observedStation"], synop["observedAt"]) == ("42131", "2026-12-19T09:30:00+05:30")


def test_rescoring_keeps_a_typed_reading(aws):
    store.put_risk({"cellId": "29.00_75.50", "date": "2023-01-16", "band": "green"})
    store.put_truth("29.00_75.50", "2023-01-16", {"observedTminC": 0.6, "observedSource": "typed"})
    rescored = api.score_now("29.00_75.50", "2023-01-16")
    assert rescored["observedTminC"] == 0.6 and rescored["observedSource"] == "typed"
    assert api.get_risk("29.00_75.50", "2023-01-16") == rescored


def test_truth_is_only_written_onto_an_existing_risk(aws):
    assert store.put_truth("29.00_75.50", "2026-12-25", {"observedTminC": 1.0}) is None
    assert store.get_risk("29.00_75.50", "2026-12-25") is None


def test_archive_dates_and_towns():
    dates = api.archive_dates()
    assert dates["replayDates"] == ["2023-01-15", "2023-01-16", "2023-01-17", "2023-01-18"]
    assert dates["seasonTowns"] == sources.season_towns()
    assert "2026-01-10" in dates["seasonDates"] and api.is_archived("2026-01-10")
    assert not api.is_archived("2026-12-18")
    assert {"Hisar", "Jalandhar", "Sri Ganganagar", "Churu"} <= {t["name"] for t in api.towns()}
    assert api.accuracy() == json.loads((MODEL / "accuracy.json").read_text())
