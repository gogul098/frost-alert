"""GET /v1/push/key, POST /v1/push/subscribe, POST /v1/push/unsubscribe: the dusk alert on a phone.

`key` answers `{"enabled": false, "publicKey": null}` while push is off, so the app shows no button.
A subscription is one browser's push address for one farmer; only addresses at the known push
services are accepted (`frostkit.push`). Tonight's card is public by farmer ID already, so a push
for it tells nobody anything new.
"""

from __future__ import annotations

from frostapi import common
from frostkit import deps, http, limits, log, push
from frostkit.errors import ApiError
from frostkit.http import Request

CHANGES_PER_ADDRESS = 30
WINDOW_SEC = 3600
KEY_CACHE_SEC = 3600


def key(req: Request) -> dict:
    if not push.enabled():
        return http.reply(200, {"enabled": False, "publicKey": None}, max_age=300)
    return http.reply(200, {"enabled": True, "publicKey": push.public_key()}, max_age=KEY_CACHE_SEC)


def _farmer(req: Request, data: dict) -> str:
    farmer_id = common.farmer_id(data.get("farmerId"))
    limits.allow(f"push#{req.source_ip or 'unknown'}", WINDOW_SEC, max_calls=CHANGES_PER_ADDRESS)
    if deps.farmers().get_farmer(farmer_id) is None:
        raise ApiError.not_found(f"no farmer {farmer_id}")
    return farmer_id


def subscribe(req: Request) -> dict:
    data = req.json()
    if not push.enabled():
        raise ApiError.bad_request("push alerts are switched off")
    farmer_id = _farmer(req, data)
    sub = data.get("subscription")
    endpoint = sub.get("endpoint") if isinstance(sub, dict) else None
    try:
        push.subscribe(farmer_id, endpoint, data.get("lang") if isinstance(data.get("lang"), str) else "hi")
    except ValueError as err:
        raise ApiError.bad_request(str(err)) from None
    log.event("push_subscribed", farmerId=farmer_id)
    return http.reply(201, {"farmerId": farmer_id, "subscribed": True})


def unsubscribe(req: Request) -> dict:
    farmer_id = _farmer(req, req.json())
    push.unsubscribe(farmer_id)
    log.event("push_unsubscribed", farmerId=farmer_id)
    return http.reply(200, {"farmerId": farmer_id, "subscribed": False})
