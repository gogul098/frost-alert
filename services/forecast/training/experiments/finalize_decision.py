"""Condition 6 and the final decision: read export/export_check.json into results.json.

Run (from services/forecast/training), after run_benchmark.py and export/build_export.py:
    .venv/bin/python experiments/finalize_decision.py
Standard library only. Only a candidate that passed conditions 1-5 is export-checked.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import decide  # noqa: E402

RESULTS = HERE / "results.json"
CHECKS = {"C1": HERE / "export" / "export_check.json"}


def main() -> None:
    r = json.loads(RESULTS.read_text())
    ran = [c["id"] for c in r["candidates"] if c["status"] == "run" and c["id"] in decide.RULE_CANDIDATES]
    first = decide.decide(r["records"], ran, r["parameters"])
    need = [m for m, v in first["candidates"].items()
            if "conditions" in v and all(v["conditions"][k]["pass"] for k in "12345")]
    export_ok, exports = {}, {}
    for m in need:
        if m not in CHECKS or not CHECKS[m].exists():
            raise SystemExit(f"{m} passed 1-5 but has no export check; write one first")
        chk = json.loads(CHECKS[m].read_text())
        export_ok[m] = bool(chk["pass"])
        exports[m] = {"folder": "services/forecast/training/experiments/export", **chk}
    d = decide.decide(r["records"], ran, r["parameters"], export_ok)
    d["exportChecks"] = exports
    r["decision"] = d
    RESULTS.write_text(json.dumps(r, indent=1) + "\n")
    print("passing:", d["passing"], "chosen:", d["chosen"], "-", d["clause"])


if __name__ == "__main__":
    main()
