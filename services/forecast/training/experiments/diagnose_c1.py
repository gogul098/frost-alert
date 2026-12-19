"""After the decision, not part of it: how C1 behaves where the previous morning's official minimum
is unavailable. The live app serves 0.25 degree areas; only areas with a SYNOP station have that
reading, so this is the number the lead needs before any switch.

Run (from services/forecast/training):  .venv/bin/python experiments/diagnose_c1.py
LOSAW, today's source: C1 refitted per strip exactly as in the benchmark, then every test night is
scored as if the reading were missing (prev_obs = prev_err = 0, prev_missing = 1).
Writes results.json["diagnostics"]["c1WithoutPreviousMorning"].
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import candidates as C  # noqa: E402
import designs  # noqa: E402
import features  # noqa: E402
import metrics  # noqa: E402

RESULTS = HERE / "results.json"


def main() -> None:
    np.seterr(all="ignore")
    df, _ = features.build()
    pred = pd.read_csv(HERE / "predictions.csv.gz", dtype={"station": str})
    pred = pred[pred.design == "LOSAW"].sort_values(["station", "date"], kind="stable").reset_index(drop=True)
    parts = []
    for _, tr, te_mask in designs.folds(df, "LOSAW"):
        te = designs.test_rows(df, te_mask, "LOSAW")
        m = C.EmosX(features.C1_MEAN, features.C1_SD).fit(df[tr])
        blind = te.assign(prev_obs=0.0, prev_err=0.0, prev_missing=1)
        parts.append(pd.DataFrame({"station": te.station.to_numpy(), "date": te.date.to_numpy(),
                                   "p_c1blind": m.predict(blind)[0], "p_c1check": m.predict(te)[0]}))
    b = pd.concat(parts).sort_values(["station", "date"], kind="stable").reset_index(drop=True)
    assert (b.station.to_numpy() == pred.station.to_numpy()).all() and (b.date.to_numpy() == pred.date.to_numpy()).all()
    assert np.abs(b.p_c1check.to_numpy() - pred.p_c1.to_numpy()).max() < 1e-6   # same fits as the benchmark
    pred["p_c1blind"] = b.p_c1blind.to_numpy()
    s = metrics.subset(pred, "source")
    out = {"note": "post-decision diagnostic; LOSAW, today's source; not used by the rule",
           "c1WithReading": {"brierSkill": metrics.skill(s, "p_c1")},
           "c1AllReadingsMissing": {"brierSkill": metrics.skill(s, "p_c1blind")},
           "emos-v1": {"brierSkill": metrics.skill(s, "p_emos")}}
    k = int(metrics.rule_alert(s).sum())
    y = s.event.to_numpy()
    for key, col in (("c1WithReading", "p_c1"), ("c1AllReadingsMissing", "p_c1blind"), ("emos-v1", "p_emos")):
        out[key]["caughtAtEqualAlerts"] = int((metrics.top_k(s, col, k) & (y == 1)).sum())
        out[key]["caughtAt15"] = int(((s[col].to_numpy() >= 0.15) & (y == 1)).sum())
        out[key]["alertsAt15"] = int((s[col].to_numpy() >= 0.15).sum())
    out["equalAlertCount"] = k
    flagged = s.merge(df[["station", "date", "prev_missing"]], on=["station", "date"])
    f = flagged[flagged.prev_missing == 1]
    out["nightsActuallyMissing"] = {"nights": int(len(f)), "cold": int(f.event.sum())}
    r = json.loads(RESULTS.read_text())
    r["diagnostics"]["c1WithoutPreviousMorning"] = out
    RESULTS.write_text(json.dumps(r, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
