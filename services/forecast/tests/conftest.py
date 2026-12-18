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
    from forecast import fieldmodel, sources

    monkeypatch.setenv("MODEL_DIR", str(MODEL))
    monkeypatch.delenv("MODEL_SOURCE", raising=False)
    monkeypatch.delenv("AREA_ADJUST", raising=False)
    monkeypatch.delenv("FIELD_MODEL", raising=False)
    sources.clear_cache()
    fieldmodel.clear_cache()
    yield
    sources.clear_cache()
    fieldmodel.clear_cache()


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


FIELD_COLD = "30.75_75.75"
FIELD_OTHERS = ["31.25_75.50", "31.50_74.75", "30.25_76.25", "29.00_75.50", "30.00_74.50"]


@pytest.fixture
def simulate():
    """SIMULATED area-night rows for the field-frost model, 1 Dec 2026 on: six areas, one of them
    (`FIELD_COLD`) with `planted` logit units more frost than the station model expects."""
    import math
    import random
    from datetime import date, timedelta

    def make(seed: int = 7, nights: int = 90, planted: float = 1.5) -> list[dict]:
        rng, sd, rows = random.Random(seed), 1.5, []
        for n in range(nights):
            day = (date(2026, 12, 1) + timedelta(days=n)).isoformat()
            regional = rng.gauss(-1.0, 1.2)
            for cell in [FIELD_COLD, *FIELD_OTHERS]:
                margin = regional + rng.gauss(0, 0.4)
                cloud, wind = rng.uniform(0, 100), rng.uniform(0, 15)
                true_logit = -0.5 + 1.4 * margin - 1.5 * cloud / 100 + (planted if cell == FIELD_COLD else 0.0)
                rows.append({
                    "cellId": cell, "date": day, "frost": int(rng.random() < 1 / (1 + math.exp(-true_logit))),
                    "tminModelC": 4.0 - margin * sd, "sdC": sd, "cloud": cloud, "wind": wind, "lowShare": 0.0,
                    "frostProbModel": 0.5 * (1 + math.erf(margin / math.sqrt(2))),
                })
        return rows
    return make
