"""Farmers: who they are, where they farm and how far along their crop is.

Other packages use the farmers only through these functions (BUILD_PLAN 3.5). A Farmer is the shape of
`contracts/farmers.create.response.json`; its `stage` is worked out for the date asked, never stored.
"""

from __future__ import annotations

import emos
from farmers import store, validate
from farmers.stage import stage_for
from frostkit import clock, deps, errors, ids, log

__all__ = ["create_farmer", "get_farmer", "list_by_cell", "list_cells", "stage_for"]

MAX_PAGE = 500
_STORED_FIELDS = ("farmerId", "name", "village", "lat", "lon", "cellId", "crop", "sowingDate", "lowLying", "language")


def create_farmer(data: dict) -> dict:
    """Validate a sign-up and store it. `farmerId` may be passed (seeding); otherwise one is made.

    Raises `validate.InvalidFarmer` (400) for a bad sign-up, and 400 if a passed `farmerId` exists.
    """
    signup = validate.clean_signup(data, clock.parse_date(clock.today()))
    cell_id = emos.cell_id(signup["lat"], signup["lon"])
    farmer = {
        **signup,
        "farmerId": signup["farmerId"] or ids.farmer_id(),
        "cellId": cell_id,
        "inReplayArea": any(town["cellId"] == cell_id for town in deps.forecast().towns()),
        "createdAt": clock.iso(),
    }
    if not store.insert(farmer):
        raise errors.ApiError.bad_request(f"farmerId {farmer['farmerId']} is already taken")
    log.event("farmer_created", farmerId=farmer["farmerId"], cellId=cell_id, crop=farmer["crop"])
    return _public(farmer, clock.today())


def get_farmer(farmer_id: str, on_date: str | None = None) -> dict | None:
    """The Farmer, with the stage on `on_date` (default today, India time); None if unknown."""
    if not validate.is_farmer_id(farmer_id):
        return None  # also keeps area counter items ("CELL#...") from being read as farmers
    farmer = store.get(farmer_id)
    return _public(farmer, on_date or clock.today()) if farmer else None


def list_by_cell(cell_id: str, on_date: str | None = None, limit: int = MAX_PAGE, start: str | None = None) -> dict:
    """One page of an area's farmers, each with the stage on `on_date`. Pass `next` back as `start`."""
    if not 1 <= limit <= MAX_PAGE:
        raise ValueError(f"limit must be from 1 to {MAX_PAGE}")
    page = store.farmers_in_cell(cell_id, limit, start)
    day = on_date or clock.today()
    return {"cellId": cell_id, "farmers": [_public(f, day) for f in page.items], "next": page.next}


def list_cells() -> dict:
    """Every area that has farmers: its centre, the place names given there and how many farmers."""
    cells = [
        {
            "cellId": store.cell_of_counter(counter),
            "lat": counter["lat"],
            "lon": counter["lon"],
            "towns": counter.get("towns", []),
            "farmers": counter["farmers"],
        }
        for counter in store.area_counters()
        if counter["farmers"] > 0
    ]
    return {"cells": cells}


def _public(farmer: dict, on_date: str) -> dict:
    return {
        **{field: farmer.get(field) for field in _STORED_FIELDS},
        "stage": stage_for(farmer["crop"], farmer["sowingDate"], on_date),
        "inReplayArea": farmer.get("inReplayArea", False),
        "createdAt": farmer.get("createdAt"),
    }
