"""Public place names come only from the model files in the repo, in a fixed order, never from a village
typed at sign-up: the live record, recent answers, a volunteer area's row, a station reading's label and
every new Risk. An area with no named place gets "Area near <closest named place>"."""
import json
from pathlib import Path

import pytest

from forecast import api, season, sources, steps, store
from frostkit import runs

LUDHIANA, DELHI = "30.75_75.75", "28.50_77.00"
UNNAMED = "29.25_75.75"  # an area with no station or replay town, next to Hisar
TYPED = "Visit spam.example now"


def _stored_risk(cell: str, date: str, towns: list[str]) -> None:
    """A Risk as an older build could have stored it, with a sign-up's typed village in `towns`."""
    store.put_risk({"cellId": cell, "date": date, "band": "green", "bandLowLying": "green", "frostProb": 0.02,
                    "frostProbLowLying": 0.02, "frostProbModel": 0.02, "areaCorrectionC": 0.0, "towns": towns})


def test_area_names_are_curated_and_in_a_fixed_order():
    assert sources.area_names(DELHI) == ["New Delhi Palam", "New Delhi Safdarjung"]  # station index order
    assert sources.area_names(LUDHIANA) == ["Ludhiana"]
    assert sources.area_names(UNNAMED) == []
    assert sources.area_label(DELHI) == "New Delhi Palam"


def test_an_unnamed_area_is_labelled_by_the_closest_named_place():
    assert sources.area_label(UNNAMED) == "Area near Hisar"
    assert sources.area_label("not-a-cell") == "not-a-cell"


def test_the_plan_and_a_new_risk_never_carry_typed_villages(aws, at, monkeypatch):
    from frostkit import deps

    at("2026-12-18T16:30:00+05:30")
    typed = [{"cellId": UNNAMED, "lat": 29.375, "lon": 75.875, "towns": [TYPED], "farmers": 2},
             {"cellId": LUDHIANA, "lat": 30.875, "lon": 75.875, "towns": [TYPED, "Ludhiana"], "farmers": 5}]
    monkeypatch.setattr(deps, "farmers", lambda: type("Farmers", (), {"list_cells": lambda self: {"cells": typed}})())
    plan = steps.handler({"op": "plan", "mode": "live", "trigger": "schedule"})
    cells = {c["cellId"]: c for c in plan["cells"]}
    assert cells[UNNAMED]["towns"] == [] and cells[LUDHIANA]["towns"] == ["Ludhiana"]
    recorded = json.loads((Path(__file__).resolve().parent / "data" / "open-meteo-amritsar.json").read_text())
    monkeypatch.setattr(sources, "fetch_live", lambda lat, lon: recorded)  # fetched on 17 Dec
    at("2026-12-17T16:30:00+05:30")
    risk = steps.score_area({"cellId": UNNAMED, "towns": [TYPED]}, "2026-12-17", "live")
    assert risk["towns"] == [] and TYPED not in str(store.get_risk(UNNAMED, "2026-12-17"))


def test_recent_answers_show_the_curated_name_even_if_a_stored_risk_has_typed_text(aws, report):
    _stored_risk(LUDHIANA, "2026-12-18", [TYPED])
    _stored_risk(UNNAMED, "2026-12-18", [TYPED])
    api.save_report(report("f_a", LUDHIANA, "2026-12-18", "no", mode="live", reportedAt="2026-12-19T07:00:00+05:30"))
    api.save_report(report("f_b", UNNAMED, "2026-12-18", "yes", mode="live", reportedAt="2026-12-19T07:05:00+05:30"))
    towns = {r["cellId"]: r["town"] for r in api.recent_reports()}
    assert towns == {LUDHIANA: "Ludhiana", UNNAMED: "Area near Hisar"}


def test_a_volunteer_area_row_never_shows_typed_text(aws, at, report):
    at("2026-12-19T09:00:00+05:30")
    runs.create("2026-12-18", "r_20261218_163000_aaaa", "live", "schedule", cells_total=20)
    runs.finish("2026-12-18", "r_20261218_163000_aaaa")
    _stored_risk(UNNAMED, "2026-12-18", [TYPED])
    api.save_report(report("f_v", UNNAMED, "2026-12-18", "no", mode="live", source="volunteer"))
    (night,) = api.live_nights("2026-12-18")["liveNights"]
    row = next(r for r in night["rows"] if r["cellId"] == UNNAMED)
    assert row["town"] == "Area near Hisar" and row["towns"] == ["Area near Hisar"]
    assert TYPED not in str(night)


@pytest.mark.parametrize(("cell", "label"), [(LUDHIANA, "Ludhiana"), (UNNAMED, "Area near Hisar")])
def test_a_reading_from_an_unknown_station_is_labelled_by_the_area(aws, cell, label):
    _stored_risk(cell, "2026-12-18", [TYPED])
    store.put_truth(cell, "2026-12-18", {"observedTminC": 4.0, "observedSource": "typed", "observedStation": "x"})
    assert season.truth(cell, "2026-12-18")["station"] == label
