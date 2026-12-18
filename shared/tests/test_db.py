from decimal import Decimal

import pytest

from frostkit import db


def test_floats_round_trip_without_binary_noise():
    item = db.to_item({"p": 0.1, "n": [1.5, 2], "nested": {"x": 3.0}, "flag": True, "none": None})
    assert item == {
        "p": Decimal("0.1"),
        "n": [Decimal("1.5"), 2],
        "nested": {"x": Decimal("3.0")},
        "flag": True,
        "none": None,
    }
    assert db.from_item(item) == {"p": 0.1, "n": [1.5, 2], "nested": {"x": 3}, "flag": True, "none": None}


def test_non_finite_floats_are_refused():
    with pytest.raises(ValueError):
        db.to_item({"p": float("nan")})


def test_put_get_delete(aws):
    db.put("risk", {"cellId": "29.00_75.50", "date": "2023-01-16", "frostProb": 0.71})
    assert db.get("risk", {"cellId": "29.00_75.50", "date": "2023-01-16"})["frostProb"] == 0.71
    db.delete("risk", {"cellId": "29.00_75.50", "date": "2023-01-16"})
    assert db.get("risk", {"cellId": "29.00_75.50", "date": "2023-01-16"}) is None


def test_query_pages_with_an_opaque_cursor(aws):
    db.batch_put("risk", ({"cellId": f"c{i:02d}", "date": "2023-01-16"} for i in range(7)))
    seen, cursor = [], None
    while True:
        page = db.query("risk", {"date": "2023-01-16"}, index="byDate", limit=3, start=cursor)
        seen += [i["cellId"] for i in page.items]
        if page.next is None:
            break
        cursor = page.next
    assert seen == [f"c{i:02d}" for i in range(7)]
    assert [i["cellId"] for i in db.query_all("risk", {"date": "2023-01-16"}, index="byDate", descending=True)][
        0
    ] == "c06"


def test_bad_cursor_is_a_value_error():
    with pytest.raises(ValueError):
        db.decode_cursor("not-a-cursor")


def test_increment_adds_and_sets_only_missing_fields(aws):
    key = {"farmerId": "CELL#29.00_75.50"}
    db.increment("farmers", key, {"farmers": 1}, set_if_absent={"kind": "cell", "lat": 29.125})
    item = db.increment("farmers", key, {"farmers": 1}, set_if_absent={"kind": "other", "lat": 0.0})
    assert item == {"farmerId": "CELL#29.00_75.50", "farmers": 2, "kind": "cell", "lat": 29.125}


def test_increment_can_require_an_existing_item(aws):
    assert db.increment("runs", {"date": "2023-01-16", "runId": "r_x"}, {"cellsDone": 1}, require_existing=True) is None
    assert db.get("runs", {"date": "2023-01-16", "runId": "r_x"}) is None


def test_batch_delete(aws):
    keys = [{"farmerId": f"f_{i}", "date": "2023-01-16"} for i in range(30)]
    assert db.batch_put("alerts", keys) == 30
    assert db.batch_delete("alerts", keys) == 30
    assert db.get("alerts", keys[0]) is None
