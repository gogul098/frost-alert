import json
from datetime import date
from pathlib import Path

import pytest

from farmers.validate import InvalidFarmer, clean_signup, is_farmer_id

CONTRACTS = Path(__file__).resolve().parents[3] / "contracts"
TODAY = date(2026, 12, 18)


def sample_request() -> dict:
    return json.loads((CONTRACTS / "farmers.create.request.json").read_text())


def problems_for(**changes) -> list[str]:
    data = sample_request() | changes
    with pytest.raises(InvalidFarmer) as caught:
        clean_signup(data, TODAY)
    return caught.value.problems


def test_contract_sample_is_valid():
    cleaned = clean_signup(sample_request(), TODAY)
    assert cleaned == {
        "farmerId": None,
        "name": "Demo Farmer",
        "village": "Nurmahal, Jalandhar",
        "lat": 31.096,
        "lon": 75.59,
        "crop": "potato",
        "sowingDate": "2026-11-05",
        "lowLying": True,
        "language": "hi",
    }


def test_defaults_for_optional_fields():
    data = {"village": "Hisar", "lat": 29.15, "lon": 75.72, "crop": "mustard", "sowingDate": "2026-10-20"}
    cleaned = clean_signup(data, TODAY)
    assert cleaned["lowLying"] is False
    assert cleaned["language"] == "hi"
    assert cleaned["name"] is None
    assert cleaned["farmerId"] is None


def test_text_is_trimmed_and_blank_name_dropped():
    cleaned = clean_signup(sample_request() | {"village": "  My location ", "name": "   "}, TODAY)
    assert cleaned["village"] == "My location"
    assert cleaned["name"] is None


def test_position_is_rounded_to_four_decimals():
    cleaned = clean_signup(sample_request() | {"lat": 29.123456789, "lon": 75}, TODAY)
    assert (cleaned["lat"], cleaned["lon"]) == (29.1235, 75.0)


def test_unknown_fields_are_ignored():
    cleaned = clean_signup(sample_request() | {"pushSubscription": {"endpoint": "x"}}, TODAY)
    assert "pushSubscription" not in cleaned


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"village": ""}, "village"),
        ({"village": "   "}, "village"),
        ({"village": "x" * 81}, "village"),
        ({"village": None}, "village"),
        ({"village": 42}, "village"),
        ({"name": "x" * 81}, "name"),
        ({"name": ["Demo"]}, "name"),
        ({"lat": 5.99}, "lat"),
        ({"lat": 38.01}, "lat"),
        ({"lat": "31.1"}, "lat"),
        ({"lat": True}, "lat"),
        ({"lat": float("nan")}, "lat"),
        ({"lat": None}, "lat"),
        ({"lon": 67.9}, "lon"),
        ({"lon": 98.1}, "lon"),
        ({"lon": float("inf")}, "lon"),
        ({"crop": "wheat"}, "crop"),
        ({"crop": "Potato"}, "crop"),
        ({"crop": None}, "crop"),
        ({"sowingDate": "2026-02-30"}, "sowingDate"),
        ({"sowingDate": "05-11-2026"}, "sowingDate"),
        ({"sowingDate": "20261105"}, "sowingDate"),
        ({"sowingDate": "2026-12-19"}, "sowingDate"),
        ({"sowingDate": None}, "sowingDate"),
        ({"lowLying": "yes"}, "lowLying"),
        ({"lowLying": 1}, "lowLying"),
        ({"language": "pa"}, "language"),
        ({"farmerId": "CELL#29.00_75.50"}, "farmerId"),
        ({"farmerId": "f_"}, "farmerId"),
        ({"farmerId": "f_" + "a" * 41}, "farmerId"),
    ],
)
def test_each_bad_field_is_named(changes, field):
    problems = problems_for(**changes)
    assert len(problems) == 1
    assert problems[0].startswith(f"{field} ")


def test_sowing_today_is_allowed():
    assert clean_signup(sample_request() | {"sowingDate": "2026-12-18"}, TODAY)["sowingDate"] == "2026-12-18"


def test_every_problem_is_reported_at_once():
    problems = problems_for(village="", lat=99, crop="rice")
    assert [p.split()[0] for p in problems] == ["village", "lat", "crop"]
    assert "village must be text of 1 to 80 characters" in str(InvalidFarmer(problems))


@pytest.mark.parametrize("body", [None, [], "farmer", 3])
def test_body_must_be_an_object(body):
    with pytest.raises(InvalidFarmer, match="JSON object"):
        clean_signup(body, TODAY)


@pytest.mark.parametrize(
    ("value", "ok"),
    [
        ("f_demo_0001", True),
        ("f_a1b2c3d4e5f6", True),
        ("CELL#31.00_75.50", False),
        ("f_01JFROST0001", True),
        ("", False),
        (None, False),
        ("g_demo", False),
    ],
)
def test_farmer_id_format(value, ok):
    assert is_farmer_id(value) is ok
