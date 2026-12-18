"""The other packages, reached only through their `api.py`, or contract fakes chosen by `FROST_FAKES`.

`FROST_FAKES=farmers,forecast` makes `deps.farmers()` and `deps.forecast()` answer from contracts/
while `deps.advisory()` stays real, so a package runs before its neighbours exist.
"""

from __future__ import annotations

import importlib
import os
from typing import Any

from frostkit.fakes import FAKES


def faked() -> frozenset[str]:
    names = frozenset(n.strip() for n in os.environ.get("FROST_FAKES", "").split(",") if n.strip())
    unknown = names - FAKES.keys()
    if unknown:
        raise ValueError(f"FROST_FAKES has unknown names {sorted(unknown)}; known: {sorted(FAKES)}")
    return names


def _package_api(name: str) -> Any:
    if name in faked():
        return FAKES[name]
    try:
        return importlib.import_module(f"{name}.api")
    except ModuleNotFoundError as exc:
        if exc.name in (name, f"{name}.api"):
            raise ModuleNotFoundError(
                f"package '{name}' is not available; set FROST_FAKES={name} to use its contract fake"
            ) from exc
        raise


def farmers() -> Any:
    """`farmers.api` (or its fake)."""
    return _package_api("farmers")


def forecast() -> Any:
    """`forecast.api` (or its fake)."""
    return _package_api("forecast")


def advisory() -> Any:
    """`advisory.api` (or its fake)."""
    return _package_api("advisory")
