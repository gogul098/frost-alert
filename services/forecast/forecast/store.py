"""The forecast package's tables. Only this module touches them.

- `frost-risk`    key (cellId, date), index byDate: one Risk per area-night.
- `frost-reports` key (cellDate, farmerId), indexes byDate (date, cellFarmer) and byRecent
                  (kind, reportedAt): one morning report per farmer per night.
- `frost-areas`   key cellId: the area correction (only written while AREA_ADJUST is on).
"""
from __future__ import annotations

from collections.abc import Iterable

from botocore.exceptions import ClientError

from frostkit import aws, db, ids, tables

RISK, REPORTS, AREAS = "risk", "reports", "areas"
REPORT_KIND = "report"
_RISK_KEYS = ("cellId", "date")
_BATCH_GET_MAX = 100


# ---------------------------------------------------------------- risk
TRUTH_FIELDS = ("observedTminC", "observedSource", "observedStation", "observedAt", "metarMinC")


def _with_truth(item: dict) -> dict:
    """Every Risk carries the station-reading fields (null until a reading lands)."""
    return {**{f: None for f in TRUTH_FIELDS}, **item}


def _set(cell_id: str, date: str, fields: dict, *, require_existing: bool = False,
         condition: db.ConditionBase | None = None) -> dict | None:
    """SET `fields` on one Risk, leaving its other attributes alone. -> the stored item, or None
    when `require_existing` (or `condition`) does not hold."""
    args = {
        "Key": {"cellId": cell_id, "date": date},
        "UpdateExpression": "SET " + ", ".join(f"#f{i} = :f{i}" for i in range(len(fields))),
        "ExpressionAttributeNames": {f"#f{i}": k for i, k in enumerate(fields)},
        "ExpressionAttributeValues": {f":f{i}": db.to_item(v) for i, v in enumerate(fields.values())},
        "ReturnValues": "ALL_NEW",
    }
    if require_existing:
        condition = db.Attr("cellId").exists() & condition if condition is not None else db.Attr("cellId").exists()
    if condition is not None:
        args["ConditionExpression"] = condition
    try:
        return _with_truth(db.from_item(db.table(RISK).update_item(**args)["Attributes"]))
    except ClientError as err:
        if condition is not None and db.is_conditional_failure(err):
            return None
        raise


def put_risk(risk: dict) -> dict:
    """Write a Risk and return it as stored. An update, not a put: a station reading already on
    that area-night (fetchTruth, scripts/add_truth.py) survives a re-score."""
    fields = {k: v for k, v in risk.items() if k not in _RISK_KEYS and not (k in TRUTH_FIELDS and v is None)}
    return _set(risk["cellId"], risk["date"], fields)


def put_truth(cell_id: str, date: str, fields: dict, *, keep_synop: bool = False) -> dict | None:
    """Add station-reading fields to an existing Risk; None if that area-night has no Risk (or,
    with `keep_synop`, if it already holds a SYNOP reading, which nothing may overwrite)."""
    unknown = set(fields) - set(TRUTH_FIELDS)
    if unknown:
        raise ValueError(f"not station-reading fields: {sorted(unknown)}")
    source = db.Attr("observedSource")
    condition = (source.not_exists() | source.ne("synop")) if keep_synop else None
    return _set(cell_id, date, fields, require_existing=True, condition=condition)


def get_risk(cell_id: str, date: str) -> dict | None:
    item = db.get(RISK, {"cellId": cell_id, "date": date})
    return _with_truth(item) if item else None


def risks_for_date(date: str) -> list[dict]:
    return [_with_truth(i) for i in db.query_all(RISK, {"date": date}, index="byDate")]


def get_risks(keys: Iterable[tuple[str, str]]) -> dict[tuple[str, str], dict]:
    """Many Risks by (cellId, date) in as few BatchGetItem calls as possible."""
    wanted = sorted(set(keys))
    found: dict[tuple[str, str], dict] = {}
    name = tables.spec(RISK).name
    dynamodb = aws.resource("dynamodb")
    for start in range(0, len(wanted), _BATCH_GET_MAX):
        request = {name: {"Keys": [{"cellId": c, "date": d} for c, d in wanted[start:start + _BATCH_GET_MAX]]}}
        while request:
            response = dynamodb.batch_get_item(RequestItems=request)
            for item in response.get("Responses", {}).get(name, []):
                risk = _with_truth(db.from_item(item))
                found[(risk["cellId"], risk["date"])] = risk
            request = response.get("UnprocessedKeys") or None
    return found


# ---------------------------------------------------------------- reports
def put_report(report: dict) -> dict:
    """Store one farmer's report for one night; a second one for the same night replaces it."""
    item = {
        **report,
        "cellDate": ids.cell_date(report["cellId"], report["date"]),
        "cellFarmer": f"{report['cellId']}#{report['farmerId']}",
        "kind": REPORT_KIND,
    }
    db.put(REPORTS, item)
    return item


def get_report(cell_id: str, date: str, farmer_id: str) -> dict | None:
    return db.get(REPORTS, {"cellDate": ids.cell_date(cell_id, date), "farmerId": farmer_id})


def reports_for_area(cell_id: str, date: str) -> list[dict]:
    return db.query_all(REPORTS, {"cellDate": ids.cell_date(cell_id, date)})


def reports_for_date(date: str) -> list[dict]:
    """Every report of one night except the end-to-end check's own (never in public totals or maps)."""
    return _public(db.query_all(REPORTS, {"date": date}, index="byDate"))


def recent_reports(limit: int) -> list[dict]:
    return _public(db.query(REPORTS, {"kind": REPORT_KIND}, index="byRecent", limit=limit, descending=True).items)


def _public(items: list[dict]) -> list[dict]:
    return [item for item in items if not ids.is_e2e_farmer(item.get("farmerId"))]


# ---------------------------------------------------------------- areas
def get_area(cell_id: str) -> dict | None:
    return db.get(AREAS, {"cellId": cell_id})


def put_areas(states: Iterable[dict]) -> int:
    return db.batch_put(AREAS, states)
