"""Run the pre-registered benchmark (services/forecast/RESEARCH.md, commit 4fb89fe) once.

Run (from services/forecast/training):   .venv/bin/python experiments/run_benchmark.py
Needs the training virtualenv plus lightgbm (C5). Reads data/raw/ only; writes only
experiments/results.json (and experiments/predictions.csv.gz, the per-night predictions).
Nothing in ../model/ is touched.

Order: leakage check -> reproduce emos-v1 (stop if it fails) -> every candidate on every design
-> metrics and bootstrap -> decision rule -> (export check only for a candidate passing 1-5).
"""
from __future__ import annotations

import json
import platform
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import candidates as C  # noqa: E402
import decide  # noqa: E402
import designs  # noqa: E402
import features  # noqa: E402
import fit_emos  # noqa: E402
import metrics  # noqa: E402
import reproduce_baseline  # noqa: E402

OUT = HERE / "results.json"
PRED_OUT = HERE / "predictions.csv.gz"
PROTOCOL_COMMIT = "4fb89fe3561b183c43fbb9f09a1b4cefdbb35ed6"

# internal column name -> name in the results
NAMES = {"emos": "emos-v1", "rule": "rule-5C", "clim": "climatology", "c0": "C0", "c1": "C1", "c2": "C2",
         "c3": "C3", "c4platt": "C4-platt", "c4iso": "C4-isotonic", "c5": "C5", "c5platt": "C5-platt"}
GAUSSIAN = {"emos", "c1", "c2", "c4platt", "c4iso"}   # have a predicted minimum (C4 keeps emos-v1's mean)


def fit_fold(train: pd.DataFrame) -> dict:
    return {
        "emos": fit_emos.Emos().fit(train),
        "c0": C.LogisticTmin().fit(train),
        "c1": C.EmosX(features.C1_MEAN, features.C1_SD).fit(train),
        "c2": C.EmosX(features.FEATURES, features.SD_FEATURES, loss="twcrps").fit(train),
        "c3": C.ExtendedLogistic(features.C1_MEAN).fit(train),
        "c5": C.Boosted(features.C5_INPUTS).fit(train),
    }


def _prob(name: str, m, d: pd.DataFrame):
    if name == "emos":
        mu, sd, p = m.predict(d)
        return p, mu
    p, mu, _ = m.predict(d)
    return p, mu


def inner_oof(train: pd.DataFrame, design: str) -> pd.DataFrame:
    """Out-of-fold predictions on the training fold, by the same design applied inside it."""
    parts = []
    for _, itr, ite in designs.folds(train, design):
        a = train[itr]
        b = designs.test_rows(train, ite, design)
        parts.append(pd.DataFrame({"p_emos": fit_emos.Emos().fit(a).predict(b)[2],
                                   "p_c5": C.Boosted(features.C5_INPUTS).fit(a).predict(b)[0],
                                   "event": b.event.to_numpy()}))
    return pd.concat(parts, ignore_index=True)


def run_design(df: pd.DataFrame, design: str) -> tuple[pd.DataFrame, dict]:
    parts, train_skill = [], {k: [] for k in NAMES}
    for label, tr, te_mask in designs.folds(df, design):
        train = df[tr]
        te = designs.test_rows(df, te_mask, design)
        clim = float(train.event.mean())
        out = te[["station", "name", "winter", "date", "event", "obs", "tmin_fc", "src_gfs"]].copy()
        out["clim"], out["fold"] = clim, label
        models = fit_fold(train)
        insample = {}
        for k, m in models.items():
            out[f"p_{k}"], mu = _prob(k, m, te)
            if mu is not None:
                out[f"mu_{k}"] = mu
            insample[k] = _prob(k, m, train)[0]
        oof = inner_oof(train, design)
        cal = {"c4platt": ("emos", C.Platt().fit(oof.p_emos, oof.event)),
               "c4iso": ("emos", C.Isotonic12().fit(oof.p_emos, oof.event)),
               "c5platt": ("c5", C.Platt().fit(oof.p_c5, oof.event))}
        for k, (base, c) in cal.items():
            out[f"p_{k}"] = c.transform(out[f"p_{base}"].to_numpy())
            insample[k] = c.transform(insample[base])
            if base == "emos":
                out[f"mu_{k}"] = out["mu_emos"]
        out["p_rule"] = (te.tmin_fc.to_numpy() <= metrics.RULE_C).astype(float)
        out["p_clim"] = clim
        insample["rule"] = (train.tmin_fc.to_numpy() <= metrics.RULE_C).astype(float)
        insample["clim"] = np.full(len(train), clim)
        y = train.event.to_numpy(float)
        ref = float(((clim - y) ** 2).mean())
        for k in NAMES:
            train_skill[k].append(1 - float(((insample[k] - y) ** 2).mean()) / ref)
        parts.append(out)
        print(f"  {design} {label}: train {len(train)}, test {len(te)}", flush=True)
    pred = pd.concat(parts).sort_values(["station", "date"], kind="stable").reset_index(drop=True)
    return pred, {k: float(np.mean(v)) for k, v in train_skill.items()}


def n_params_full(df: pd.DataFrame) -> dict:
    """Parameter counts of each model fitted on all nights (for the tie-break and the table)."""
    m = fit_fold(df)
    oof = inner_oof(df, "LOSO")
    iso = C.Isotonic12().fit(oof.p_emos, oof.event)
    n_emos = len(m["emos"].theta)
    return {"emos-v1": n_emos, "C0": 2, "C1": m["c1"].n_params, "C2": m["c2"].n_params,
            "C3": m["c3"].n_params, "C4-platt": n_emos + 2, "C4-isotonic": n_emos + iso.n_params,
            "C5": m["c5"].n_params, "C5-platt": m["c5"].n_params + 2, "rule-5C": 1, "climatology": 1,
            "C6": None}


def diagnostics(pred: pd.DataFrame) -> dict:
    """Not part of the rule. On LOSAW, today's source: cold nights where the raw forecast ran warm."""
    d = metrics.subset(pred, "source")
    cold = d[d.event == 1]
    warm = cold[(cold.tmin_fc - cold.obs) >= 3.0]
    rest = cold[(cold.tmin_fc - cold.obs) < 3.0]
    out = {"definition": "cold nights (official minimum <= 4.0 C) on LOSAW, today's source; 'forecast ran "
                         "warm' = raw forecast minimum at least 3.0 C above the official minimum",
           "coldNights": int(len(cold)), "warmRunColdNights": int(len(warm)), "byModel": {}}
    for k, nm in NAMES.items():
        if k in ("rule", "clim"):
            continue
        out["byModel"][nm] = {
            part: {"meanChance": float(g[f"p_{k}"].mean()), "caughtAt15": int((g[f"p_{k}"] >= 0.15).sum())}
            for part, g in (("warmRun", warm), ("otherCold", rest))}
    out["byModel"]["rule-5C"] = {"warmRun": {"caughtAt15": int((warm.tmin_fc <= 5).sum())},
                                 "otherCold": {"caughtAt15": int((rest.tmin_fc <= 5).sum())}}
    return out


def c1_coefficients(df: pd.DataFrame) -> dict:
    m = C.EmosX(features.C1_MEAN, features.C1_SD).fit(df)
    p = len(m.features)
    return {"note": "C1 fitted on all nights, standardised slopes (degrees C per standard deviation)",
            "mean": {f: float(m.theta[1 + i]) for i, f in enumerate(m.features)},
            "logSpread": {f: float(m.theta[p + 2 + i]) for i, f in enumerate(m.sd_features)}}


def _git(*args) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, cwd=HERE).stdout.strip()


def main() -> None:
    np.seterr(all="ignore")
    started = datetime.now().astimezone()
    t0 = time.time()
    df, meta = features.build()
    features.check_provenance(df)
    print("leakage check passed", meta["benchmarkFeatures"], flush=True)

    repro, emos_preds = reproduce_baseline.reproduce(df)
    if not repro["ok"]:
        print(json.dumps(repro, indent=1))
        raise SystemExit("emos-v1 not reproduced: stopping as the protocol says")
    print("emos-v1 reproduced", flush=True)

    preds, train_skill = {}, {}
    for design in designs.DESIGNS:
        preds[design], train_skill[design] = run_design(df, design)
        # the harness's emos-v1 must be the published one, prediction for prediction
        ref = emos_preds[design].sort_values(["station", "date"], kind="stable")
        diff = np.abs(preds[design].p_emos.to_numpy() - ref.prob.to_numpy()).max()
        assert diff < 1e-12, (design, diff)

    records = []
    for design in designs.DESIGNS:
        for k, nm in NAMES.items():
            rec = {"model": nm, "design": design, "subsets": {}, "trainSkillMeanOverFolds": train_skill[design][k],
                   "folds": int(preds[design].fold.nunique())}
            for sub in ("all", "source"):
                rec["subsets"][sub] = metrics.subset_metrics(metrics.subset(preds[design], sub), f"p_{k}")
                if k == "clim":   # a per-fold constant: a ranking score is meaningless
                    rec["subsets"][sub]["auc"] = None
            records.append(rec)
        print(f"metrics {design} done", flush=True)

    n_params = n_params_full(df)
    ran = [NAMES[k] for k in NAMES if k not in ("emos", "rule", "clim", "c0")]
    decision = decide.decide(records, ran, n_params)
    if any(all(v["conditions"][c]["pass"] for c in "12345")
           for v in decision["candidates"].values() if "conditions" in v):
        decision["note"] = "a candidate passed 1-5: run experiments/export_candidate.py for condition 6"

    c1_lowo = {sub: next(r for r in records if r["model"] == "C1" and r["design"] == "LOWO")
               ["subsets"][sub]["gainVsEmos"] for sub in ("all", "source")}
    finished = datetime.now().astimezone()
    out = {
        "protocol": {"file": "services/forecast/RESEARCH.md", "commit": PROTOCOL_COMMIT,
                     "registered": "2026-12-18T19:31:56+05:30"},
        "run": {"started": started.isoformat(timespec="seconds"), "finished": finished.isoformat(timespec="seconds"),
                "seconds": round(time.time() - t0, 1), "headCommit": _git("rev-parse", "HEAD"),
                "workingTree": "uncommitted: this experiments/ folder and the two benchmark test files",
                "seed": metrics.SEED, "bootstrapResamples": metrics.RESAMPLES,
                "fullRuns": 1, "python": platform.python_version(),
                "packages": {m.__name__: m.__version__ for m in (np, pd, __import__("scipy"),
                                                                 __import__("lightgbm"))}},
        "data": meta["benchmarkFeatures"] | {"coldNights": int(df.event.sum()),
                                             "sourceSubsetNights": int((df.src_gfs == 0).sum()),
                                             "sourceSubsetCold": int(df[df.src_gfs == 0].event.sum())},
        "baselineReproduction": repro,
        "candidates": CANDIDATES,
        "parameters": n_params,
        "records": records,
        "decision": decision,
        "c6Gate": {"rule": "C6 runs only if C1 is not worse than emos-v1 on LOWO",
                   "c1GainLOWO": c1_lowo},
        "diagnostics": {"warmForecastColdNights": diagnostics(preds["LOSAW"]), "c1Coefficients": c1_coefficients(df)},
    }
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    keep = ["station", "date", "winter", "event", "obs", "tmin_fc", "src_gfs", "clim", "fold"]
    allp = pd.concat([p.assign(design=d) for d, p in preds.items()])
    allp[["design", *keep, *[c for c in allp.columns if c.startswith(("p_", "mu_"))]]].to_csv(
        PRED_OUT, index=False, float_format="%.8g")
    print(f"wrote {OUT}")
    print("chosen:", decision["chosen"], "-", decision["clause"])


CANDIDATES = [
    {"id": "emos-v1", "role": "production model (reference)", "status": "run",
     "settings": "fit_emos.Emos: 12 mean inputs, 3 spread inputs, min CRPS, L2 0.005"},
    {"id": "rule-5C", "role": "reference", "status": "run", "settings": "alert if forecast minimum <= 5 C (0/1)"},
    {"id": "climatology", "role": "reference", "status": "run", "settings": "training-fold cold-night rate"},
    {"id": "C0", "role": "reference (not a candidate)", "status": "run",
     "settings": "logistic on forecast minimum alone, 2 parameters, maximum likelihood"},
    {"id": "C1", "role": "candidate", "status": "run",
     "settings": "EMOS as emos-v1 plus mean inputs t20, prev_obs, prev_err, prev_missing; spread also on "
                 "dpd20 = t20 - dew20; min CRPS, L2 0.005"},
    {"id": "C2", "role": "candidate", "status": "run",
     "settings": "emos-v1 inputs, threshold-weighted CRPS with weight 1{z <= 8 C}, L2 0.005"},
    {"id": "C3", "role": "candidate", "status": "run",
     "settings": "extended logistic regression, thresholds 2,3,4,5,6 C pooled, threshold term (q - 4), "
                 "C1 mean inputs, L2 0.005 on input slopes"},
    {"id": "C4-platt", "role": "candidate", "status": "run",
     "settings": "emos-v1 then Platt scaling (2 parameters) fitted on out-of-fold training predictions "
                 "(same design applied inside the training fold)"},
    {"id": "C4-isotonic", "role": "candidate (C4 variant)", "status": "run",
     "settings": "emos-v1 then isotonic regression (PAV) on the same out-of-fold predictions, merged to at "
                 "most 12 steps"},
    {"id": "C5", "role": "candidate", "status": "run",
     "settings": "LightGBM, binary log loss at 4 C, depth 2 (4 leaves), 150 trees, learning rate 0.05, "
                 ">= 40 nights per leaf, row subsample 0.7 every tree, monotone: chance non-increasing in "
                 "tmin_fc, dew20, wind_night; C1 inputs plus dpd20 (coordinates already in); seed 20261218"},
    {"id": "C5-platt", "role": "candidate (C5 variant)", "status": "run",
     "settings": "C5 then Platt scaling on out-of-fold training predictions"},
    {"id": "C6", "role": "candidate", "status": "not run",
     "reason": "Not run. (1) Time box: GEFS 2 m temperature for 4 winters x ~90 days x 21 members needs on the "
               "order of 20,000 byte-range GRIB2 requests plus a GRIB2 decoder (eccodes) in the training "
               "virtualenv; the brief says to mark it not run rather than rush it. (2) As written it would use "
               "the 12 UTC run on D, initialised 17:30 IST, which is after the protocol's own 16:30 IST cut-off; "
               "a conforming version needs the 00 or 06 UTC run. (3) No live GEFS feed exists, so even a gain "
               "would be research only. Its gate (C1 not worse than emos-v1 on LOWO) is recorded in c6Gate."},
    {"id": "BMA", "role": "not tested (protocol)", "status": "not run",
     "reason": "Bayesian model averaging needs several comparable ensemble members; we have one forecast."},
    {"id": "neural-distributional", "role": "not tested (protocol)", "status": "not run",
     "reason": "A distributional neural network needs far more rows than 6,780 nights and 248 events."},
    {"id": "QRF", "role": "not tested (protocol)", "status": "not run",
     "reason": "Quantile regression forest leaves hold too few cold nights to estimate a 3.7% event."},
    {"id": "analog", "role": "not tested (protocol)", "status": "not run",
     "reason": "Analog methods need a long reforecast archive."},
    {"id": "station-partial-pooling", "role": "not tested (protocol)", "status": "not run",
     "reason": "Every design holds the station out, so a station effect can never be estimated for it."},
]


if __name__ == "__main__":
    main()
