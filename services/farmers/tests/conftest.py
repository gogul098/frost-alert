import pytest

from frostkit import contracts, local

NOW = "2026-12-18T16:30:00+05:30"


@pytest.fixture
def aws(monkeypatch):
    """In-memory tables; forecast and advisory answer from contracts/; the clock reads 18 Dec 2026, 16:30 IST."""
    monkeypatch.setenv("FROST_FAKES", "forecast,advisory")
    monkeypatch.setenv("FROST_NOW", NOW)
    with local.start() as env:
        yield env


@pytest.fixture
def signup():
    """A fresh copy of contracts/farmers.create.request.json."""
    return contracts.load("farmers.create.request")
