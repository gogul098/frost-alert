"""Checks a sign-up before anything is stored.

`clean_signup` returns the fields of a new farmer, normalised, or raises `InvalidFarmer` listing every
problem at once, so the set-up screen can show them together. `InvalidFarmer` is an `ApiError`, so the
public API answers it as 400 `BAD_REQUEST` with no extra code.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from datetime import date
from typing import Any

from farmers.stage import CROPS
from frostkit import errors

TEXT_MAX = 80
LAT_RANGE = (6.0, 38.0)
LON_RANGE = (68.0, 98.0)
LANGUAGES = ("hi", "en")
POSITION_DECIMALS = 4  # about 11 m: plenty for a 25 km forecast area, and no more than needed

_FARMER_ID = re.compile(r"f_[A-Za-z0-9_]{1,40}")
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
# Control characters, direction overrides and lone surrogates: never part of a name or a village, and a
# village can end up as an area's place name on the public score page. (Joiners used in Hindi are allowed.)
_HIDDEN = re.compile("[\x00-\x1f\x7f-\x9f\u200e\u200f\u202a-\u202e\u2066-\u2069\ud800-\udfff]")


class InvalidFarmer(errors.ApiError):
    """A sign-up that cannot be stored. `problems` holds one sentence per bad field."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__(400, "BAD_REQUEST", "; ".join(problems))
        self.problems = problems


def is_farmer_id(value: Any) -> bool:
    return isinstance(value, str) and _FARMER_ID.fullmatch(value) is not None


def clean_signup(data: Any, today: date) -> dict:
    """Validated fields of a new farmer. `today` is the India date; sowing cannot be later."""
    if not isinstance(data, dict):
        raise InvalidFarmer(["the sign-up must be a JSON object"])
    problems: list[str] = []

    def field(name: str, check: Callable[..., Any], *args: Any) -> Any:
        try:
            return check(data.get(name), *args)
        except (TypeError, ValueError) as err:
            problems.append(f"{name} {err}")
            return None

    cleaned = {
        "farmerId": field("farmerId", _optional_farmer_id),
        "name": field("name", _optional_text),
        "village": field("village", _required_text),
        "lat": field("lat", _number_between, *LAT_RANGE),
        "lon": field("lon", _number_between, *LON_RANGE),
        "crop": field("crop", _one_of, CROPS, None),
        "sowingDate": field("sowingDate", _past_date, today),
        "lowLying": field("lowLying", _optional_bool),
        "language": field("language", _one_of, LANGUAGES, "hi"),
    }
    if problems:
        raise InvalidFarmer(problems)
    return cleaned


def _optional_farmer_id(value: Any) -> str | None:
    if value is None:
        return None
    if not is_farmer_id(value):
        raise ValueError("must be f_ followed by up to 40 letters, digits or _")
    return value


def _optional_text(value: Any) -> str | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    return _required_text(value)


def _required_text(value: Any) -> str:
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= TEXT_MAX:
        raise ValueError(f"must be text of 1 to {TEXT_MAX} characters")
    if _HIDDEN.search(value.strip()):
        raise ValueError("must not contain control or text-direction characters")
    return value.strip()


def _number_between(value: Any, low: float, high: float) -> float:
    is_number = isinstance(value, int | float) and not isinstance(value, bool)
    if not is_number or not _finite(value) or not low <= value <= high:
        raise ValueError(f"must be a number from {low:g} to {high:g}")
    return round(float(value), POSITION_DECIMALS)


def _finite(value: float) -> bool:
    try:
        return math.isfinite(value)
    except OverflowError:  # an integer too big for a float
        return False


def _one_of(value: Any, allowed: tuple[str, ...], default: str | None) -> str:
    if value is None and default is not None:
        return default
    if value not in allowed:
        raise ValueError(f"must be one of: {', '.join(allowed)}")
    return value


def _past_date(value: Any, today: date) -> str:
    if not isinstance(value, str) or not _ISO_DATE.fullmatch(value):
        raise ValueError("must be a date written YYYY-MM-DD")
    try:
        day = date.fromisoformat(value)
    except ValueError:
        raise ValueError("must be a real calendar date") from None
    if day > today:
        raise ValueError("cannot be later than today")
    return value


def _optional_bool(value: Any) -> bool:
    if value is None:
        return False
    if not isinstance(value, bool):
        raise TypeError("must be true or false")
    return value
