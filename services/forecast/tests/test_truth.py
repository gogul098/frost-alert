"""Automatic morning truth: the SYNOP parser on recorded replies, and the fetchTruth step."""
import io
import urllib.error
from pathlib import Path

import pytest

from forecast import api, sources, steps, store, truth

DATA = Path(__file__).resolve().parent / "data"
# recorded from OGIMET on 18 Dec 2026: Amritsar's 03 UTC report on the morning of 17 Dec
AMRITSAR_17_DEC = (DATA / "ogimet-42071-2026-12-17.txt").read_text()
# the same line with only the section-3 minimum group changed (constructed, not recorded)
NEGATIVE = AMRITSAR_17_DEC.replace(" 20042 ", " 21012 ")
NO_MINIMUM = AMRITSAR_17_DEC.replace(" 20042 ", " ")
# recorded by the training agent from aviationweather.gov: Amritsar airport (VIAR), night of 16 Dec
VIAR_16_DEC = (DATA / "truth" / "metar_VIAR_2026-12-16.json").read_text()


def test_parser_reads_the_minimum_after_333_not_the_dew_point():
    assert "20068 40202" in AMRITSAR_17_DEC  # the 2-group before 333 is the dew point, 6.8
    assert truth.parse_synop_min(AMRITSAR_17_DEC) == 4.2
    assert truth.parse_synop_min(AMRITSAR_17_DEC, "2026-12-17") == 4.2
    assert truth.parse_synop_min(AMRITSAR_17_DEC, "2026-12-18") is None


@pytest.mark.parametrize(("text", "expected"), [(NEGATIVE, -1.2), (NO_MINIMUM, None), ("", None),
                                                ("Status: 500\n", None)])
def test_parser_edge_cases(text, expected):
    assert truth.parse_synop_min(text) == expected


# ---------------------------------------------------------------- fetchTruth
NIGHT = "2026-12-16"  # the morning of 17 Dec scores the night that started on the 16th


@pytest.fixture
def calls(monkeypatch):
    """Answer OGIMET from the recorded reply for Amritsar, nothing for other stations; no sleeping."""
    seen = []

    def fake_get(url):
        seen.append(url)
        if "aviationweather" in url:
            return VIAR_16_DEC
        return AMRITSAR_17_DEC if "block=42071" in url else ""

    monkeypatch.setattr(truth, "_get", fake_get)
    monkeypatch.setattr(truth, "_sleep", lambda s: None)
    return seen


def _ogimet(calls):
    return [u for u in calls if "ogimet" in u]


def _calls_for_every_area():
    for area in sources.station_areas():
        store.put_risk({"cellId": area["cellId"], "date": NIGHT, "band": "green", "bandLowLying": "green",
                        "frostProb": 0.05, "tminModelC": 6.0, "towns": area["towns"]})


def test_fetch_truth_writes_once(aws, at, calls):
    at("2026-12-17T09:30:00+05:30")
    _calls_for_every_area()
    first = steps.handler({"op": "fetchTruth"})
    areas = len(sources.station_areas())
    assert first["night"] == NIGHT and first["written"] == 1 and first["noCall"] == 0
    assert len(first["missing"]) == areas - 1 and first["remaining"] == []
    assert len(_ogimet(calls)) == areas and "begin=202612170300" in calls[0] and "end=202612170300" in calls[0]
    risk = api.get_risk("31.50_74.75", NIGHT)
    assert (risk["observedTminC"], risk["observedSource"], risk["observedStation"]) == (4.2, "synop", "42071")
    assert risk["observedAt"].startswith("2026-12-17T09:30")
    second = steps.handler({"op": "fetchTruth", "date": NIGHT})
    assert second["written"] == 0 and second["already"] == 1
    assert len(_ogimet(calls)) == areas + areas - 1  # Amritsar is not asked again
    assert api.truth("31.50_74.75", NIGHT)["source"] == "synop"


def test_no_call_means_no_fetch(aws, calls):
    out = truth.fetch_truth(NIGHT)
    assert out["noCall"] == len(sources.station_areas()) and calls == []


def test_archived_nights_are_never_fetched(aws, calls):
    assert truth.fetch_truth("2026-01-10")["skipped"] and calls == []


def test_429_stops_the_pass_and_leaves_the_rest(aws, monkeypatch, calls):
    _calls_for_every_area()

    def throttled(url):
        calls.append(url)
        raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, io.BytesIO(b""))

    monkeypatch.setattr(truth, "_get", throttled)
    out = truth.fetch_truth(NIGHT)
    assert len(_ogimet(calls)) == 1 and out["written"] == 0
    assert out["remaining"] == [a["station"] for a in sources.station_areas()]
    assert "failed" in out["metar"]  # never raises


def test_timeouts_leave_the_station_in_remaining_and_go_on(aws, monkeypatch, calls):
    _calls_for_every_area()

    def flaky(url):
        calls.append(url)
        if "block=42071" in url:
            return AMRITSAR_17_DEC
        raise TimeoutError("timed out")

    monkeypatch.setattr(truth, "_get", flaky)
    out = truth.fetch_truth(NIGHT)
    assert out["written"] == 1 and len(out["remaining"]) == len(sources.station_areas()) - 1


def test_stops_at_the_time_budget(aws, monkeypatch, calls):
    _calls_for_every_area()
    ticks = iter(range(0, 10_000, 30))  # every check of the clock is 30 s later
    monkeypatch.setattr(truth, "_monotonic", lambda: next(ticks))
    out = truth.fetch_truth(NIGHT, budget_s=100)
    asked = _ogimet(calls)
    assert 0 < len(asked) < len(sources.station_areas())
    assert len(out["remaining"]) == len(sources.station_areas()) - len(asked)


def test_close_night_of_a_live_run_picks_up_missed_readings(aws, at, calls):
    at("2026-12-17T16:30:00+05:30")
    _calls_for_every_area()
    out = steps.handler({"op": "closeNight", "date": "2026-12-17", "mode": "live", "runId": "r"})
    assert out["closedDate"] == NIGHT and out["truth"]["written"] == 1


def test_fetch_station_errors(monkeypatch):
    from frostkit.errors import RetryableError

    def page(url):
        return "<html>busy</html>"

    monkeypatch.setattr(truth, "_get", page)
    with pytest.raises(RetryableError):
        truth.fetch_station("42071", "2026-12-17")


# ---------------------------------------------------------------- airport cross-check (F7)
AMRITSAR = "31.50_74.75"


def test_metar_is_stored_beside_synop_and_never_replaces_it(aws, at, calls):
    at("2026-12-17T11:30:00+05:30")
    _calls_for_every_area()
    out = truth.fetch_truth(NIGHT)
    assert out["metar"]["written"] == 1 and len([u for u in calls if "aviationweather" in u]) == 1
    risk = api.get_risk(AMRITSAR, NIGHT)
    assert (risk["observedTminC"], risk["observedSource"], risk["metarMinC"]) == (4.2, "synop", 4.0)
    reading = {"observedTminC": 9.0, "observedSource": "metar"}
    assert store.put_truth(AMRITSAR, NIGHT, reading, keep_synop=True) is None
    assert api.get_risk(AMRITSAR, NIGHT)["observedSource"] == "synop"


def test_metar_becomes_the_reading_only_after_11_and_synop_still_wins(aws, at, monkeypatch, calls):
    _calls_for_every_area()
    no_synop = lambda url: VIAR_16_DEC if "aviationweather" in url else ""  # noqa: E731
    monkeypatch.setattr(truth, "_get", no_synop)
    at("2026-12-17T09:30:00+05:30")
    truth.fetch_truth(NIGHT)
    risk = api.get_risk(AMRITSAR, NIGHT)
    assert risk["metarMinC"] == 4.0 and risk["observedSource"] is None  # cross-check only, before 11:00
    at("2026-12-17T11:00:00+05:30")
    assert truth.fetch_truth(NIGHT)["metar"]["promoted"] == 1
    risk = api.get_risk(AMRITSAR, NIGHT)
    assert (risk["observedTminC"], risk["observedSource"], risk["observedStation"]) == (4.0, "metar", "42071")
    assert api.truth(AMRITSAR, NIGHT)["sourceLabel"].endswith("whole degrees")
    monkeypatch.setattr(truth, "_get", lambda url: AMRITSAR_17_DEC if "block=42071" in url else "")
    at("2026-12-17T16:30:00+05:30")
    assert truth.fetch_truth(NIGHT)["written"] == 1  # the late SYNOP report replaces the airport reading
    risk = api.get_risk(AMRITSAR, NIGHT)
    assert (risk["observedTminC"], risk["observedSource"], risk["metarMinC"]) == (4.2, "synop", 4.0)
