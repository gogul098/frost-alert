"""POST /v1/replay and GET /v1/runs: Step Functions start, one start a minute, one run per night at a time."""

import json

import pytest

from frostkit import aws, contracts, runs

HERO = "2023-01-16"


def test_replay_starts_an_execution_named_after_the_run(api, shape):
    response = api.post("/v1/replay", {"date": HERO})
    assert response.status == 202 and response.cache == "no-store"
    shape(response.body, contracts.load("replay.response"))
    run = response.body
    assert (run["date"], run["mode"], run["trigger"], run["status"]) == (HERO, "replay", "button", "RUNNING")

    execution = aws.client("stepfunctions").describe_execution(executionArn=run["executionArn"])
    assert execution["name"] == run["runId"]
    assert json.loads(execution["input"]) == {
        "mode": "replay",
        "date": HERO,
        "runId": run["runId"],
        "trigger": "button",
    }
    assert runs.get(HERO, run["runId"])["executionArn"] == run["executionArn"]


def test_runs_by_id_and_latest_for_a_night(api, shape):
    run_id = api.post("/v1/replay", {"date": HERO}).body["runId"]
    runs.add_progress(HERO, run_id, cellsScored=2, cellsDone=1, alertsWritten=8)
    by_id = api.get("/v1/runs", runId=run_id)
    assert by_id.status == 200 and by_id.cache == "no-store"
    shape(by_id.body, contracts.load("run.response"))
    assert (by_id.body["cellsScored"], by_id.body["cellsDone"], by_id.body["alertsWritten"]) == (2, 1, 8)
    assert api.get("/v1/runs", date=HERO).body == by_id.body


def test_runs_show_only_contract_fields(api):
    run_id = api.post("/v1/replay", {"date": HERO}).body["runId"]
    runs.finish(HERO, run_id, runs.FAILED, error="KeyError: 'secret internals'")
    body = api.get("/v1/runs", runId=run_id).body
    assert body["status"] == "FAILED" and "error" not in body


@pytest.mark.parametrize(
    ("query", "status"),
    [
        ({"date": HERO}, 404),
        ({}, 400),
        ({"runId": "r_x"}, 400),
        ({"runId": "r_20230116_181502_9f3a", "date": "2023-01-17"}, 400),
    ],
)
def test_runs_refusals(api, query, status):
    assert api.get("/v1/runs", **query).status == status


def test_a_night_already_running_is_refused_with_retry_after(api):
    api.post("/v1/replay", {"date": HERO})
    response = api.post("/v1/replay", {"date": HERO})
    assert response.status == 429
    error = response.body["error"]
    assert error["code"] == "RATE_LIMITED" and error["retryAfterSec"] == 300
    assert response.headers["retry-after"] == "300"


def test_one_start_a_minute_for_everyone(api, at):
    assert api.post("/v1/replay", {"date": HERO}).status == 202
    runs.finish(HERO, api.get("/v1/runs", date=HERO).body["runId"])  # done at once: only the minute holds the next
    at("2026-12-19T09:00:20+05:30")
    other = api.post("/v1/replay", {"date": "2023-01-17"})
    assert other.status == 429 and other.body["error"]["retryAfterSec"] == 40
    at("2026-12-19T09:01:01+05:30")
    assert api.post("/v1/replay", {"date": "2023-01-17"}).status == 202


def test_a_stuck_run_stops_blocking_after_five_minutes(api, at):
    api.post("/v1/replay", {"date": HERO})
    at("2026-12-19T09:05:01+05:30")
    assert api.post("/v1/replay", {"date": HERO}).status == 202


def test_a_refused_start_does_not_use_up_the_minute(api):
    """The running check comes before the limit, so asking for a busy night costs nobody a start."""
    api.post("/v1/replay", {"date": HERO})
    runs.finish(HERO, api.get("/v1/runs", date=HERO).body["runId"])
    assert api.post("/v1/replay", {"date": HERO}).status == 429  # the minute since the first start
    assert api.post("/v1/replay", {"date": "2023-01-17"}).status == 429


@pytest.mark.parametrize(
    "date", ["2026-12-18", "2021-06-01", "16-01-2023", None], ids=["live night", "not archived", "bad date", "missing"]
)
def test_replay_refuses_nights_it_cannot_run(api, date):
    response = api.post("/v1/replay", {"date": date})
    assert response.status == 400 and response.body["error"]["code"] == "BAD_REQUEST"


def test_replay_accepts_any_square_of_a_winter_strip(api):
    """Not one of the four 50-area replay nights: a season night of the Hisar strip."""
    assert api.post("/v1/replay", {"date": "2022-12-01"}).status == 202
