"""Growth stage of a crop from its sowing date.

A crop is `early` before the first day count, `mid` up to and including the second, and `late` after
it (working values from BUILD_PLAN 3.1; checked against the PAU package of practices by advisory).
"""

from __future__ import annotations

from datetime import date

# crop -> (first day of "mid", last day of "mid"), counted in days since sowing
STAGE_DAYS: dict[str, tuple[int, int]] = {
    "potato": (30, 75),
    "mustard": (35, 90),
}
CROPS: tuple[str, ...] = tuple(STAGE_DAYS)
STAGES: tuple[str, ...] = ("early", "mid", "late")


def stage_for(crop: str, sowing_date: str | date, on_date: str | date) -> str:
    """Stage of `crop` sown on `sowing_date`, on the evening of `on_date` (dates or YYYY-MM-DD).

    When an older winter is replayed the sowing date can be later than the night; it is then moved
    back whole years until it is not, so the stage reads as if the farmer had sown in that season.
    """
    if crop not in STAGE_DAYS:
        raise ValueError(f"unknown crop {crop!r}")
    mid_from, mid_to = STAGE_DAYS[crop]
    night = _as_date(on_date)
    sown = _same_season(_as_date(sowing_date), night)
    days = (night - sown).days
    if days < mid_from:
        return "early"
    if days <= mid_to:
        return "mid"
    return "late"


def _same_season(sown: date, night: date) -> date:
    years_back = max(0, sown.year - night.year)
    sown = _years_earlier(sown, years_back)
    if sown > night:
        sown = _years_earlier(sown, 1)
    return sown


def _years_earlier(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # 29 February in a year that has none
        return day.replace(year=day.year - years, day=28)


def _as_date(value: str | date) -> date:
    return value if isinstance(value, date) else date.fromisoformat(value)
