"""The `frost-farmers` table: one item per farmer, plus one counter item per area.

A counter item is keyed `farmerId = "CELL#<cellId>"` with `kind = "cell"`, `farmers`, the area centre
(`lat`, `lon`) and `towns` (the place names its farmers gave). It has no `cellId` attribute, so the
`byCell` index holds only farmers and the `byKind` index holds only counters.
"""

from __future__ import annotations

from botocore.exceptions import ClientError

import emos
from frostkit import db

TABLE = "farmers"
COUNTER_PREFIX = "CELL#"
MY_LOCATION = "My location"  # the village of a farmer who shared their position; not a place name


def get(farmer_id: str) -> dict | None:
    return db.get(TABLE, {"farmerId": farmer_id})


def insert(farmer: dict) -> bool:
    """Store a new farmer and count it in its area. False, with nothing written, if the ID is taken."""
    try:
        db.put(TABLE, farmer, ConditionExpression=db.Attr("farmerId").not_exists())
    except ClientError as exc:
        if db.is_conditional_failure(exc):
            return False
        raise
    _count(farmer["cellId"], farmer["village"], 1)
    return True


def remove(farmer: dict) -> None:
    """Delete a stored farmer and take it off its area's count (used when re-seeding moves one)."""
    db.delete(TABLE, {"farmerId": farmer["farmerId"]})
    _count(farmer["cellId"], farmer["village"], -1)


def farmers_in_cell(cell_id: str, limit: int, start: str | None) -> db.Page:
    return db.query(TABLE, {"cellId": cell_id}, index="byCell", limit=limit, start=start)


def area_counters() -> list[dict]:
    return db.query_all(TABLE, {"kind": "cell"}, index="byKind")


def counter_id(cell_id: str) -> str:
    return COUNTER_PREFIX + cell_id


def cell_of_counter(counter: dict) -> str:
    return counter["farmerId"].removeprefix(COUNTER_PREFIX)


def _count(cell_id: str, village: str, change: int) -> None:
    lat, lon = emos.cell_centre(cell_id)
    adds: dict = {"farmers": change}
    if change > 0 and village != MY_LOCATION:
        adds["towns"] = {village}  # ADD on a string set is a union
    db.increment(
        TABLE,
        {"farmerId": counter_id(cell_id)},
        adds,
        set_if_absent={"kind": "cell", "lat": lat, "lon": lon},
        require_existing=change < 0,
    )
