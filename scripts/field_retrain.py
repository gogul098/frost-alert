"""Monthly check of the field-frost model, by hand: export the training rows, fit, test, decide.

    source scripts/env.sh && python scripts/field_retrain.py --from 2026-12-01 --to 2027-01-31 --test-month 2027-01

Reads the reports and Risk tables and writes two local files; it never changes a table or a call.
`--current model.json` is the field model in use, if any; without it the reference is the station model.
"""

import argparse
import json
from pathlib import Path

import _repo  # noqa: F401

from forecast import fieldfrost, fieldtrain
from frostkit import clock


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--from", dest="start", required=True, help="first evening, YYYY-MM-DD")
    parser.add_argument("--to", dest="end", required=True, help="last evening, YYYY-MM-DD")
    parser.add_argument("--test-month", required=True, help="the held-out month, YYYY-MM")
    parser.add_argument("--current", type=Path, help="the field model in use (JSON), if any")
    parser.add_argument("--out", type=Path, default=Path("field_retrain"), help="folder for rows.json and result.json")
    args = parser.parse_args()

    clock.parse_date(args.start)
    clock.parse_date(args.end)
    clock.parse_date(f"{args.test_month}-01")
    rows = fieldtrain.training_rows(args.start, args.end)
    current = json.loads(args.current.read_text()) if args.current else None
    result = fieldfrost.retrain(rows, args.test_month, current)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "rows.json").write_text(json.dumps(rows, indent=1))
    (args.out / "result.json").write_text(json.dumps(result, indent=1))
    print(json.dumps({k: v for k, v in result.items() if k != "candidate"}, indent=1))


if __name__ == "__main__":
    main()
