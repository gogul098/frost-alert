import pytest

from frostkit import local


@pytest.fixture
def aws():
    with local.start() as env:
        yield env


@pytest.fixture
def at(monkeypatch):
    """Pin frostkit.clock.now(): at("2026-12-18T16:30:00+05:30")."""

    def pin(timestamp: str) -> None:
        monkeypatch.setenv("FROST_NOW", timestamp)

    return pin
