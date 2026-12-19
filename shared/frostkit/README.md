# frostkit

Shared plumbing for the four packages. Standard library + boto3 only (moto is imported by `local` alone).
Import modules, not names: `from frostkit import db, clock, runs`. Owned by the lead; ask for changes.

## Modules

| Module | Public functions |
| --- | --- |
| `errors` | `RetryableError` (Step Functions retries it by class name), `ApiError(status, code, message, **extra)`, `ApiError.bad_request(msg)`, `ApiError.not_found(msg)`, `RateLimited(retry_after_sec)` (429) |
| `http` | `parse(event) -> Request` (HTTP API payload 2.0; base64 bodies; >20 KB -> 413 `BAD_REQUEST`), `Request.method / path / query / headers / body`, `Request.arg(name, default=None)`, `Request.require(name)`, `Request.json() -> dict`, `reply(status, body, max_age=0, headers=None, private=False)` (`max_age>0` -> `Cache-Control: public, max-age=N`, or `private, max-age=N` with `private=True` for a reply that holds a farmer's profile; else `no-store`), `error_reply(ApiError)`, `respond(event, route)` (route: `Request -> reply dict`; OPTIONS preflight -> 204 without routing; ApiError -> its reply, anything else -> 500 `INTERNAL`, logged), constants `CACHE_ARCHIVED_SEC = 300`, `CACHE_LIVE_SEC = 30` |
| `db` | `get(table, key)`, `put(table, item, **PutItem kwargs)`, `delete(table, key)`, `query(table, where, *, index=None, limit=None, start=None, descending=False, filter=None) -> Page(items, next)`, `query_all(...) -> list`, `batch_put(table, items) -> n`, `batch_delete(table, keys) -> n`, `increment(table, key, counts, *, set_if_absent=None, require_existing=False) -> new item or None`, `is_conditional_failure(exc)`, `table(name)` (boto3 Table for anything else), `to_item / from_item`, `Key`, `Attr` |
| `tables` | `TABLES`, `spec(name)`, `create_table_args(spec)`, `create_all(client)` |
| `clock` | `IST`, `now()`, `iso(at=None)` (`2026-12-18T18:15:02+05:30`), `today()`, `night_date(at=None)`, `parse_date(s)` (strict, ValueError), `add_days(date, n)` |
| `ids` | `farmer_id()`, `run_id(night, at=None)`, `cell_date(cell_id, date)`, `report_id(cell_id, date, farmer_id)` |
| `runs` | `create(date, run_id, mode, trigger, *, cells_total=None, execution_arn=None) -> Run`, `get(date, run_id)`, `add_progress(date, run_id, cellsScored=1 / cellsDone=1 / alertsWritten=n)`, `finish(date, run_id, status="DONE", error=None, cells_failed=None)`, `for_date(date)`, `latest(date=None, mode=None)`, `active(date, within_sec=300)`; constants `RUNNING`, `DONE`, `FAILED` |
| `limits` | `allow(name, every_sec, max_calls=1)` (raises `RateLimited`), `reset(name)` |
| `deps` | `farmers()`, `forecast()`, `advisory()` -> the package's `api` module, or its fake when named in `FROST_FAKES` |
| `contracts` | `load("risk.response")` (fresh copy, `_note` removed), `demo()` |
| `paths` | `model_dir()` (`MODEL_DIR`, else bundle `model_data/`, else `services/forecast/model/`), `contracts_dir()` |
| `aws` | `client(service)`, `resource(service)` (cached, Region-pinned; S3 on its regional endpoint), `bucket()` (`BUCKET`), `region()` |
| `log` | `event(name, **fields)` (one JSON line), `error(name, exc, **fields)` |
| `local` | `start(**env_overrides) -> LocalAws` (also a context manager; `.stop()`) |

Table names are logical: `farmers`, `risk`, `reports`, `alerts`, `runs`, `areas`, `messages`, `push_subs`.
Physical names come from `TABLE_<NAME>` (set by the template) and default to `frost-<name>`.
`db` returns plain dicts: floats come back as `float`, whole numbers as `int`, string sets as sorted lists.
`date` is a DynamoDB reserved word: `db.query` and `db.increment` handle it; in your own update expressions use
`ExpressionAttributeNames`.

## Tests and local runs

```python
# conftest.py
import pytest
from frostkit import local


@pytest.fixture
def aws(monkeypatch):
    monkeypatch.setenv("FROST_FAKES", "farmers,forecast")  # whichever neighbours you need faked
    with local.start() as env:  # moto DynamoDB + S3, all 8 tables, bucket env.bucket
        yield env
```

`local.start()` sets fake credentials, `BUCKET=frost-alert-local-data`, `PIPELINE_MODE=inline`, `VOICE_MODE=off`,
`MODEL_SOURCE=local`, `AREA_ADJUST=off` (override any: `local.start(VOICE_MODE="polly")`; moto also mocks Polly),
and restores the environment on exit. `FROST_NOW=2026-12-18T16:30:00+05:30` pins `clock.now()`.
Run: `.venv/bin/pytest <your tests folder> -q` and `.venv/bin/ruff check <your folder>` from the repo root.

## Interface decisions (binding)

**Step events.** Every step function receives a flat JSON object with `op` plus the fields below, and returns
the contract sample's shape. Python exceptions fail the step; raise `RetryableError` for anything worth retrying.

| op (function) | Event | Returns |
| --- | --- | --- |
| `plan` (forecast-steps) | the execution input + `op`: `{"op", "mode", "trigger", "date"?, "runId"?}`. Live: fill `date = clock.night_date()` and `runId = ids.run_id(date)`. Call `runs.create(date, runId, mode, trigger, cells_total=len(cells))` (idempotent: the API may have created it) | `step.loadareas.output.json` |
| `closeNight` (forecast-steps) | `{"op", "date"?, "mode"?, "runId"?}`. With `date` (the pipeline: the run's evening) close the night before it, `clock.add_days(date, -1)`. Without `date` (07:30 schedule sends only `{"op": "closeNight"}`) close `clock.night_date()`, i.e. last night | `{"closedDate", "reports": {"yes", "no", "unsure"}, "areaAdjust"}` |
| `scoreCell` (forecast-steps) | `{"op", "runId", "date", "mode", "cellId", "cell": {cellId, lat, lon, towns, farmers}}`; then `runs.add_progress(date, runId, cellsScored=1)` | `step.scorearea.output.json`: `{runId, date, mode, risk}` |
| `pickAction` (advisory-steps) | the `scoreCell` output + `op` | `step.pickaction.output.json`; `runs.add_progress(..., alertsWritten=n)`, and `cellsDone=1` when `messagesToSpeak` is empty |
| `voiceNote` (advisory-steps) | the `pickAction` output + `op` | `step.voicenote.output.json`; `runs.add_progress(..., cellsDone=1)` |
| `retrainField` (field-retrain) | `{"op": "retrainField", "testMonth"?: "YYYY-MM", "force"?}` from the monthly schedule (no `testMonth`: last month). Idempotent: a month already judged is returned as recorded | the month's record: `{testMonth, decision: "promote" \| "keep", reason, trainNights, testNights, brier, versionBefore, versionAfter, modelKey, …}`; writes `s3://$BUCKET/field/` only |
| `fetchTruth` (forecast-steps) | `{"op": "fetchTruth", "date"?}` from the 09:30 and 11:00 IST schedules (no `date`: last night) | `truth.fetch_truth` summary; writes `observed*` (C3) on station-area Risks |

The state machine (`statemachine/nightly.asl.json`) skips `voiceNote` when `messagesToSpeak` is empty, turns a
failed area into `{"cellId", "failed": true}`, and itself sets the run's `status` (`DONE`/`FAILED`), `finishedAt`
(IST) and `cellsFailed`. A failed `closeNight` does not stop the evening run. Lambda tasks retry throttling 5 times
and `RetryableError` / Lambda service errors 3 times, with backoff.

**Runs.** `POST /v1/replay` (frostapi): refuse if `runs.active(date)` (so a refused request does not use up the
minute), then `limits.allow("replay", 60)`, then
`run_id = ids.run_id(date)`, `runs.create(date, run_id, "replay", "button")`, `StartExecution` with
`name=run_id` and input `{"mode": "replay", "date", "runId", "trigger": "button"}`, then
`runs.create(..., execution_arn=...)`. The 16:30 schedule sends `{"mode": "live", "trigger": "schedule"}`.
`PIPELINE_MODE=inline` (local) runs the same step handlers in the same order and calls `runs.finish` with
`cells_failed` (areas whose step raised), as the state machine does.

**Errors.** `{"error": {"code", "message"}}`; a 429 adds `"retryAfterSec"` inside `error` and a `Retry-After` header.

**Static season cards** (`/data/cards/...`, written by `scripts/export_static.py`): the `tonight.response.json`
shape with `status: "ready"`, `mode: "replay"`, `audioUrl: "/audio/v1/hi/..."` (or null), `report: null`, `run: null`.
The export copies each clip from S3 by the Alert's `audioKey` (advisory owns the key scheme) and serves it at
`/<audioKey>`.

**Scripts expect** (BUILD_PLAN 3.5 plus): `python -m farmers.seed --per-cell N` (argparse on `sys.argv`),
`advisory.api.pregenerate(use_bedrock) -> dict of counts`, `farmers.api.get_farmer(farmer_id, on_date=None)`,
`forecast.api.season(town, winter)` carrying `availableTowns` and `availableWinters`, and an Alert carrying `audioKey`.

**Lambda environment** (template.yaml): `TABLE_*`, `BUCKET`, `STATE_MACHINE_ARN`, `PIPELINE_MODE=sfn`, `MODEL_SOURCE=s3`,
`VOICE_MODE=polly`, `VOICE_ID=Kajal`, `VOICE_ENGINE=neural`, `AREA_ADJUST` (parameter), `BEDROCK_WORDING=off`, `MODEL_ID`,
`GIT_SHA`, `APP_URL` (the live link), `TRUTH_SOURCE=ogimet`, `VOLUNTEER_CODES` (deploy-time secret, may be empty).
