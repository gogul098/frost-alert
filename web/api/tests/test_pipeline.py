"""pipeline.start and the inline run: same steps, same order, same failure rules as the state machine."""

import threading

import pytest

from frostapi import pipeline
from frostkit import contracts, local, runs

NIGHT = "2023-01-16"


class FakeSteps:
    """Both step functions; answers from the contract samples and records every event."""

    def __init__(self, cells=("29.00_75.50", "31.00_75.50"), speak=("31.00_75.50",), fail=None):
        self.cells, self.speak, self.fail, self.events = cells, set(speak), fail or {}, []

    def forecast(self, event):
        return self._answer(event)

    def advisory(self, event):
        return self._answer(event)

    def _answer(self, event):
        self.events.append(event)
        op = event["op"]
        failing = self.fail.get(op)
        if failing is True or (failing is not None and failing == event.get("cellId")):
            raise RuntimeError(f"{op} failed")
        if op == "plan":
            cells = [{**contracts.load("step.loadareas.output")["cells"][0], "cellId": c} for c in self.cells]
            return {**{k: event[k] for k in ("runId", "date", "mode", "trigger")}, "cells": cells,
                    "cellsTotal": len(cells)}  # fmt: skip
        if op == "closeNight":
            return {"closedDate": "2023-01-15", "reports": {"yes": 0, "no": 0, "unsure": 0}, "areaAdjust": "off"}
        if op == "scoreCell":
            risk = {**contracts.load("risk.response"), "cellId": event["cellId"]}
            return {"runId": event["runId"], "date": event["date"], "mode": event["mode"], "risk": risk}
        if op == "pickAction":
            picked = {**contracts.load("step.pickaction.output"), "cellId": event["risk"]["cellId"]}
            if event["risk"]["cellId"] not in self.speak:
                picked["messagesToSpeak"] = []
            return picked
        return contracts.load("step.voicenote.output")

    @property
    def steps(self):
        return pipeline.Steps(forecast=self.forecast, advisory=self.advisory)

    def ops(self):
        return [(e["op"], e.get("cellId")) for e in self.events]


@pytest.fixture
def aws(at):
    at("2026-12-19T09:00:00+05:30")
    with local.start() as env:
        yield env


def execution(run_id="r_20230116_090000_abcd"):
    runs.create(NIGHT, run_id, "replay", "button")
    return {"mode": "replay", "date": NIGHT, "runId": run_id, "trigger": "button"}


def test_inline_run_calls_the_steps_in_state_machine_order(aws):
    fake = FakeSteps()
    run = execution()
    pipeline.run_inline(run, fake.steps)
    assert fake.ops() == [
        ("plan", None), ("closeNight", None),
        ("scoreCell", "29.00_75.50"), ("pickAction", None),
        ("scoreCell", "31.00_75.50"), ("pickAction", None), ("voiceNote", "31.00_75.50"),
    ]  # fmt: skip
    plan, close, score = fake.events[0], fake.events[1], fake.events[2]
    assert plan == {"op": "plan", **run}
    assert close == {"op": "closeNight", "date": NIGHT, "mode": "replay", "runId": run["runId"]}
    assert (
        set(score) == {"op", "runId", "date", "mode", "cellId", "cell"} and score["cell"]["cellId"] == score["cellId"]
    )
    assert fake.events[3]["risk"]["cellId"] == "29.00_75.50", "pickAction gets the scoreCell output"
    assert runs.get(NIGHT, run["runId"])["status"] == "DONE"


def test_a_failed_area_or_close_night_does_not_fail_the_run(aws):
    fake = FakeSteps(fail={"scoreCell": "29.00_75.50", "closeNight": True})
    run = execution()
    pipeline.run_inline(run, fake.steps)
    assert ("scoreCell", "31.00_75.50") in fake.ops()
    assert runs.get(NIGHT, run["runId"])["status"] == "DONE"


def test_a_failed_plan_fails_the_run(aws):
    run = execution()
    pipeline.run_inline(run, FakeSteps(fail={"plan": True}).steps)
    stored = runs.get(NIGHT, run["runId"])
    assert (stored["status"], stored["error"]) == ("FAILED", "RuntimeError")


def test_start_inline_runs_in_a_background_thread(aws, monkeypatch):
    fake = FakeSteps()
    monkeypatch.setattr(pipeline, "package_steps", lambda: fake.steps)
    run = pipeline.start(NIGHT, mode="replay", trigger="button")
    assert run["status"] == "RUNNING" and run["runId"].startswith("r_20230116_")
    for thread in [t for t in threading.enumerate() if t.name == f"pipeline-{run['runId']}"]:
        thread.join(timeout=30)
    assert runs.get(NIGHT, run["runId"])["status"] == "DONE"


def test_inline_is_refused_inside_lambda(aws, monkeypatch):
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "frost-api")
    with pytest.raises(RuntimeError, match="laptop"):
        pipeline.start(NIGHT, mode="replay", trigger="button")


def test_unknown_pipeline_mode(aws, monkeypatch):
    monkeypatch.setenv("PIPELINE_MODE", "lambda")
    with pytest.raises(RuntimeError, match="PIPELINE_MODE"):
        pipeline.start(NIGHT, mode="replay", trigger="button")


def test_a_failed_start_execution_marks_the_run_failed(at):
    at("2026-12-19T09:00:00+05:30")
    missing = "arn:aws:states:ap-southeast-2:123456789012:stateMachine:not-there"
    with local.start(PIPELINE_MODE="sfn", STATE_MACHINE_ARN=missing):
        with pytest.raises(Exception, match="not-there|does not exist|StateMachineDoesNotExist"):
            pipeline.start(NIGHT, mode="replay", trigger="button")
        (run,) = runs.for_date(NIGHT)
        assert run["status"] == "FAILED"
