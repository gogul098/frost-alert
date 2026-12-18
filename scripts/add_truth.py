"""Type a station's night minimum, read by a person (e.g. off the IMD daily bulletin), onto a live night's Risk.

    source scripts/env.sh && python scripts/add_truth.py --date 2026-12-18 --town Hisar --tmin 3.2 --station 42131

Writes observedSource "typed" (contract C3) through forecast.store.put_truth. The automatic reading comes from
the 09:30 and 11:00 schedules, or from fetch_truth.py on the laptop.
"""

import argparse
import json

import _repo  # noqa: F401

from forecast import store
from frostkit import clock, contracts, deps


def cell_for(town: str) -> str:
    for known in deps.forecast().towns():
        if known["name"].lower() == town.lower():
            return known["cellId"]
    raise SystemExit(f"unknown town {town!r}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--date", required=True, help="the evening the night started, YYYY-MM-DD")
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--town")
    where.add_argument("--cell")
    parser.add_argument("--tmin", type=float, required=True, help="station night minimum, deg C")
    parser.add_argument("--station", required=True, help="WMO station id, e.g. 42131")
    args = parser.parse_args()

    clock.parse_date(args.date)
    if args.date < contracts.demo()["liveSince"]:
        raise SystemExit("readings are typed only for live nights; archived nights carry the station record")
    cell_id = args.cell or cell_for(args.town)
    fields = {
        "observedTminC": args.tmin,
        "observedSource": "typed",
        "observedStation": args.station,
        "observedAt": clock.iso(),
    }
    if store.put_truth(cell_id, args.date, fields) is None:
        raise SystemExit(f"no Risk for {cell_id} on {args.date}: did that night's run score this area?")
    print(json.dumps({"cellId": cell_id, "date": args.date, **fields}))


if __name__ == "__main__":
    main()
