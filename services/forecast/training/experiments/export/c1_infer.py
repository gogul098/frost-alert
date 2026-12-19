"""Benchmark candidate C1 (EMOS with previous-morning and 20:00 inputs): inference in pure Python.

Standard library only, the same maths as model/emos.py `predict`. NOT deployed: the production
model is still emos-v1 (model/coefficients.json); switching is the lead's decision.

Coefficients: c1_coefficients.json (emos-v1 schema). Its feature list carries `dpd20` with a mean
slope of exactly 0, because dpd20 only enters the spread; that keeps the file readable by
model/emos.py `predict` unchanged, given a features dict with the extra keys.

Extra inputs on evening D, all known by 16:30 IST:
  t20           forecast 2 m temperature at 20:00 IST on D (same forecast as the other inputs)
  prev_obs      official minimum from the 03 UTC (08:30 IST) SYNOP of the morning of D
  prev_fc_tmin  the forecast night minimum (tmin_fc) that was used for night D-1
If prev_obs or prev_fc_tmin is unavailable, prev_obs = prev_err = 0 and prev_missing = 1 (the rule
the model was fitted with).
"""
from __future__ import annotations

import json
import math

SQRT2 = math.sqrt(2.0)


def load(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def c1_features(base: dict, t20: float, prev_obs: float | None, prev_fc_tmin: float | None) -> dict:
    """emos-v1 features (emos.night_features) + the C1 inputs."""
    out = dict(base)
    out["t20"] = float(t20)
    out["dpd20"] = float(t20) - float(base["dew20"])
    if prev_obs is None or prev_fc_tmin is None:
        out["prev_obs"], out["prev_err"], out["prev_missing"] = 0.0, 0.0, 1
    else:
        out["prev_obs"] = float(prev_obs)
        out["prev_err"] = float(prev_fc_tmin) - float(prev_obs)
        out["prev_missing"] = 0
    return out


def predict(features: dict, coeffs: dict) -> dict:
    """-> {tminC, sdC, frostProb}: T ~ Normal(mu, sd), frostProb = P(T <= thresholdC)."""
    names, means, sds = coeffs["features"], coeffs["featureMeans"], coeffs["featureSds"]
    z = {n: (float(features[n]) - means[i]) / sds[i] for i, n in enumerate(names)}
    mc, sc = coeffs["meanCoefs"], coeffs["sdCoefs"]
    mu = mc["intercept"] + sum(mc[n] * z[n] for n in names)
    sd = math.exp(sc["intercept"] + sum(sc[n] * z[n] for n in coeffs["sdFeatures"]))
    p = 0.5 * (1.0 + math.erf((coeffs["thresholdC"] - mu) / (sd * SQRT2)))
    return {"tminC": mu, "sdC": sd, "frostProb": p}
