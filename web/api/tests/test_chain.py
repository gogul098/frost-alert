"""The demo path end to end on the local stack with every real package (BUILD_PLAN 4.4a "Tests", e2e 3-9):
sign up -> a season night's card built on the spot -> replay the hero night -> poll the run to DONE ->
tonight `ready` from that run -> morning report -> first in /v1/live recentReports."""

import time

import pytest

from frostkit import contracts

for module in ("farmers.api", "forecast.api", "forecast.steps", "advisory.api", "advisory.steps"):
    pytest.importorskip(module, reason=f"{module} is not built yet")

import forecast.api  # noqa: E402 (after the skips)

RUN_TIMEOUT_SEC = 120


def test_the_demo_path(real_stack):
    api, demo = real_stack, contracts.demo()
    town = next(t for t in forecast.api.towns() if t["name"].lower() == demo["seasonTown"])
    signup = {**contracts.load("farmers.create.request"), "village": town["name"], "lat": town["lat"],
              "lon": town["lon"], "lowLying": False}  # fmt: skip

    signed_up = api.post("/v1/signup", signup)
    assert signed_up.status == 201 and signed_up.body["inReplayArea"] is True
    farmer = signed_up.body
    assert farmer["cellId"] == town["cellId"]

    # Any square of the winter strip opens a real card, made on the spot, with the strip's band.
    strip = forecast.api.season(demo["seasonTown"], demo["seasonWinter"])["nights"]
    square = max((n for n in strip if n["date"] != demo["heroDate"]), key=lambda n: n["frostProb"])
    card = api.get("/v1/tonight", farmerId=farmer["farmerId"], date=square["date"]).body
    assert card["status"] == "ready" and card["alert"]["band"] == square["band"]

    # "Run this evening" on the hero night, through the same steps the state machine calls.
    started = api.post("/v1/replay", {"date": demo["heroDate"]})
    assert started.status == 202, started.body
    run_id = started.body["runId"]
    assert api.post("/v1/replay", {"date": demo["heroDate"]}).status == 429
    run = _wait_for(api, run_id)
    assert run["status"] == "DONE" and run["cellsTotal"] > 0 and run["cellsDone"] == run["cellsTotal"]

    tonight = api.get("/v1/tonight", farmerId=farmer["farmerId"], runId=run_id).body
    alert = tonight["alert"]
    assert tonight["status"] == "ready" and alert["runId"] == run_id
    assert alert["numbersChecked"] is True and alert["text"]["hi"]
    assert tonight["truth"] is not None and tonight["run"]["status"] == "DONE"

    # The morning tap lands first on the public score.
    morning = {"farmerId": farmer["farmerId"], "date": demo["heroDate"], "frostSeen": "yes"}
    report = api.post("/v1/frost-report", morning)
    assert report.status == 201 and report.body["weSaid"]["chancePct"] == alert["chancePct"]
    latest = api.get("/v1/live").body["recentReports"][0]
    assert (latest["date"], latest["cellId"], latest["frostSeen"]) == (demo["heroDate"], farmer["cellId"], "yes")


def _wait_for(api, run_id: str) -> dict:
    deadline = time.monotonic() + RUN_TIMEOUT_SEC
    while time.monotonic() < deadline:
        run = api.get("/v1/runs", runId=run_id).body
        if run["status"] != "RUNNING":
            return run
        time.sleep(0.2)
    pytest.fail(f"run {run_id} still RUNNING after {RUN_TIMEOUT_SEC} s")
