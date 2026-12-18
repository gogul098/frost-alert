"""Delete replay data for archived dates (before demo.json `liveSince`) so a video take starts clean, and
everything the end-to-end check wrote.

Clears frost-risk, frost-alerts, frost-reports and frost-runs items dated before liveSince, the replay
"latest run" pointer and the replay rate limit. Live nights and the live run pointer are never touched.
Also removes the e2e check's farmers (`f_e2e_` IDs, or the name older runs used) with their reports,
alerts and push subscriptions, on any date. Admin-only: it scans, which no request path may do.
"""

import argparse
from collections.abc import Iterable

import _repo  # noqa: F401
from boto3.dynamodb.conditions import Attr

from farmers import store as farmer_store
from frostkit import contracts, db, ids, limits, tables

NIGHTLY = ("risk", "alerts", "reports", "runs")
E2E_OLD_NAME = "E2E check"  # what scripts/e2e.py named its farmer before it used the f_e2e_ prefix
E2E_TABLES = ("reports", "alerts", "push_subs")  # every table with a farmerId on its items


def _scan(table: str, fields: Iterable[str], where=None) -> list[dict]:
    names = {f"#k{i}": k for i, k in enumerate(fields)}
    items, start = [], None
    while True:
        args = {"ProjectionExpression": ", ".join(names), "ExpressionAttributeNames": names}
        if where is not None:
            args["FilterExpression"] = where
        if start:
            args["ExclusiveStartKey"] = start
        page = db.table(table).scan(**args)
        items += [db.from_item(item) for item in page.get("Items", [])]
        start = page.get("LastEvaluatedKey")
        if not start:
            return items


def _key_fields(table: str) -> list[str]:
    spec = tables.spec(table)
    return [k for k in (spec.hash_key, spec.range_key) if k]


def archived_keys(table: str, before: str) -> list[dict]:
    return _scan(table, _key_fields(table), Attr("date").lt(before))


def remove_e2e(only: Iterable[str] | None = None, dry_run: bool = False) -> dict[str, int]:
    """Delete the e2e check's farmers (taking each off its area's count) and every report, alert and push
    subscription of theirs. `only`: just these farmer IDs (the check cleaning up after itself)."""
    only = set(only) if only is not None else None
    if only is None:
        found = _scan(
            "farmers",
            ("farmerId", "cellId", "village", "name"),
            Attr("farmerId").begins_with(ids.E2E_FARMER_PREFIX) | Attr("name").eq(E2E_OLD_NAME),
        )
    else:
        found = [f for f in (farmer_store.get(fid) for fid in sorted(only)) if f]
    marked = {f["farmerId"] for f in found} | (only or set())

    def is_mine(farmer_id: str) -> bool:
        return farmer_id in marked or (only is None and ids.is_e2e_farmer(farmer_id))

    counts = {"farmers": len(found)}
    doomed = {}
    for table in E2E_TABLES:
        keys = _key_fields(table)
        items = _scan(table, dict.fromkeys([*keys, "farmerId"]))
        doomed[table] = [{k: item[k] for k in keys} for item in items if is_mine(item.get("farmerId", ""))]
        counts[table] = len(doomed[table])
    if not dry_run:
        for farmer in found:
            farmer_store.remove(farmer)
        for table, keys in doomed.items():
            db.batch_delete(table, keys)
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="count only, delete nothing")
    args = parser.parse_args()
    verb = "found (dry run)" if args.dry_run else "deleted"
    e2e = remove_e2e(dry_run=args.dry_run)
    print("e2e check data " + verb + ": " + ", ".join(f"{n} {name}" for name, n in e2e.items()))
    live_since = contracts.demo()["liveSince"]
    for table in NIGHTLY:
        keys = archived_keys(table, live_since)
        if not args.dry_run:
            db.batch_delete(table, keys)
        print(f"{tables.spec(table).name}: {len(keys)} items before {live_since} {verb}")
    if not args.dry_run:
        db.delete("runs", {"date": "LATEST#replay", "runId": "latest"})
        limits.reset("replay")
        print("replay pointer and rate limit cleared")


if __name__ == "__main__":
    main()
