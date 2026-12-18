"""Demo farmers in the area of every forecast town: `python -m farmers.seed --per-cell 4`.

The same farmers every time: IDs `f_demo_0001`, `f_demo_0002`, ... area by area, the season town from
`contracts/demo.json` first. Every seeded ID starts with `f_demo_` (the API marks those farmers'
reports as demo). The first two are the farmers the film opens on, in the season town:
`f_demo_0001` potato sown 5 November, not low-lying (mid stage through the hero night and the live
December nights), and `f_demo_0002` mustard sown 25 October, low-lying. The rest alternate potato and
mustard, every fourth is low-lying, and sowing dates spread from 10 October to 10 December. Where
towns share an area they take a potato and mustard pair in turn. All dates fall in the latest such
window that has already ended.

Safe to run again: a farmer that already matches is left alone, and one that no longer matches (the
season town was changed at the evidence gate) is replaced, area counters included. `run()` does the
same in-process, for the local API.
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta

from farmers import api, store, validate
from farmers.stage import CROPS
from frostkit import clock, contracts, deps, log

DEMO_ID_PREFIX = "f_demo_"
SOWING_WINDOW = ((10, 10), (12, 10))  # (month, day) of the first and last sowing date
LOW_LYING_EVERY = 4
# The film's two farmers, in the season town: (crop, lowLying, (month, day) sown)
FILM_FARMERS = (("potato", False, (11, 5)), ("mustard", True, (10, 25)))


def run(per_cell: int = 4) -> dict:
    """Bring the farmers table to the planned demo farmers. Returns what was created, kept and replaced."""
    today = clock.parse_date(clock.today())
    towns = deps.forecast().towns()
    signups = plan(towns, contracts.demo()["seasonTown"], per_cell, today)
    counts = {"created": 0, "unchanged": 0, "replaced": 0}
    for signup in signups:
        counts[_ensure(signup, today)] += 1
    summary = {"towns": len(towns), "farmers": len(signups), **counts}
    log.event("demo_farmers_seeded", **summary)
    return summary


def plan(towns: list[dict], season_town: str, per_cell: int, today: date) -> list[dict]:
    """Sign-ups for the demo farmers, in ID order. `season_town` is a slug such as `sri-ganganagar`."""
    if per_cell < len(FILM_FARMERS):
        raise ValueError("per_cell must be at least 2, for one potato and one mustard demo farmer")
    year = _season_year(today)
    sowing_dates = _spread_sowing_dates(per_cell, year)
    signups = []
    for area_towns in _towns_by_area(towns, season_town).values():
        for k, sown in enumerate(sowing_dates):
            number = len(signups) + 1
            crop, low_lying = CROPS[k % len(CROPS)], k % LOW_LYING_EVERY == 0
            if number <= len(FILM_FARMERS):
                crop, low_lying, (month, day) = FILM_FARMERS[number - 1]
                sown = date(year, month, day)
            town = area_towns[(k // len(CROPS)) % len(area_towns)]
            signups.append(
                {
                    "farmerId": f"{DEMO_ID_PREFIX}{number:04d}",
                    "name": f"Demo farmer {number}",
                    "village": town["name"],
                    "lat": town["lat"],
                    "lon": town["lon"],
                    "crop": crop,
                    "sowingDate": sown.isoformat(),
                    "lowLying": low_lying,
                    "language": "hi",
                }
            )
    return signups


def _towns_by_area(towns: list[dict], season_town: str) -> dict[str, list[dict]]:
    """Towns grouped by area: the season town's area and the season town first, then by name."""
    ordered = sorted(towns, key=lambda town: (town_slug(town["name"]) != season_town, town["name"]))
    if not ordered or town_slug(ordered[0]["name"]) != season_town:
        raise ValueError(f"season town {season_town!r} is not among the forecast towns")
    areas: dict[str, list[dict]] = {}
    for town in ordered:
        areas.setdefault(town["cellId"], []).append(town)
    return areas


def _ensure(signup: dict, today: date) -> str:
    wanted = validate.clean_signup(signup, today)
    stored = store.get(wanted["farmerId"])
    if stored is not None and all(stored.get(field) == value for field, value in wanted.items()):
        return "unchanged"
    if stored is not None:
        store.remove(stored)
    api.create_farmer(signup)
    return "created" if stored is None else "replaced"


def town_slug(name: str) -> str:
    """`Sri Ganganagar` -> `sri-ganganagar`, the form used for season files and `demo.json`."""
    return "-".join(name.lower().split())


def _season_year(today: date) -> int:
    """The year of the latest sowing window (10 October to 10 December) that has already ended."""
    last_month, last_day = SOWING_WINDOW[1]
    return today.year if today >= date(today.year, last_month, last_day) else today.year - 1


def _spread_sowing_dates(count: int, year: int) -> list[date]:
    (first_month, first_day), (last_month, last_day) = SOWING_WINDOW
    first, last = date(year, first_month, first_day), date(year, last_month, last_day)
    span = (last - first).days
    return [first + timedelta(days=span * k // (count - 1)) for k in range(count)]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m farmers.seed", description="Create the demo farmers.")
    parser.add_argument("--per-cell", type=int, default=4, help="farmers in each town, at least 2 (default 4)")
    args = parser.parse_args(argv)
    try:
        run(args.per_cell)
    except ValueError as err:
        parser.error(str(err))


if __name__ == "__main__":
    main()
