"""Identifiers and composite keys shared by several packages."""

from __future__ import annotations

import secrets
import string
from datetime import datetime

from frostkit import clock

_ID_ALPHABET = string.ascii_lowercase + string.digits


# scripts/e2e.py signs up with an ID like this; such farmers and their reports are never shown or counted
# in public totals (forecast.store) and scripts/demo_reset.sh deletes them.
E2E_FARMER_PREFIX = "f_e2e_"


def farmer_id() -> str:
    """`f_` + 12 random lowercase letters and digits."""
    return "f_" + _random(12)


def e2e_farmer_id() -> str:
    """`f_e2e_` + 12 random lowercase letters and digits: the end-to-end check's own farmer."""
    return E2E_FARMER_PREFIX + _random(12)


def is_e2e_farmer(farmer_id: object) -> bool:
    return isinstance(farmer_id, str) and farmer_id.startswith(E2E_FARMER_PREFIX)


def _random(length: int) -> str:
    return "".join(secrets.choice(_ID_ALPHABET) for _ in range(length))


def run_id(night: str, at: datetime | None = None) -> str:
    """`r_<yyyymmdd>_<hhmmss>_<4 hex>`: the night's date, then the IST time the run started.

    Also the Step Functions execution name, so it must stay within [A-Za-z0-9_-].
    """
    started = (at or clock.now()).astimezone(clock.IST)
    return f"r_{clock.parse_date(night):%Y%m%d}_{started:%H%M%S}_{secrets.token_hex(2)}"


def cell_date(cell_id: str, date: str) -> str:
    """Partition key of `frost-reports`: `<cellId>#<date>`."""
    return f"{cell_id}#{date}"


def report_id(cell_id: str, date: str, farmer_id: str) -> str:
    """`<cellId>#<date>#<farmerId>`: one report per farmer per night."""
    return f"{cell_id}#{date}#{farmer_id}"
