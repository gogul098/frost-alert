"""Rate limits shared by every Lambda, stored in `frost-runs` under `date = "LIMIT#<name>"`.

A window opens at the first call and lasts `every_sec`; it admits `max_calls` calls. With the default
`max_calls=1` that is "at most one call per `every_sec`", which is what "Run this evening" needs.
"""

from __future__ import annotations

import math

from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError

from frostkit import clock, db
from frostkit.errors import RateLimited

_TABLE = "runs"
_SORT_KEY = "limit"
_KEEP_SEC = 86_400  # the table's TTL removes idle limit items after a day


def _key(name: str) -> dict:
    return {"date": f"LIMIT#{name}", "runId": _SORT_KEY}


def allow(name: str, every_sec: int, max_calls: int = 1) -> None:
    """Admit one call or raise `RateLimited` (429) with the seconds until the window reopens."""
    now = clock.now().timestamp()
    table = db.table(_TABLE)
    expires = int(now) + max(every_sec, _KEEP_SEC)
    try:
        table.update_item(
            Key=_key(name),
            UpdateExpression="SET windowStart = :now, calls = :one, expiresAt = :exp",
            ConditionExpression=Attr("windowStart").not_exists() | Attr("windowStart").lte(db.to_item(now - every_sec)),
            ExpressionAttributeValues={":now": db.to_item(now), ":one": 1, ":exp": expires},
        )
        return
    except ClientError as exc:
        if not db.is_conditional_failure(exc):
            raise
    try:
        table.update_item(
            Key=_key(name),
            UpdateExpression="ADD calls :one",
            ConditionExpression=Attr("calls").lt(max_calls) & Attr("windowStart").gt(db.to_item(now - every_sec)),
            ExpressionAttributeValues={":one": 1},
        )
        return
    except ClientError as exc:
        if not db.is_conditional_failure(exc):
            raise
    item = db.get(_TABLE, _key(name)) or {}
    reopens = float(item.get("windowStart", now)) + every_sec
    raise RateLimited(max(1, math.ceil(reopens - now)))


def reset(name: str) -> None:
    db.delete(_TABLE, _key(name))
