"""The samples in contracts/: fixtures for tests, answers for the fakes, and the demo settings."""

from __future__ import annotations

import copy
import json
from functools import cache

from frostkit import paths


@cache
def _read(name: str) -> dict:
    path = paths.contracts_dir() / f"{name.removesuffix('.json')}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def load(name: str) -> dict:
    """A fresh copy of `contracts/<name>.json` without its `_note` keys, e.g. `load("risk.response")`."""
    return copy.deepcopy(_read(name))


def demo() -> dict:
    """contracts/demo.json: hero date, replay dates, season town and winter, demo farmers, liveSince."""
    return load("demo")
