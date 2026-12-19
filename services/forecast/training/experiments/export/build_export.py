"""Condition 6 for C1: export it and check it against the runtime limits (protocol, "Runtime and export").

Run (from services/forecast/training):  .venv/bin/python experiments/export/build_export.py
Fits C1 on all 6,780 station-nights (the same code as the benchmark), then writes, in this folder only:
  c1_coefficients.json   the model, emos-v1 schema with the new feature names
  c1_reference.json      a sample of nights: features and the training-side (NumPy) predictions
  export_check.json      largest difference stdlib vs training code over all nights, file size,
                         milliseconds per area over 1,000 areas
Touches nothing the deployed app reads.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP.parent))
sys.path.insert(0, str(EXP))
sys.path.insert(0, str(HERE))
import c1_infer  # noqa: E402
import candidates as C  # noqa: E402
import features  # noqa: E402
import fit_emos  # noqa: E402

TOL = 1e-6
LIMIT_MS = 50.0
INPUTS = features.C1_MEAN + ["dpd20"]


def coefficients(m: C.EmosX, df) -> dict:
    p = len(m.features)
    assert m.inputs == INPUTS
    base = json.loads((fit_emos.MODEL / "coefficients.json").read_text())["featureDefinitions"]
    defs = {**base,
            "t20": "forecast 2 m temperature at 20:00 IST on the evening's date (C)",
            "prev_obs": "official minimum in the 03 UTC (08:30 IST) SYNOP of the evening's date (C); 0 if missing",
            "prev_err": "forecast night minimum for the previous night minus prev_obs (C); 0 if missing",
            "prev_missing": "1 if prev_obs or the previous night's forecast is unavailable, else 0",
            "dpd20": "t20 - dew20 (C); spread only (mean slope fixed at 0)"}
    return {
        "modelVersion": "c1-benchmark-candidate",
        "status": "benchmark export, NOT deployed; the production model is emos-v1",
        "method": "EMOS / non-homogeneous Gaussian regression, min-CRPS fit (Gneiting et al. 2005), "
                  "L2 penalty on standardized slopes; emos-v1 inputs plus previous-morning official "
                  "minimum, previous forecast error, missing flag and 20:00 temperature; spread also on "
                  "dew-point depression at 20:00",
        "thresholdC": fit_emos.THR,
        "features": INPUTS,
        "featureMeans": [float(x) for x in m.mean],
        "featureSds": [float(x) for x in m.sd],
        "meanCoefs": {"intercept": float(m.theta[0]),
                      **{f: float(m.theta[1 + i]) for i, f in enumerate(m.features)}, "dpd20": 0.0},
        "sdFeatures": m.sd_features,
        "sdCoefs": {"intercept": float(m.theta[p + 1]),
                    **{f: float(m.theta[p + 2 + i]) for i, f in enumerate(m.sd_features)}},
        "l2Penalty": m.lam,
        "featureDefinitions": defs,
        "missingRule": "prev_obs or the previous night's forecast unavailable -> prev_obs = prev_err = 0, "
                       "prev_missing = 1",
        "trainingRows": int(len(df)), "trainingColdNights": int(df.event.sum()),
        "trainingPeriod": "nights 1 Dec - end Feb, winters 2022-23 to 2025-26",
        "fittedOn": date.today().isoformat(),
        "benchmark": "services/forecast/RESEARCH.md (Results); experiments/results.json",
    }


def row_features(r) -> dict:
    return {k: (int(getattr(r, k)) if k in ("src_gfs", "prev_missing") else float(getattr(r, k))) for k in INPUTS}


def main() -> None:
    np.seterr(all="ignore")
    df, _ = features.build()
    m = C.EmosX(features.C1_MEAN, features.C1_SD).fit(df)
    coef = coefficients(m, df)
    path = HERE / "c1_coefficients.json"
    path.write_text(json.dumps(coef, indent=1) + "\n")
    coef = c1_infer.load(str(path))          # check the file as written, not the in-memory dict

    prob, mu, sd = m.predict(df)
    feats = [row_features(r) for r in df.itertuples()]
    d_prob = d_mu = d_sd = 0.0
    for f, p_, m_, s_ in zip(feats, prob, mu, sd, strict=True):
        o = c1_infer.predict(f, coef)
        d_prob = max(d_prob, abs(o["frostProb"] - p_))
        d_mu = max(d_mu, abs(o["tminC"] - m_))
        d_sd = max(d_sd, abs(o["sdC"] - s_))
    sys.path.insert(0, str(fit_emos.MODEL))
    import emos   # the deployed inference function, read only: can it score the file unchanged?
    d_emos = max(abs(emos.predict(f, coef)["frostProb"] - p_) for f, p_ in zip(feats, prob, strict=True))

    rng = np.random.default_rng(20261218)
    pick = sorted(set(rng.choice(len(df), 150, replace=False).tolist())
                  | set(rng.choice(np.flatnonzero(df.event.to_numpy() == 1), 50, replace=False).tolist())
                  | set(rng.choice(np.flatnonzero(df.prev_missing.to_numpy() == 1), 30, replace=False).tolist()))
    ref = [{"station": df.station.iat[i], "date": df.date.iat[i], "features": feats[i],
            "frostProb": float(prob[i]), "tminC": float(mu[i]), "sdC": float(sd[i])} for i in pick]
    (HERE / "c1_reference.json").write_text(json.dumps(ref) + "\n")

    areas = [feats[i % len(feats)] for i in range(1000)]
    best = []
    for _ in range(5):
        t0 = time.perf_counter()
        for f in areas:
            c1_infer.predict(f, coef)
        best.append((time.perf_counter() - t0) * 1000 / len(areas))
    ms = min(best)
    t0 = time.perf_counter()
    c1_infer.load(str(path))
    load_ms = (time.perf_counter() - t0) * 1000
    check = {"maxAbsDiff": {"frostProb": d_prob, "tminC": d_mu, "sdC": d_sd, "frostProbViaModelEmosPy": d_emos},
             "nightsChecked": len(feats), "tolerance": TOL,
             "msPerArea": ms, "areasTimed": len(areas), "fileLoadMs": load_ms, "limitMsPerArea": LIMIT_MS,
             "fileBytes": path.stat().st_size, "standardLibraryOnly": True,
             "parameters": m.n_params}
    check["pass"] = bool(max(d_prob, d_mu, d_sd, d_emos) <= TOL and ms < LIMIT_MS)
    (HERE / "export_check.json").write_text(json.dumps(check, indent=1) + "\n")
    print(json.dumps(check, indent=1))


if __name__ == "__main__":
    main()
