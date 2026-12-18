import json
from datetime import date

import pytest

from farmers.seed import plan, town_slug
from farmers.stage import stage_for
from farmers.validate import clean_signup
from frostkit import paths

TOWNS = [
    {"name": "Jalandhar", "lat": 31.33, "lon": 75.58, "cellId": "31.25_75.50"},
    {"name": "Hisar", "lat": 29.15, "lon": 75.72, "cellId": "29.00_75.50"},
    {"name": "Sri Ganganagar", "lat": 29.92, "lon": 73.88, "cellId": "29.75_73.75"},
]
TODAY = date(2026, 12, 18)


def test_film_farmers_open_the_season_town():
    first, second = plan(TOWNS, "hisar", 4, TODAY)[:2]
    film = ("farmerId", "village", "crop", "lowLying", "sowingDate")
    assert tuple(first[k] for k in film) == ("f_demo_0001", "Hisar", "potato", False, "2026-11-05")
    assert tuple(second[k] for k in film) == ("f_demo_0002", "Hisar", "mustard", True, "2026-10-25")


@pytest.mark.parametrize("night", ["2023-01-16", "2026-01-10", "2026-12-18", "2026-12-19", "2026-12-20"])
def test_film_potato_farmer_is_mid_stage_on_the_hero_and_live_nights(night):
    potato = plan(TOWNS, "hisar", 4, TODAY)[0]
    assert stage_for(potato["crop"], potato["sowingDate"], night) == "mid"


def test_every_town_gets_per_cell_farmers_with_sequential_ids():
    signups = plan(TOWNS, "sri-ganganagar", 4, TODAY)
    assert [s["farmerId"] for s in signups] == [f"f_demo_{n:04d}" for n in range(1, 13)]
    assert [s["village"] for s in signups[::4]] == ["Sri Ganganagar", "Hisar", "Jalandhar"]


def test_crops_alternate_and_a_quarter_are_low_lying():
    signups = plan(TOWNS, "hisar", 8, TODAY)
    town = signups[:8]
    assert [s["crop"] for s in town] == ["potato", "mustard"] * 4
    assert sum(s["lowLying"] for s in signups) == len(signups) // 4


def test_other_farmers_follow_the_pattern():
    other_area = plan(TOWNS, "hisar", 4, TODAY)[4:8]
    assert [s["sowingDate"] for s in other_area] == ["2026-10-10", "2026-10-30", "2026-11-19", "2026-12-10"]
    assert [s["lowLying"] for s in other_area] == [True, False, False, False]


def test_sowing_window_is_last_years_until_10_december_has_passed():
    assert plan(TOWNS, "hisar", 2, date(2026, 12, 9))[0]["sowingDate"] == "2025-11-05"
    assert plan(TOWNS, "hisar", 2, date(2026, 12, 10))[0]["sowingDate"] == "2026-11-05"


def test_plan_is_deterministic_and_every_signup_is_valid():
    signups = plan(TOWNS, "hisar", 4, TODAY)
    assert signups == plan(list(reversed(TOWNS)), "hisar", 4, TODAY)
    for signup in signups:
        clean_signup(signup, TODAY)


def test_unknown_season_town_is_refused():
    with pytest.raises(ValueError, match="season town 'churu'"):
        plan(TOWNS, "churu", 4, TODAY)


def test_needs_room_for_both_demo_crops():
    with pytest.raises(ValueError, match="at least 2"):
        plan(TOWNS, "hisar", 1, TODAY)


def test_town_slug():
    assert town_slug("Sri Ganganagar") == "sri-ganganagar"
    assert town_slug("Hisar") == "hisar"


def test_towns_sharing_an_area_take_a_potato_and_mustard_pair_in_turn():
    neighbour = {"name": "Agroha", "lat": 29.2, "lon": 75.6, "cellId": "29.00_75.50"}  # Hisar's area
    signups = plan([*TOWNS, neighbour], "hisar", 4, TODAY)
    assert len(signups) == 12
    assert [s["village"] for s in signups[:4]] == ["Hisar", "Hisar", "Agroha", "Agroha"]


def test_every_seeded_id_has_the_demo_prefix():
    assert all(s["farmerId"].startswith("f_demo_") for s in plan(TOWNS, "hisar", 6, TODAY))


def test_every_station_town_in_the_season_index_gets_farmers():
    index = json.loads((paths.model_dir() / "season_index.json").read_text())["towns"]
    towns = [{"name": t["town"], "lat": t["lat"], "lon": t["lon"], "cellId": t["cellId"]} for t in index]
    villages = {s["village"] for s in plan(towns, "amritsar", 4, TODAY)}
    assert villages == {t["name"] for t in towns}
