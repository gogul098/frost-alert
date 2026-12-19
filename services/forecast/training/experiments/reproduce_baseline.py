"""Step 1 of the protocol: reproduce emos-v1's published numbers with the imported code.

Run (from services/forecast/training):  .venv/bin/python experiments/reproduce_baseline.py
Exits non-zero if any Brier skill differs from model/accuracy.json by more than 0.0005 (the stored
precision) or any count differs. Writes nothing.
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
import designs  # noqa: E402
import fit_emos  # noqa: E402
import metrics  # noqa: E402

ACC = fit_emos.MODEL / "accuracy.json"


def strips_emos(df: pd.DataFrame) -> pd.DataFrame:
    parts = []
    for _, tr, te_mask in designs.folds(df, "LOSAW"):
        train = df[tr]
        te = designs.test_rows(df, te_mask, "LOSAW")
        m = fit_emos.Emos().fit(train)
        te["mu"], te["sd"], te["prob"] = m.predict(te)
        te["clim"] = train.event.mean()
        parts.append(te)
    return pd.concat(parts).sort_values(["station", "date"])


def equal_alerts(d: pd.DataFrame) -> tuple[int, int, int]:
    k = int(metrics.rule_alert(d).sum())
    y = d.event.to_numpy()
    return k, int((metrics.top_k(d.assign(p=d.prob), "p", k) & (y == 1)).sum()), \
        int((metrics.rule_alert(d) & (y == 1)).sum())


def reproduce(df: pd.DataFrame) -> tuple[dict, dict[str, pd.DataFrame]]:
    acc = json.loads(ACC.read_text())
    preds = {"LOSO": fit_emos.cross_validate(df, "station"), "LOWO": fit_emos.cross_validate(df, "winter"),
             "LOSAW": strips_emos(df)}
    be = acc["bandLineEvidence"]
    published = {
        ("LOSO", "all"): acc["leaveOneStationOut"]["brierSkill"],
        ("LOWO", "all"): acc["leaveOneWinterOut"]["brierSkill"],
        ("LOSAW", "all"): acc["leaveOneStationAndWinterOutAll"]["brierSkill"],
        ("LOSO", "source"): acc["currentForecastSourceOnly"]["leaveOneStationOut"]["brierSkill"],
        ("LOWO", "source"): acc["currentForecastSourceOnly"]["leaveOneWinterOut"]["brierSkill"],
    }
    eq_pub = {"LOSO": be["leaveOneStationOut"], "LOWO": be["leaveOneWinterOut"],
              "LOSAW": be["leaveOneStationAndWinterOut"]}
    rows, ok = [], True
    for design, p in preds.items():
        for sub in ("all", "source"):
            d = metrics.subset(p, sub)
            s = fit_emos.scores(d)
            pub = published.get((design, sub))
            k, caught, rule = equal_alerts(d)
            q = eq_pub[design]["allNights" if sub == "all" else "currentSourceOnly"]["equalAlertsWithRule"]
            row = {"design": design, "subset": sub, "nights": s["n"], "cold": s["events"],
                   "brierSkill": s["brierSkill"], "publishedBrierSkill": pub,
                   "equalAlerts": k, "caught": caught, "ruleCaught": rule,
                   "publishedEqualAlerts": q["alerts"], "publishedCaught": q["caught"],
                   "publishedRuleCaught": q["ruleCaught"],
                   "caughtAt15": s["amberOrRed"]["hits"], "alertsAt15": s["amberOrRed"]["alerts"]}
            row["match"] = bool((pub is None or abs(s["brierSkill"] - pub) <= 0.0005)
                                and (k, caught, rule) == (q["alerts"], q["caught"], q["ruleCaught"]))
            ok &= row["match"]
            rows.append(row)
    wall = fit_emos.scores(preds["LOSAW"])["amberOrRed"]
    idx = json.loads((fit_emos.MODEL / "season_index.json").read_text())["totals"]
    wall_row = {"caught": wall["hits"], "cold": wall["events"], "alerts": wall["alerts"],
                "publishedCaught": idx["caught"], "publishedCold": idx["coldNights"],
                "publishedAlerts": idx["alerts"]}
    wall_row["match"] = (wall["hits"], wall["events"], wall["alerts"]) == (idx["caught"], idx["coldNights"],
                                                                         idx["alerts"])
    ok &= wall_row["match"]
    return {"ok": bool(ok), "rows": rows, "wallAt15": wall_row,
            "tolerance": "Brier skill within 0.0005 of accuracy.json (4 decimals); counts exact"}, preds


def main() -> None:
    sys.path.insert(0, str(HERE))
    import features
    df, _ = features.build()
    res, _ = reproduce(df)
    for r in res["rows"]:
        pub = "n/a" if r["publishedBrierSkill"] is None else f"{r['publishedBrierSkill']:+.4f}"
        print(f"{r['design']:5s} {r['subset']:6s} skill {r['brierSkill']:+.4f} (published {pub}); "
              f"at {r['equalAlerts']} alerts caught {r['caught']} vs rule {r['ruleCaught']} "
              f"(published {r['publishedCaught']} vs {r['publishedRuleCaught']}); "
              f"15%: {r['caughtAt15']}/{r['cold']} with {r['alertsAt15']}  match={r['match']}")
    w = res["wallAt15"]
    print(f"wall at 15%: caught {w['caught']}/{w['cold']} with {w['alerts']} alerts "
          f"(published {w['publishedCaught']}/{w['publishedCold']} with {w['publishedAlerts']})  match={w['match']}")
    print("REPRODUCED" if res["ok"] else "NOT REPRODUCED")
    sys.exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
