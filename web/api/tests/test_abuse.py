"""What a stranger on the public API cannot do: flood sign-ups, guess volunteer codes, add answers to closed
live nights, or start replays that compete with the 16:30 run for the account's 10 Lambda executions."""

import json

import pytest

import forecast.api
from frostapi import local as local_api
from frostapi import routes_farmer, routes_runs
from frostkit import contracts, runs

HERO = "2023-01-16"


def call(method: str, path: str, body, ip: str) -> tuple[int, dict]:
    event = local_api.http_event(method, path, body=body)
    event["requestContext"]["http"]["sourceIp"] = ip
    raw = local_api.call(event)
    return raw["statusCode"], json.loads(raw["body"])


def signup_body(**extra) -> dict:
    return {**contracts.load("farmers.create.request"), "village": "Hisar", "lat": 29.153, "lon": 75.724, **extra}


# ---------------------------------------------------------------- sign-ups
def test_signups_are_capped_per_address(api):
    for _ in range(routes_farmer.SIGNUPS_PER_ADDRESS):
        assert call("POST", "/v1/signup", signup_body(), "198.51.100.1")[0] == 201
    status, body = call("POST", "/v1/signup", signup_body(), "198.51.100.1")
    assert status == 429 and body["error"]["code"] == "RATE_LIMITED" and body["error"]["retryAfterSec"] > 0
    assert call("POST", "/v1/signup", signup_body(), "198.51.100.2")[0] == 201  # someone else is not held up


def test_signups_are_capped_for_everyone_per_day(api, monkeypatch):
    monkeypatch.setattr(routes_farmer, "SIGNUPS_PER_DAY", 3)
    for n in range(3):
        assert call("POST", "/v1/signup", signup_body(), f"198.51.100.{n}")[0] == 201
    assert call("POST", "/v1/signup", signup_body(), "198.51.100.9")[0] == 429


@pytest.mark.parametrize(
    "extra",
    [{"name": "Ram\u202eesh"}, {"village": "Hisar\n<b>x</b>"}, {"name": "\ud800"}, {"lat": 10**400}],
    ids=["direction override", "control character", "lone surrogate", "integer too big for a float"],
)
def test_signup_refuses_hidden_characters_and_huge_numbers_with_a_400(api, extra):
    status, body = call("POST", "/v1/signup", signup_body(**extra), "198.51.100.1")
    assert status == 400 and body["error"]["code"] == "BAD_REQUEST"


def test_signup_keeps_hindi_names_with_joiners(api):
    status, body = call("POST", "/v1/signup", signup_body(name="रा\u200dम", village="नूरमहल"), "198.51.100.1")
    assert status == 201 and body["name"] == "रा\u200dम" and body["village"] == "नूरमहल"


# ---------------------------------------------------------------- morning answers
def test_volunteer_codes_cannot_be_guessed_from_one_address(api, farmer, monkeypatch):
    monkeypatch.setenv("VOLUNTEER_CODES", "RIVER-7")
    report = {"farmerId": farmer["farmerId"], "date": HERO, "frostSeen": "yes"}
    for n in range(20):
        status, body = call("POST", "/v1/frost-report", {**report, "volunteerCode": f"GUESS-{n}"}, "203.0.113.5")
        assert status == 201 and body["source"] == "visitor"
    status, body = call("POST", "/v1/frost-report", {**report, "volunteerCode": "RIVER-7"}, "203.0.113.5")
    assert status == 201 and body["source"] == "visitor"  # not even looked at: no answer to learn from
    status, body = call("POST", "/v1/frost-report", {**report, "volunteerCode": "RIVER-7"}, "203.0.113.6")
    assert body["source"] == "volunteer"


def test_answers_without_a_code_never_use_up_tries(api, farmer, monkeypatch):
    monkeypatch.setenv("VOLUNTEER_CODES", "RIVER-7")
    report = {"farmerId": farmer["farmerId"], "date": HERO, "frostSeen": "yes"}
    for _ in range(25):
        assert call("POST", "/v1/frost-report", report, "203.0.113.5")[1]["source"] == "visitor"
    assert call("POST", "/v1/frost-report", {**report, "volunteerCode": "RIVER-7"}, "203.0.113.5")[1]["source"] == (
        "volunteer"
    )


def test_a_live_night_takes_answers_for_two_mornings_only(api, farmer, at):
    at("2026-12-22T08:00:00+05:30")
    for night, status in (("2026-12-18", 400), ("2026-12-19", 400), ("2026-12-20", 201), ("2026-12-21", 201)):
        answer = {"farmerId": farmer["farmerId"], "date": night, "frostSeen": "no"}
        assert call("POST", "/v1/frost-report", answer, "203.0.113.5")[0] == status, night


def test_no_answers_for_nights_before_the_live_period(api, farmer):
    """17 Dec 2026 is neither archived nor live: it never had a call to answer."""
    answer = {"farmerId": farmer["farmerId"], "date": "2026-12-17", "frostSeen": "yes"}
    status, body = call("POST", "/v1/frost-report", answer, "203.0.113.5")
    assert status == 400 and "closed" in body["error"]["message"]


def test_archived_nights_still_take_answers_whatever_their_age(api, farmer):
    answer = {"farmerId": farmer["farmerId"], "date": "2022-12-01", "frostSeen": "yes"}
    status, body = call("POST", "/v1/frost-report", answer, "203.0.113.5")
    assert status == 201 and body["source"] == "visitor"


# ---------------------------------------------------------------- replays
def test_one_replay_at_a_time_whatever_the_night(api, at):
    assert api.post("/v1/replay", {"date": HERO}).status == 202
    at("2026-12-19T09:01:30+05:30")
    other = api.post("/v1/replay", {"date": "2023-01-17"})
    assert other.status == 429 and other.body["error"]["retryAfterSec"] == 210
    runs.finish(HERO, api.get("/v1/runs", date=HERO).body["runId"])
    assert api.post("/v1/replay", {"date": "2023-01-17"}).status == 202


def test_replays_pause_around_the_evening_run(api, at):
    at("2026-12-19T16:20:00+05:30")
    response = api.post("/v1/replay", {"date": HERO})
    assert response.status == 429 and response.body["error"]["retryAfterSec"] == 40 * 60
    at("2026-12-19T17:00:00+05:30")
    assert api.post("/v1/replay", {"date": HERO}).status == 202


def test_no_replay_while_a_live_run_is_in_progress(api, at):
    runs.create("2026-12-19", "r_20261219_090000_abcd", "live", "manual")
    response = api.post("/v1/replay", {"date": HERO})
    assert response.status == 429 and response.body["error"]["retryAfterSec"] == 60
    at("2026-12-19T09:30:00+05:30")  # a live run still RUNNING after 30 minutes is stuck and stops blocking
    assert api.post("/v1/replay", {"date": HERO}).status == 202


def test_a_live_period_night_is_never_replayed_even_if_an_archive_covers_it(api, monkeypatch):
    monkeypatch.setattr(forecast.api, "is_archived", lambda date: True)
    response = api.post("/v1/replay", {"date": "2026-12-18"})
    assert response.status == 400 and "live period" in response.body["error"]["message"]


def _replay_and_finish(night: str, ip: str) -> int:
    status, body = call("POST", "/v1/replay", {"date": night}, ip)
    if status == 202:
        runs.finish(night, body["runId"])
    return status


def test_replays_are_capped_per_address(api, at, monkeypatch):
    monkeypatch.setattr(routes_runs, "REPLAYS_PER_ADDRESS", 2)
    for minute, (ip, status) in enumerate([("198.51.100.1", 202), ("198.51.100.1", 202), ("198.51.100.1", 429),
                                           ("198.51.100.2", 202)]):
        at(f"2026-12-19T09:{minute * 2:02d}:00+05:30")
        assert _replay_and_finish(HERO, ip) == status, (minute, ip)


def test_replays_are_capped_for_everyone_per_day(api, at, monkeypatch):
    monkeypatch.setattr(routes_runs, "REPLAYS_PER_DAY", 2)
    for minute, status in enumerate([202, 202, 429]):
        at(f"2026-12-19T09:{minute * 2:02d}:00+05:30")
        assert _replay_and_finish(HERO, f"198.51.100.{minute}") == status, minute
