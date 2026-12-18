"""SHOULD 2: ask Bedrock once per advice row for simpler spoken Hindi; passes are stored in frost-messages.

Run after `source scripts/env.sh`; then re-run export_static.py so the static cards carry the new wording.
"""

import argparse
import json

import _repo  # noqa: F401

from frostkit import deps


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--templates-only", action="store_true", help="skip Bedrock (dry run of the checks)")
    args = parser.parse_args()
    counts = deps.advisory().pregenerate(use_bedrock=not args.templates_only)
    print(json.dumps(counts, indent=2))
    print("next: python scripts/export_static.py && scripts/deploy_web.sh")


if __name__ == "__main__":
    main()
