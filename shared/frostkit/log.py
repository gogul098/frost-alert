"""One JSON line per meaningful event, printed to stdout (CloudWatch Logs in Lambda)."""

from __future__ import annotations

import json
import sys

from frostkit import clock


def event(name: str, **fields: object) -> None:
    """`event("alerts_written", cell="29.00_75.50", n=6)` -> {"event": "alerts_written", "at": ..., ...}."""
    line = {"event": name, "at": clock.iso(), **fields}
    print(json.dumps(line, default=str, ensure_ascii=False), file=sys.stdout, flush=True)


def error(name: str, exc: BaseException, **fields: object) -> None:
    """An event carrying the exception's type and message (never a stack trace in a reply)."""
    event(name, level="error", errorType=type(exc).__name__, errorMessage=str(exc), **fields)
