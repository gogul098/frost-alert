"""Fixtures for the frost-api tests: in-memory AWS, a pinned clock, and a client that sends the handler
the same payload 2.0 events API Gateway sends."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass

import pytest

from frostapi import local as local_api
from frostkit import aws, contracts, local

# The morning after the first live night: "tonight" is the night of 18 Dec; 2023 nights are archived.
MORNING = "2026-12-19T09:00:00+05:30"
STATE_MACHINE_ARN = "arn:aws:states:ap-southeast-2:123456789012:stateMachine:frost-nightly"
NEIGHBOURS_FAKED = "advisory"  # farmers and forecast are real; advisory answers from contracts/


@dataclass
class Response:
    status: int
    headers: dict
    body: dict

    @property
    def cache(self) -> str:
        return self.headers["cache-control"]


class Client:
    def request(self, method: str, path: str, query: dict | None = None, body=None) -> Response:
        raw = local_api.call(local_api.http_event(method, path, query, body))
        return Response(raw["statusCode"], raw["headers"], json.loads(raw["body"]))

    def get(self, path: str, **query: str) -> Response:
        return self.request("GET", path, query)

    def post(self, path: str, body) -> Response:
        return self.request("POST", path, body=body)


def assert_shape(actual, sample, where: str = "body") -> None:
    """`actual` has every field of the contract sample, with the same JSON type (null allowed either way)."""
    if isinstance(sample, dict):
        assert isinstance(actual, dict), f"{where} should be an object"
        missing = sorted(set(sample) - set(actual))
        assert not missing, f"{where} lacks {missing}"
        for key, value in sample.items():
            if value is not None and actual[key] is not None:
                assert_shape(actual[key], value, f"{where}.{key}")
    elif isinstance(sample, list):
        assert isinstance(actual, list), f"{where} should be a list"
        if sample and actual:
            assert_shape(actual[0], sample[0], f"{where}[0]")
    elif isinstance(sample, bool):
        assert isinstance(actual, bool), f"{where} should be true or false"
    elif isinstance(sample, int | float):
        assert isinstance(actual, int | float) and not isinstance(actual, bool), f"{where} should be a number"
    else:
        assert isinstance(actual, type(sample)), f"{where} should be {type(sample).__name__}"


def join_pipeline_threads() -> None:
    """Inline runs must end while the mock is up, so nothing they do can reach a real account."""
    for thread in threading.enumerate():
        if thread.name.startswith("pipeline-"):
            thread.join(timeout=120)


@pytest.fixture
def shape():
    return assert_shape


@pytest.fixture
def at(monkeypatch):
    """Pin frostkit.clock.now(): at("2026-12-18T16:30:00+05:30")."""

    def pin(timestamp: str) -> None:
        monkeypatch.setenv("FROST_NOW", timestamp)

    return pin


@pytest.fixture
def api(monkeypatch, at):
    """Real farmers and forecast, faked advisory; a run starts a (mocked) Step Functions execution."""
    monkeypatch.setenv("FROST_FAKES", NEIGHBOURS_FAKED)
    at(MORNING)
    with local.start(PIPELINE_MODE="sfn", STATE_MACHINE_ARN=STATE_MACHINE_ARN):
        aws.client("stepfunctions").create_state_machine(
            name="frost-nightly",
            definition=json.dumps({"StartAt": "Steps", "States": {"Steps": {"Type": "Pass", "End": True}}}),
            roleArn="arn:aws:iam::123456789012:role/frost-nightly-role",
        )
        yield Client()
        join_pipeline_threads()


@pytest.fixture
def farmer(api) -> dict:
    """A low-lying potato farmer signed up through the API in Hisar, the season town (archived every night)."""
    signup = {**contracts.load("farmers.create.request"), "village": "Hisar", "lat": 29.153, "lon": 75.724}
    response = api.post("/v1/signup", signup)
    assert response.status == 201, response.body
    return response.body


@pytest.fixture
def real_stack(monkeypatch, at):
    """Every package real, the pipeline inline, the demo farmers seeded: the stack `python -m frostapi.local` runs."""
    monkeypatch.delenv("FROST_FAKES", raising=False)
    at(MORNING)
    with local.start(PIPELINE_MODE="inline", VOICE_MODE="off"):
        assert local_api.seed_demo_farmers() is not None
        yield Client()
        join_pipeline_threads()
