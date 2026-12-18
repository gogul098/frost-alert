"""A teammate types in a volunteer's chat answer ("did frost hit your field?") as a `relayed` report.

    source scripts/env.sh && python scripts/add_report.py --farmer f_ab12cd34ef56 --date 2026-12-18 --seen yes

It shows on /v1/live under relayed, never under volunteer. Same stored shape as POST /v1/frost-report.
"""

import argparse
import json

import _repo  # noqa: F401

from frostkit import clock, deps

FROST_SEEN = ("yes", "no", "unsure")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--farmer", required=True, help="the volunteer's farmerId (from their sign-up)")
    parser.add_argument("--date", required=True, help="the evening the night started, YYYY-MM-DD")
    parser.add_argument("--seen", required=True, choices=FROST_SEEN)
    args = parser.parse_args()

    clock.parse_date(args.date)
    if args.date >= clock.today():
        raise SystemExit(f"the night of {args.date} is not over yet")
    farmer = deps.farmers().get_farmer(args.farmer)
    if farmer is None:
        raise SystemExit(f"no farmer {args.farmer}")
    forecast = deps.forecast()
    report = {
        "farmerId": farmer["farmerId"],
        "cellId": farmer["cellId"],
        "date": args.date,
        "frostSeen": args.seen,
        "reportedAt": clock.iso(),
        "simulated": False,
        "lat": round(farmer["lat"], 2),
        "lon": round(farmer["lon"], 2),
        "lowLying": bool(farmer.get("lowLying")),
        "mode": "replay" if forecast.is_archived(args.date) else "live",
        "source": "relayed",
    }
    saved = forecast.save_report(report)
    print(json.dumps({"reportId": saved["reportId"], "source": "relayed", "area": saved["area"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
