import json
from types import SimpleNamespace

import pytest

from farmers import api, seed
from frostkit import contracts, deps

TOWNS = [
    {"name": "Amritsar", "lat": 31.6333, "lon": 74.8667, "cellId": "31.50_74.75"},
    {"name": "Hisar", "lat": 29.1667, "lon": 75.7333, "cellId": "29.00_75.50"},
    {"name": "Jalandhar", "lat": 31.375, "lon": 75.625, "cellId": "31.25_75.50"},
]
CELL = {town["name"]: town["cellId"] for town in TOWNS}
OLD_DEMO = {"heroDate": "2023-01-16", "seasonTown": "hisar"}
NEW_DEMO = {"heroDate": "2026-01-10", "seasonTown": "amritsar"}


@pytest.fixture(autouse=True)
def towns(aws, monkeypatch):
    """forecast.api.towns() answers with three towns, among them both season towns."""
    monkeypatch.setattr(deps, "forecast", lambda: SimpleNamespace(towns=lambda: [dict(t) for t in TOWNS]))


def use_demo(monkeypatch, settings: dict) -> None:
    monkeypatch.setattr(contracts, "demo", lambda: {**contracts.load("demo"), **settings})


def counts_by_cell() -> dict[str, int]:
    return {c["cellId"]: c["farmers"] for c in api.list_cells()["cells"]}


def ids_in(cell_id: str) -> list[str]:
    return [f["farmerId"] for f in api.list_by_cell(cell_id)["farmers"]]


def test_every_town_gets_its_farmers():
    summary = seed.run(per_cell=4)
    assert summary == {"towns": 3, "farmers": 12, "created": 12, "unchanged": 0, "replaced": 0}
    assert counts_by_cell() == {cell_id: 4 for cell_id in CELL.values()}


@pytest.mark.parametrize("demo", [OLD_DEMO, NEW_DEMO, None], ids=["old", "new", "demo.json"])
def test_film_farmers_land_in_the_season_towns_area(monkeypatch, demo):
    if demo:
        use_demo(monkeypatch, demo)
    settings = contracts.demo()
    season_cell = next(t["cellId"] for t in TOWNS if seed.town_slug(t["name"]) == settings["seasonTown"])
    seed.run(per_cell=4)
    potato = api.get_farmer(settings["demoFarmers"]["potato"], on_date=settings["heroDate"])
    mustard = api.get_farmer(settings["demoFarmers"]["mustard"], on_date=settings["heroDate"])
    assert (potato["cellId"], potato["crop"], potato["lowLying"], potato["stage"]) == (
        season_cell,
        "potato",
        False,
        "mid",
    )
    assert (mustard["cellId"], mustard["crop"], mustard["lowLying"]) == (season_cell, "mustard", True)


def test_running_twice_changes_nothing():
    seed.run(per_cell=4)
    before = {c: ids_in(c) for c in counts_by_cell()}
    again = seed.run(per_cell=4)
    assert (again["created"], again["unchanged"], again["replaced"]) == (0, 12, 0)
    assert {c: ids_in(c) for c in counts_by_cell()} == before


def test_a_new_season_town_moves_the_film_farmers_and_their_counts(monkeypatch):
    use_demo(monkeypatch, OLD_DEMO)
    seed.run(per_cell=4)
    assert ids_in(CELL["Hisar"])[:2] == ["f_demo_0001", "f_demo_0002"]
    use_demo(monkeypatch, NEW_DEMO)
    summary = seed.run(per_cell=4)
    assert summary["replaced"] > 0
    assert ids_in(CELL["Amritsar"]) == ["f_demo_0001", "f_demo_0002", "f_demo_0003", "f_demo_0004"]
    assert counts_by_cell() == {cell_id: 4 for cell_id in CELL.values()}
    assert seed.run(per_cell=4)["unchanged"] == 12


def test_command_line(capsys):
    seed.main(["--per-cell", "2"])
    line = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert (line["event"], line["created"]) == ("demo_farmers_seeded", 6)


def test_command_line_refuses_too_few_farmers(capsys):
    with pytest.raises(SystemExit) as stopped:
        seed.main(["--per-cell", "1"])
    assert stopped.value.code == 2
    assert "at least 2" in capsys.readouterr().err
