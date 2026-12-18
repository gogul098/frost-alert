"""Starting a nightly pipeline run.

`PIPELINE_MODE=sfn` (AWS): create the run record, then `StartExecution` on `STATE_MACHINE_ARN` with the run
ID as the execution name, so a double start of the same run is impossible and the console shows the ID.

`PIPELINE_MODE=inline` (laptop only): the same step handlers, called in the order the state machine calls
them, in one background thread, so the app can watch the run's progress exactly as it does on AWS. Areas
run one after another (the state machine runs up to 3 at once); a failed area is logged and skipped, a
failed plan fails the run, and a failed closeNight does not stop it, as in statemachine/nightly.asl.json.
"""

from __future__ import annotations

import importlib
import json
import os
import threading
from collections.abc import Callable
from typing import NamedTuple

from frostkit import aws, ids, log, runs

Step = Callable[[dict], dict]

# The local server and the inline pipeline take turns on moto's in-memory tables, one request or one
# step at a time, as separate Lambda executions would.
LOCAL_LOCK = threading.RLock()


class Steps(NamedTuple):
    """The two step functions of the state machine: frost-forecast-steps and frost-advisory-steps."""

    forecast: Step
    advisory: Step


def start(night: str, mode: str, trigger: str) -> dict:
    """Start a run for `night` and return its record (status RUNNING)."""
    run_id = ids.run_id(night)
    execution = {"mode": mode, "date": night, "runId": run_id, "trigger": trigger}
    how = os.environ.get("PIPELINE_MODE", "sfn")
    if how == "sfn":
        run = _start_execution(execution)
    elif how == "inline":
        run = _start_inline(execution)
    else:
        raise RuntimeError(f"PIPELINE_MODE must be 'sfn' or 'inline', not {how!r}")
    log.event("run_started", runId=run_id, date=night, mode=mode, trigger=trigger, pipeline=how)
    return run


def _start_execution(execution: dict) -> dict:
    night, run_id = execution["date"], execution["runId"]
    state_machine = os.environ.get("STATE_MACHINE_ARN")
    if not state_machine:
        raise RuntimeError("STATE_MACHINE_ARN is not set")
    runs.create(night, run_id, execution["mode"], execution["trigger"])  # exists before anyone polls it
    try:
        started = aws.client("stepfunctions").start_execution(
            stateMachineArn=state_machine, name=run_id, input=json.dumps(execution)
        )
    except Exception:
        runs.finish(night, run_id, runs.FAILED, error="the pipeline did not start")
        raise
    return runs.create(night, run_id, execution["mode"], execution["trigger"], execution_arn=started["executionArn"])


def _start_inline(execution: dict) -> dict:
    if os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
        raise RuntimeError("PIPELINE_MODE=inline is for a laptop; a Lambda function starts the state machine")
    run = runs.create(execution["date"], execution["runId"], execution["mode"], execution["trigger"])
    thread = threading.Thread(target=run_inline, args=(execution,), name=f"pipeline-{execution['runId']}", daemon=True)
    thread.start()
    return run


def package_steps() -> Steps:
    """The real step handlers (`forecast.steps.handler`, `advisory.steps.handler`)."""
    forecast = importlib.import_module("forecast.steps").handler
    advisory = importlib.import_module("advisory.steps").handler
    return Steps(forecast=lambda event: forecast(event, None), advisory=lambda event: advisory(event, None))


def run_inline(execution: dict, steps: Steps | None = None) -> None:
    """Run the state machine `frost-nightly` in this thread, state by state, and mark the run finished."""
    night, run_id = execution["date"], execution["runId"]
    try:
        steps = steps or package_steps()
        plan = _step(steps.forecast, {"op": "plan", **execution})
        _close_last_night(steps, plan)
        failed = sum(not _each_area(steps, plan, cell) for cell in plan["cells"])
        with LOCAL_LOCK:
            runs.finish(night, run_id, runs.DONE)
        log.event("run_finished", runId=run_id, date=night, status=runs.DONE, cellsFailed=failed, pipeline="inline")
    except Exception as exc:  # the state machine's top-level Catch: the run is marked FAILED
        log.error("run_failed", exc, runId=run_id, date=night, pipeline="inline")
        with LOCAL_LOCK:
            runs.finish(night, run_id, runs.FAILED, error=type(exc).__name__)


def _step(step: Step, event: dict) -> dict:
    with LOCAL_LOCK:
        return step(event)


def _close_last_night(steps: Steps, plan: dict) -> None:
    event = {"op": "closeNight", "date": plan["date"], "mode": plan["mode"], "runId": plan["runId"]}
    try:
        _step(steps.forecast, event)
    except Exception as exc:  # as in the state machine, the evening run goes on
        log.error("close_night_failed", exc, runId=plan["runId"], date=plan["date"])


def _each_area(steps: Steps, plan: dict, cell: dict) -> bool:
    """ScoreArea -> PickAction -> (NeedsVoice?) VoiceNote for one area. False if the area failed."""
    item = {"runId": plan["runId"], "date": plan["date"], "mode": plan["mode"], "cellId": cell["cellId"], "cell": cell}
    try:
        scored = _step(steps.forecast, {"op": "scoreCell", **item})
        picked = _step(steps.advisory, {"op": "pickAction", **scored})
        if picked.get("messagesToSpeak"):
            _step(steps.advisory, {"op": "voiceNote", **picked})
        return True
    except Exception as exc:  # the Map's Catch: one bad area never fails the run
        log.error("area_failed", exc, runId=plan["runId"], cellId=cell["cellId"])
        return False
