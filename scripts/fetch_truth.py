"""Fetch last night's station minimum (SYNOP, 08:30 IST report) from the laptop, for a morning when OGIMET refuses
AWS. Runs the same code as the 09:30 schedule (`forecast.truth.fetch_truth`) against the deployed tables.

    source scripts/env.sh && python scripts/fetch_truth.py [--date 2026-12-18]

For a single station read off a bulletin by a person, use add_truth.py (writes observedSource "typed").
"""

import argparse
import json

import _repo  # noqa: F401

from forecast import truth
from frostkit import clock

LAPTOP_BUDGET_S = 600  # no Lambda timeout here; the pause between stations still applies


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--date", default=None, help="the evening the night started (default: last night)")
    args = parser.parse_args()
    night = args.date or clock.night_date()
    clock.parse_date(night)
    summary = truth.fetch_truth(night, budget_s=LAPTOP_BUDGET_S)
    print(json.dumps({"source": truth.SOURCE, **summary}, ensure_ascii=False))


if __name__ == "__main__":
    main()
