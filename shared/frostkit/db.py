"""DynamoDB over the tables in `frostkit.tables`, addressed by logical name ("farmers", "risk", ...).

Items go in and come out as plain JSON-ready dicts: floats are stored as Decimal and come back as
int (when whole) or float; string sets come back as sorted lists. Never scan in a request path.
"""

from __future__ import annotations

import base64
import json
import math
from collections.abc import Iterable, Mapping
from decimal import Decimal
from typing import Any, NamedTuple

from boto3.dynamodb.conditions import Attr, ConditionBase, Key
from botocore.exceptions import ClientError

from frostkit import aws, tables

__all__ = [
    "Attr",
    "Key",
    "Page",
    "batch_delete",
    "batch_put",
    "decode_cursor",
    "delete",
    "encode_cursor",
    "from_item",
    "get",
    "increment",
    "is_conditional_failure",
    "put",
    "query",
    "query_all",
    "table",
    "to_item",
]


class Page(NamedTuple):
    items: list[dict]
    next: str | None  # opaque cursor for the next page, or None on the last page


def table(logical: str):
    return aws.resource("dynamodb").Table(tables.spec(logical).name)


def to_item(value: Any) -> Any:
    """JSON-like value -> DynamoDB value (float -> Decimal, through str so 0.1 stays 0.1)."""
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"DynamoDB cannot store {value}")
        return Decimal(str(value))
    if isinstance(value, Mapping):
        return {k: to_item(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [to_item(v) for v in value]
    return value


def from_item(value: Any) -> Any:
    """DynamoDB value -> JSON-like value (Decimal -> int or float, set -> sorted list)."""
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, Mapping):
        return {k: from_item(v) for k, v in value.items()}
    if isinstance(value, list):
        return [from_item(v) for v in value]
    if isinstance(value, set | frozenset):
        return sorted(from_item(v) for v in value)
    return value


def encode_cursor(last_key: Mapping | None) -> str | None:
    if not last_key:
        return None
    raw = json.dumps(from_item(last_key), separators=(",", ":"), sort_keys=True)
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def decode_cursor(cursor: str | None) -> dict | None:
    """Raises ValueError on a cursor this module did not make."""
    if not cursor:
        return None
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4))
        key = json.loads(raw)
    except (ValueError, json.JSONDecodeError) as exc:
        raise ValueError("bad page cursor") from exc
    if not isinstance(key, dict):
        raise ValueError("bad page cursor")
    return to_item(key)


def is_conditional_failure(exc: BaseException) -> bool:
    return isinstance(exc, ClientError) and exc.response["Error"]["Code"] == "ConditionalCheckFailedException"


def get(logical: str, key: Mapping[str, Any]) -> dict | None:
    item = table(logical).get_item(Key=to_item(key)).get("Item")
    return from_item(item) if item else None


def put(logical: str, item: Mapping[str, Any], **kwargs: Any) -> None:
    """`kwargs` pass through to PutItem, e.g. `ConditionExpression=Attr("farmerId").not_exists()`."""
    table(logical).put_item(Item=to_item(item), **kwargs)


def delete(logical: str, key: Mapping[str, Any], **kwargs: Any) -> None:
    table(logical).delete_item(Key=to_item(key), **kwargs)


def _key_condition(where: Mapping[str, Any] | ConditionBase) -> ConditionBase:
    if isinstance(where, ConditionBase):
        return where
    conditions = [Key(name).eq(to_item(value)) for name, value in where.items()]
    if not conditions:
        raise ValueError("a query needs at least the partition key")
    combined = conditions[0]
    for condition in conditions[1:]:
        combined &= condition
    return combined


def query(
    logical: str,
    where: Mapping[str, Any] | ConditionBase,
    *,
    index: str | None = None,
    limit: int | None = None,
    start: str | None = None,
    descending: bool = False,
    filter: ConditionBase | None = None,
) -> Page:
    """One page. `where` is `{"cellId": c}` (equality on the keys) or a boto3 `Key(...)` condition."""
    args: dict[str, Any] = {"KeyConditionExpression": _key_condition(where), "ScanIndexForward": not descending}
    if index:
        args["IndexName"] = index
    if limit:
        args["Limit"] = limit
    if start:
        args["ExclusiveStartKey"] = decode_cursor(start)
    if filter is not None:
        args["FilterExpression"] = filter
    resp = table(logical).query(**args)
    return Page([from_item(i) for i in resp.get("Items", [])], encode_cursor(resp.get("LastEvaluatedKey")))


def query_all(
    logical: str,
    where: Mapping[str, Any] | ConditionBase,
    *,
    index: str | None = None,
    descending: bool = False,
    filter: ConditionBase | None = None,
) -> list[dict]:
    """Every page of a query (for bounded partitions: one area, one night, one run)."""
    items: list[dict] = []
    cursor: str | None = None
    while True:
        page = query(logical, where, index=index, start=cursor, descending=descending, filter=filter)
        items.extend(page.items)
        if page.next is None:
            return items
        cursor = page.next


def batch_put(logical: str, items: Iterable[Mapping[str, Any]]) -> int:
    """Write many items (25 per request, unprocessed items retried by boto3). Returns the count."""
    n = 0
    with table(logical).batch_writer() as writer:
        for item in items:
            writer.put_item(Item=to_item(item))
            n += 1
    return n


def batch_delete(logical: str, keys: Iterable[Mapping[str, Any]]) -> int:
    n = 0
    with table(logical).batch_writer() as writer:
        for key in keys:
            writer.delete_item(Key=to_item(key))
            n += 1
    return n


def increment(
    logical: str,
    key: Mapping[str, Any],
    counts: Mapping[str, int | float],
    *,
    set_if_absent: Mapping[str, Any] | None = None,
    require_existing: bool = False,
) -> dict | None:
    """Atomic ADD of `counts` (and SET of `set_if_absent` fields only where missing). Returns the new item.

    With `require_existing`, an item that does not exist is left alone and None is returned.
    """
    names: dict[str, str] = {}
    values: dict[str, Any] = {}
    adds, sets = [], []
    for i, (field, amount) in enumerate(counts.items()):
        names[f"#a{i}"], values[f":a{i}"] = field, to_item(amount)
        adds.append(f"#a{i} :a{i}")
    for i, (field, value) in enumerate((set_if_absent or {}).items()):
        names[f"#s{i}"], values[f":s{i}"] = field, to_item(value)
        sets.append(f"#s{i} = if_not_exists(#s{i}, :s{i})")
    expression = " ".join(
        part
        for part in (
            "SET " + ", ".join(sets) if sets else "",
            "ADD " + ", ".join(adds) if adds else "",
        )
        if part
    )
    args: dict[str, Any] = {
        "Key": to_item(key),
        "UpdateExpression": expression,
        "ExpressionAttributeNames": names,
        "ExpressionAttributeValues": values,
        "ReturnValues": "ALL_NEW",
    }
    if require_existing:
        first_key = next(iter(key))
        args["ConditionExpression"] = Attr(first_key).exists()
    try:
        return from_item(table(logical).update_item(**args)["Attributes"])
    except ClientError as exc:
        if require_existing and is_conditional_failure(exc):
            return None
        raise
