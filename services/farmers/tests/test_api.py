import inspect
import re

import pytest

from farmers import api, stage
from farmers.validate import InvalidFarmer
from frostkit import contracts, db, errors

SAMPLE_CELL = "31.00_75.50"  # 31.096, 75.59 in the contract sample
HISAR = {"village": "Hisar", "lat": 29.15, "lon": 75.72}  # a forecast town (config.response.json)
HISAR_CELL = "29.00_75.50"


def cell(cell_id: str) -> dict | None:
    return next((c for c in api.list_cells()["cells"] if c["cellId"] == cell_id), None)


def test_interface_matches_the_build_plan():
    def shape(fn):
        return [(p.name, p.default) for p in inspect.signature(fn).parameters.values()]

    empty = inspect.Parameter.empty
    assert shape(api.create_farmer) == [("data", empty)]
    assert shape(api.get_farmer)[0] == ("farmer_id", empty)
    assert shape(api.list_by_cell) == [("cell_id", empty), ("on_date", None), ("limit", 500), ("start", None)]
    assert shape(api.list_cells) == []
    assert api.stage_for is stage.stage_for


def test_create_returns_the_contract_shape(aws, signup):
    farmer = api.create_farmer(signup)
    assert list(farmer) == list(contracts.load("farmers.create.response"))
    assert re.fullmatch(r"f_[a-z0-9]{12}", farmer["farmerId"])
    assert farmer["cellId"] == SAMPLE_CELL
    assert farmer["stage"] == "mid"  # potato sown 5 Nov, 43 days before 18 Dec
    assert farmer["createdAt"] == "2026-12-18T16:30:00+05:30"
    assert farmer["inReplayArea"] is False
    assert {k: farmer[k] for k in signup} == signup


def test_in_replay_area_when_the_area_has_a_forecast_town(aws, signup):
    farmer = api.create_farmer(signup | HISAR)
    assert (farmer["cellId"], farmer["inReplayArea"]) == (HISAR_CELL, True)


def test_name_is_optional(aws, signup):
    del signup["name"]
    assert api.create_farmer(signup)["name"] is None


def test_new_farmers_add_to_their_area_counter(aws, signup):
    api.create_farmer(signup)
    api.create_farmer(signup | {"village": "My location", "lat": 31.2, "lon": 75.7})
    api.create_farmer(signup | HISAR)
    assert cell(SAMPLE_CELL) == {
        "cellId": SAMPLE_CELL,
        "lat": 31.125,
        "lon": 75.625,
        "towns": ["Nurmahal, Jalandhar"],
        "farmers": 2,
    }
    assert cell(HISAR_CELL)["farmers"] == 1


def test_a_taken_farmer_id_is_refused_and_not_counted(aws, signup):
    api.create_farmer(signup | {"farmerId": "f_demo_0001"})
    with pytest.raises(errors.ApiError) as refused:
        api.create_farmer(signup | {"farmerId": "f_demo_0001", "crop": "mustard"})
    assert (refused.value.status, refused.value.code) == (400, "BAD_REQUEST")
    assert api.get_farmer("f_demo_0001")["crop"] == "potato"
    assert cell(SAMPLE_CELL)["farmers"] == 1


def test_an_invalid_signup_writes_nothing(aws, signup):
    with pytest.raises(InvalidFarmer) as refused:
        api.create_farmer(signup | {"crop": "wheat", "lat": 1})
    assert refused.value.status == 400
    assert refused.value.body()["error"]["code"] == "BAD_REQUEST"
    assert api.list_cells() == {"cells": []}


def test_get_farmer_round_trip(aws, signup):
    created = api.create_farmer(signup)
    assert api.get_farmer(created["farmerId"]) == created


def test_get_farmer_gives_the_stage_on_the_date_asked(aws, signup):
    farmer_id = api.create_farmer(signup)["farmerId"]
    assert api.get_farmer(farmer_id, on_date="2026-11-20")["stage"] == "early"
    assert api.get_farmer(farmer_id, on_date="2023-02-28")["stage"] == "late"  # replayed winter, sown 5 Nov 2022


@pytest.mark.parametrize("farmer_id", ["f_nobody000000", "CELL#31.00_75.50", "", "../etc"])
def test_get_farmer_unknown_or_not_a_farmer(aws, signup, farmer_id):
    api.create_farmer(signup)
    assert api.get_farmer(farmer_id) is None


def test_list_by_cell_pages_through_one_area(aws, signup):
    created = {api.create_farmer(signup)["farmerId"] for _ in range(5)}
    api.create_farmer(signup | HISAR)
    seen, start, pages = [], None, 0
    while True:
        page = api.list_by_cell(SAMPLE_CELL, limit=2, start=start)
        assert page["cellId"] == SAMPLE_CELL and len(page["farmers"]) <= 2
        seen += [f["farmerId"] for f in page["farmers"]]
        pages += 1
        if page["next"] is None:
            break
        start = page["next"]
    assert sorted(seen) == seen and set(seen) == created and len(seen) == 5
    assert pages >= 3


def test_list_by_cell_matches_the_contract_and_uses_on_date(aws, signup):
    api.create_farmer(signup)
    page = api.list_by_cell(SAMPLE_CELL, on_date="2023-01-16")
    assert list(page) == list(contracts.load("farmers.by-cell.response"))
    assert page["next"] is None
    assert [f["stage"] for f in page["farmers"]] == ["mid"]  # sown 5 Nov 2022 for that winter
    assert list(page["farmers"][0]) == list(contracts.load("farmers.create.response"))


def test_list_by_cell_of_an_empty_area(aws):
    assert api.list_by_cell("10.00_77.00") == {"cellId": "10.00_77.00", "farmers": [], "next": None}


@pytest.mark.parametrize("limit", [0, 501])
def test_list_by_cell_limit_bounds(aws, limit):
    with pytest.raises(ValueError, match="limit"):
        api.list_by_cell(SAMPLE_CELL, limit=limit)


def test_area_counters_are_not_farmers(aws, signup):
    api.create_farmer(signup)
    assert db.get("farmers", {"farmerId": f"CELL#{SAMPLE_CELL}"})["kind"] == "cell"
    assert len(api.list_by_cell(SAMPLE_CELL)["farmers"]) == 1


def test_list_cells_matches_the_contract(aws, signup):
    api.create_farmer(signup)
    [only] = api.list_cells()["cells"]
    assert set(contracts.load("cells.response")["cells"][0]) <= set(only)
    assert set(only) == {"cellId", "lat", "lon", "towns", "farmers"}
