"""The field-frost model's versions, by hand: look, run a month, promote, roll back, switch off.

    source scripts/env.sh
    python scripts/field_model.py status
    python scripts/field_model.py run [--month 2027-01] [--force]   # same code as the monthly schedule
    python scripts/field_model.py promote 2027-01                   # a stored version, after reading its record
    python scripts/field_model.py rollback                          # back to the version in use before this one
    python scripts/field_model.py off                               # no field model in use

`run` writes a record and may promote by the written rule. The others change only the pointer
(`s3://$BUCKET/field/current.json`); every stored version and record stays.
"""

import argparse
import getpass
import json

import _repo  # noqa: F401

from forecast import fieldmodel


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    run = sub.add_parser("run")
    run.add_argument("--month", help="the held-out month, YYYY-MM (default: last month)")
    run.add_argument("--force", action="store_true", help="judge a month again and overwrite its record")
    sub.add_parser("promote").add_argument("version")
    sub.add_parser("rollback")
    sub.add_parser("off")
    args = parser.parse_args()
    by = f"hand:{getpass.getuser()}"

    try:
        if args.cmd == "status":
            pointer = fieldmodel.pointer()
            model = fieldmodel.current(fresh=True)
            out = {"flag FIELD_MODEL (this shell)": "on" if fieldmodel.enabled() else "off", "pointer": pointer,
                   "inUse": None if model is None else {k: model[k] for k in ("version", "trainedOn", "weights")}}
        elif args.cmd == "run":
            out = fieldmodel.monthly(args.month, force=args.force)
        elif args.cmd == "promote":
            out = fieldmodel.promote(args.version, by=by)
        elif args.cmd == "rollback":
            previous = (fieldmodel.pointer() or {}).get("previous")
            out = fieldmodel.promote(previous, by=by) if previous else fieldmodel.switch_off(by=by)
        else:
            out = fieldmodel.switch_off(by=by)
    except ValueError as err:
        raise SystemExit(str(err)) from err
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
