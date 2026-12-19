"""POST /v1/signup and GET /v1/farmers/{farmerId}."""

from __future__ import annotations

from frostapi import common
from frostkit import deps, http, ids, limits, log
from frostkit.errors import ApiError
from frostkit.http import Request

# What the set-up screen may send. Anything else is dropped; above all `farmerId`, which only seeding sets.
# `"e2e": true` (scripts/e2e.py) asks for an `f_e2e_` ID, made here like any other: that farmer's reports are
# never counted and get swept. A caller never chooses an ID, so no ID can be predicted or squatted.
SIGNUP_FIELDS = ("name", "village", "lat", "lon", "crop", "sowingDate", "lowLying", "language")

# Every farmer is one more area or one more alert in the 16:30 run, so sign-ups are capped: per address
# (a household or a classroom behind one router fits easily) and for everyone together, per day.
SIGNUPS_PER_ADDRESS = 20
SIGNUP_ADDRESS_WINDOW_SEC = 3600
SIGNUPS_PER_DAY = 1000
SIGNUP_DAY_SEC = 86_400


def signup(req: Request) -> dict:
    data = req.json()
    limits.allow(f"signup#{req.source_ip or 'unknown'}", SIGNUP_ADDRESS_WINDOW_SEC, max_calls=SIGNUPS_PER_ADDRESS)
    limits.allow("signup", SIGNUP_DAY_SEC, max_calls=SIGNUPS_PER_DAY)
    fields = {k: data[k] for k in SIGNUP_FIELDS if k in data}
    if data.get("e2e") is True:
        fields["farmerId"] = ids.e2e_farmer_id()
    farmer = deps.farmers().create_farmer(fields)
    log.event("farmer_signed_up", farmerId=farmer["farmerId"], cellId=farmer["cellId"], crop=farmer["crop"])
    return http.reply(201, farmer)


def get_farmer(req: Request, farmerId: str) -> dict:  # noqa: N803 (named after the path parameter)
    farmer = deps.farmers().get_farmer(common.farmer_id(farmerId))
    if farmer is None:
        raise ApiError.not_found(f"no farmer {farmerId}")
    return http.reply(200, farmer, max_age=http.CACHE_ARCHIVED_SEC, private=True)  # a person's name and position
