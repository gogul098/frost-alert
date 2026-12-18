"""The field-frost model in operation: where versions live, the monthly cycle, and tonight's number.

Storage, all under `s3://$BUCKET/field/`:
    models/<YYYY-MM>.json    every candidate ever fitted (the month it was tested on is its version)
    history/<YYYY-MM>.json   that month's record: counts, scores, decision, reason
    current.json             the pointer: which version is in use, or none. Written last, so a
                             half-finished month can never be in use.

Two switches, both off unless set:
    the monthly schedule (template parameter FieldRetrainEnabled) fits, tests and records;
    FIELD_MODEL=on makes the nightly run add `fieldFrost` to each Risk from the version in use.
`fieldFrost` is stored beside the call. It never changes the band, the action or the message.
A broken or missing model never fails a night: scoring carries on without it and logs why.
"""
from __future__ import annotations

import json
import math
import os
import re
import time
from datetime import date as _date

from botocore.exceptions import ClientError

from forecast import fieldfrost, fieldtrain, score
from frostkit import aws, clock, log

PREFIX = "field"
CURRENT_KEY = f"{PREFIX}/current.json"
TRAIN_WINTERS = 2      # the fit reads back to 1 November two winters before the test month
CACHE_S = 600.0        # a warm Lambda re-reads the pointer at most every ten minutes
_MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_cache: dict = {}


def enabled() -> bool:
    return os.environ.get("FIELD_MODEL", "off").strip().lower() == "on"


def clear_cache() -> None:
    _cache.clear()


def model_key(version: str) -> str:
    return f"{PREFIX}/models/{version}.json"


def history_key(month: str) -> str:
    return f"{PREFIX}/history/{month}.json"


def _get(key: str) -> dict | None:
    try:
        body = aws.client("s3").get_object(Bucket=aws.bucket(), Key=key)["Body"]
    except ClientError as err:
        if err.response["Error"]["Code"] in ("NoSuchKey", "404"):
            return None
        raise
    return json.loads(body.read())


def _put(key: str, body: dict) -> None:
    aws.client("s3").put_object(Bucket=aws.bucket(), Key=key, ContentType="application/json",
                                Body=json.dumps(body, indent=1).encode())


def problems(model: object) -> list[str]:
    """Why a stored model must not be used; empty when it is sound."""
    if not isinstance(model, dict):
        return ["not a JSON object"]
    out = []
    if model.get("modelVersion") != fieldfrost.MODEL_VERSION:
        out.append(f"modelVersion is {model.get('modelVersion')!r}, this code reads {fieldfrost.MODEL_VERSION!r}")
    if model.get("features") != list(fieldfrost.FEATURES):
        out.append("features do not match this code")
    weights = model.get("weights") if isinstance(model.get("weights"), dict) else {}
    numbers = [model.get("intercept"), *(weights.get(n) for n in fieldfrost.FEATURES)]
    areas = model.get("areas") if isinstance(model.get("areas"), dict) else None
    if areas is None:
        out.append("no areas")
    else:
        numbers += [a.get("offset") if isinstance(a, dict) else None for a in areas.values()]
    if any(isinstance(n, bool) or not isinstance(n, int | float) or not math.isfinite(n) for n in numbers):
        out.append("a weight or offset is missing or not a finite number")
    elif weights.get("margin", 0) <= 0:
        out.append("a colder forecast would mean less frost")
    return out


def _check_month(month: str) -> str:
    if not isinstance(month, str) or not _MONTH.match(month):
        raise ValueError(f"month must be YYYY-MM, not {month!r}")
    return month


# ---------------------------------------------------------------- versions
def pointer() -> dict | None:
    """`{"version": "2027-01" | None, "promotedAt", "by", "previous"}`, or None before any decision."""
    return _get(CURRENT_KEY)


def history(month: str) -> dict | None:
    return _get(history_key(_check_month(month)))


def stored_model(version: str) -> dict | None:
    return _get(model_key(_check_month(version)))


def current(*, fresh: bool = False) -> dict | None:
    """The model in use, or None (never promoted, switched off, or unsound: logged, not raised)."""
    now = time.monotonic()
    if not fresh and "at" in _cache and now - _cache["at"] < CACHE_S:
        return _cache["model"]
    model = None
    version = (pointer() or {}).get("version")
    if version:
        model = stored_model(version)
        wrong = problems(model)
        if wrong:
            log.event("field_model_unusable", level="error", version=version, problems=wrong)
            model = None
    _cache.update(at=now, model=model)
    return model


def _point(version: str | None, by: str) -> dict:
    before = pointer() or {}
    body = {"version": version, "promotedAt": clock.iso(), "by": by, "previous": before.get("version")}
    _put(CURRENT_KEY, body)
    clear_cache()
    log.event("field_model_pointer", version=version, previous=body["previous"], by=by)
    return body


def promote(version: str, *, by: str) -> dict:
    """Put a stored version in use. Refuses a version that is missing or unsound."""
    wrong = problems(stored_model(version))
    if wrong:
        raise ValueError(f"field model {version} cannot be used: {'; '.join(wrong)}")
    return _point(version, by)


def switch_off(*, by: str) -> dict:
    """No field model in use (the nightly run stops adding `fieldFrost`). Stored versions stay."""
    return _point(None, by)


# ---------------------------------------------------------------- the monthly cycle
def previous_month(today: str | None = None) -> str:
    d = _date.fromisoformat(today or clock.today())
    return f"{d.year - 1}-12" if d.month == 1 else f"{d.year}-{d.month - 1:02d}"


def window(month: str) -> tuple[str, str]:
    """(first, last) evening read for a test month: back to 1 Nov, TRAIN_WINTERS winters before it."""
    year, m = int(month[:4]), int(month[5:])
    season_start = year if m >= 11 else year - 1  # the year this month's winter began
    nxt = _date(year + 1, 1, 1) if m == 12 else _date(year, m + 1, 1)
    return f"{season_start - TRAIN_WINTERS + 1}-11-01", clock.add_days(nxt.isoformat(), -1)


def monthly(month: str | None = None, *, force: bool = False) -> dict:
    """Fit on the nights before `month`, test on it, record the result, and promote, keep or
    retire by the written rule (`fieldfrost.retrain`). `month` defaults to last month and must be over.
    A month already judged is returned as recorded (`alreadyRun`) unless `force`."""
    month = _check_month(month or previous_month())
    if month >= clock.today()[:7]:
        raise ValueError(f"{month} is not over yet")
    recorded = None if force else history(month)
    if recorded is not None:
        return {**recorded, "alreadyRun": True}
    start, end = window(month)
    rows = fieldtrain.training_rows(start, end)
    before = (pointer() or {}).get("version")
    result = fieldfrost.retrain(rows, month, current(fresh=True))
    candidate = result.pop("candidate")
    record = {**result, "window": {"from": start, "to": end}, "rows": len(rows), "ranAt": clock.iso(),
              "versionBefore": before, "versionAfter": before, "modelKey": None}
    if candidate is not None:
        _put(model_key(month), {**candidate, "version": month})
        record["modelKey"] = model_key(month)
    if record["decision"] == "promote":
        record["versionAfter"] = month
    elif record["decision"] == "retire":
        record["versionAfter"] = None
    _put(history_key(month), record)
    if record["decision"] == "promote":
        promote(month, by="monthly")
    elif record["decision"] == "retire":
        switch_off(by="monthly")
    log.event("field_retrained", month=month, decision=record["decision"], reason=record["reason"],
              rows=len(rows), trainNights=record["trainNights"], testNights=record["testNights"],
              brier=record["brier"], versionAfter=record["versionAfter"])
    return record


# ---------------------------------------------------------------- tonight
def for_risk(risk: dict) -> dict | None:
    """The field-frost numbers for one Risk, or None (flag off, nothing promoted, or any failure)."""
    if not enabled():
        return None
    try:
        model = current()
        if model is None:
            return None
        inputs = risk.get("inputs", {})
        row = {"cellId": risk["cellId"], "tminModelC": risk["tminModelC"], "sdC": risk["sdC"],
               "cloud": inputs.get("cloud_night"), "wind": inputs.get("wind_night")}
        prob = round(fieldfrost.predict(model, {**row, "lowShare": 0.0}), 6)
        low = round(fieldfrost.predict(model, {**row, "lowShare": 1.0}), 6)
        area = model["areas"].get(risk["cellId"], {})
        return {"prob": prob, "chancePct": score.chance_pct(prob), "probLowLying": low,
                "chancePctLowLying": score.chance_pct(low), "version": model.get("version"),
                "areaNights": int(area.get("nights", 0))}
    except Exception as err:  # noqa: BLE001 - the evening call must never fail because of this extra
        log.error("field_model_failed", err, cell=risk.get("cellId"), date=risk.get("date"))
        return None
