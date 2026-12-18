"""Shared fixtures for the forecast runtime tests: the committed model files, no AWS."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

FORECAST = Path(__file__).resolve().parents[1]
REPO = FORECAST.parents[1]
MODEL = FORECAST / "model"
CONTRACTS = REPO / "contracts"
DATA = Path(__file__).resolve().parent / "data"


def _contract(name: str) -> dict:
    return json.loads((CONTRACTS / name).read_text())


@pytest.fixture
def contract():
    """`contract("risk.response.json")` -> the sample body from contracts/."""
    return _contract


@pytest.fixture(autouse=True)
def _model_files(monkeypatch):
    """Model files from the source tree, read fresh for every test."""
    from forecast import sources

    monkeypatch.setenv("MODEL_DIR", str(MODEL))
    monkeypatch.delenv("MODEL_SOURCE", raising=False)
    monkeypatch.delenv("AREA_ADJUST", raising=False)
    sources.clear_cache()
    yield
    sources.clear_cache()


@pytest.fixture
def aws(monkeypatch):
    """moto DynamoDB and S3 with every table; the farmers package answers from its contract fake."""
    from frostkit import local

    monkeypatch.setenv("FROST_FAKES", "farmers")
    with local.start(MODEL_DIR=str(MODEL)) as env:
        yield env


@pytest.fixture
def at(monkeypatch):
    """`at("2026-12-18T16:30:00+05:30")` pins frostkit.clock."""
    return lambda iso: monkeypatch.setenv("FROST_NOW", iso)


@pytest.fixture
def report():
    """A stored-report body as the API hands it to save_report."""
    def make(farmer_id, cell_id, date, seen, reported_at="2023-01-17T07:12:00+05:30", **extra):
        return {"farmerId": farmer_id, "cellId": cell_id, "date": date, "frostSeen": seen,
                "reportedAt": reported_at, "simulated": False, "lat": 30.9, "lon": 75.85,
                "lowLying": False, "mode": "replay", **extra}
    return make
