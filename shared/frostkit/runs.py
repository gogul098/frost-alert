"""Pipeline run records in `frost-runs` (key `date`, `runId`), shaped like contracts/run.response.json.

The API creates the record before it starts an execution (so polling works at once); `plan` (LoadAreas)
upserts it with `cellsTotal`; steps add progress; the state machine sets `status` and `finishedAt`
itself (MarkRunDone / MarkRunFailed). A pointer item per mode (`date = "LATEST#<mode>"`) answers
"latest run" with two reads and no scan.
"""

from __future__ import annotations

from datetime import datetime

from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError

from frostkit import clock, db

RUNNING, DONE, FAILED = "RUNNING", "DONE", "FAILED"
COUNTERS = ("cellsScored", "cellsDone", "alertsWritten")
_TABLE = "runs"
_POINTER_RUN_ID = "latest"


def _pointer_key(mode: str) -> dict:
    return {"date": f"LATEST#{mode}", "runId": _POINTER_RUN_ID}


def create(
    date: str,
    run_id: str,
    mode: str,
    trigger: str,
    *,
    cells_total: int | None = None,
    execution_arn: str | None = None,
) -> dict:
    """Create the run as RUNNING, or update `cellsTotal` / `executionArn` if it already exists. Idempotent."""
    started = clock.iso()
    fields = {"mode": mode, "trigger": trigger}
    if cells_total is not None:
        fields["cellsTotal"] = cells_total
    if execution_arn:
        fields["executionArn"] = execution_arn
    defaults = {
        "status": RUNNING,
        "startedAt": started,
        "finishedAt": None,
        "executionArn": None,
        "cellsTotal": 0,
        **{c: 0 for c in COUNTERS},
    }
    defaults = {k: v for k, v in defaults.items() if k not in fields}

    names, values, sets = {}, {}, []
    for i, (field, value) in enumerate(fields.items()):
        names[f"#f{i}"], values[f":f{i}"] = field, db.to_item(value)
        sets.append(f"#f{i} = :f{i}")
    for i, (field, value) in enumerate(defaults.items()):
        names[f"#d{i}"], values[f":d{i}"] = field, db.to_item(value)
        sets.append(f"#d{i} = if_not_exists(#d{i}, :d{i})")
    item = db.table(_TABLE).update_item(
        Key={"date": date, "runId": run_id},
        UpdateExpression="SET " + ", ".join(sets),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values,
        ReturnValues="ALL_NEW",
    )["Attributes"]
    db.put(_TABLE, {**_pointer_key(mode), "runDate": date, "latestRunId": run_id, "startedAt": item["startedAt"]})
    return db.from_item(item)


def get(date: str, run_id: str) -> dict | None:
    return db.get(_TABLE, {"date": date, "runId": run_id})


def add_progress(date: str, run_id: str, **counts: int) -> dict | None:
    """Atomic adds, e.g. `add_progress(d, r, cellsScored=1)`. A run that does not exist is left alone (None)."""
    unknown = set(counts) - set(COUNTERS)
    if unknown:
        raise ValueError(f"unknown run counters {sorted(unknown)}; allowed: {COUNTERS}")
    return db.increment(_TABLE, {"date": date, "runId": run_id}, counts, require_existing=True)


def finish(
    date: str, run_id: str, status: str = DONE, error: str | None = None, cells_failed: int | None = None
) -> dict | None:
    """Used by the inline (local) pipeline; on AWS the state machine marks the run itself (same fields)."""
    if status not in (DONE, FAILED):
        raise ValueError(f"a run finishes as {DONE} or {FAILED}, not {status!r}")
    values = {":s": status, ":t": clock.iso()}
    expression = "SET #status = :s, finishedAt = :t"
    if cells_failed is not None:
        values[":f"] = cells_failed
        expression += ", cellsFailed = :f"
    if error:
        values[":e"] = error
        expression += ", #error = :e"
    try:
        item = db.table(_TABLE).update_item(
            Key={"date": date, "runId": run_id},
            UpdateExpression=expression,
            ConditionExpression=Attr("runId").exists(),
            ExpressionAttributeNames={"#status": "status", **({"#error": "error"} if error else {})},
            ExpressionAttributeValues=values,
            ReturnValues="ALL_NEW",
        )["Attributes"]
    except ClientError as exc:
        if db.is_conditional_failure(exc):
            return None
        raise
    return db.from_item(item)


def for_date(date: str) -> list[dict]:
    """Every run for one night, newest first."""
    runs = db.query_all(_TABLE, {"date": date})
    return sorted(runs, key=lambda r: r.get("startedAt") or "", reverse=True)


def latest(date: str | None = None, mode: str | None = None) -> dict | None:
    """The newest run for `date`; without a date, the newest run of `mode` ("live" or "replay")."""
    if date:
        runs = [r for r in for_date(date) if mode is None or r.get("mode") == mode]
        return runs[0] if runs else None
    if not mode:
        raise ValueError("latest() needs a date or a mode")
    pointer = db.get(_TABLE, _pointer_key(mode))
    return get(pointer["runDate"], pointer["latestRunId"]) if pointer else None


def active(date: str, within_sec: int = 300, at: datetime | None = None) -> dict | None:
    """A run for `date` still RUNNING that started less than `within_sec` ago (older ones count as stuck)."""
    cutoff = (at or clock.now()).timestamp() - within_sec
    for run in for_date(date):
        started = run.get("startedAt")
        if run.get("status") == RUNNING and started and datetime.fromisoformat(started).timestamp() >= cutoff:
            return run
    return None
