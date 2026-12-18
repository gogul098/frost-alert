"""Field-frost model: the chance that farmers in an area SEE frost, learned from their morning answers.

Not used by the nightly run. Nothing here changes a call until a monthly test promotes a model
and scoring is wired to read it (see `retrain`).

The station model (`emos`) answers "will the station read 4 C or below?". A farmer answers a
different question: "was there frost on my crop?". This model sits on top of the station model:

    logit P(frost seen) = w0 + w_margin * margin + w_cloud * cloud + w_wind * wind
                          + w_low * lowShare + offset[area]

    margin   = (4.0 - tminModelC) / sdC   how far below the frost line the station model's mean is
    cloud    = night cloud cover, 0..1    clear nights let crops cool below the air
    wind     = night wind, km/h / 10      calm nights do the same
    lowShare = share of that night's reporters with a low-lying field
    offset   = one number per area, pulled toward 0 by a prior, so an area with few nights barely moves

One row is one area-night with a clear majority answer (`fieldtrain.training_rows`). Pure Python,
no I/O, so it can run in Lambda.
"""
from __future__ import annotations

import math

MODEL_VERSION = "field-v0"
FEATURES = ("margin", "cloud", "wind", "lowShare")
THRESHOLD_C = 4.0
RIDGE = 0.05          # L2 on the weights (not the intercept)
PRIOR_SD = 0.5        # spread of the prior on an area's offset, in logit units (tight: a few frost
                      # nights must not move an area far)
ROUNDS = 8            # alternations between the shared weights and the area offsets
# The promotion rule, written before any real report exists. A candidate replaces the model in
# use only when there is enough to fit on, the held-out month is big enough to judge, the fit
# makes physical sense, and it is clearly better on that month.
MIN_TRAIN_NIGHTS = 200
MIN_TRAIN_FROST = 30  # a dry run promoted a one-month fit with wind backwards; never again
MIN_TEST_NIGHTS = 30
MIN_TEST_FROST = 5
MIN_GAIN = 0.02       # candidate's Brier score must be at least 2% below the reference


def features(row: dict) -> list[float]:
    sd = max(float(row["sdC"]), 0.1)
    return [
        (THRESHOLD_C - float(row["tminModelC"])) / sd,
        float(row.get("cloud") or 0.0) / 100.0,
        float(row.get("wind") or 0.0) / 10.0,
        float(row.get("lowShare") or 0.0),
    ]


def _sigmoid(x: float) -> float:
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-x))
    e = math.exp(x)
    return e / (1.0 + e)


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting, for the few-by-few Newton step."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(m[r][col]))
        m[col], m[pivot] = m[pivot], m[col]
        for r in range(col + 1, n):
            f = m[r][col] / m[col][col]
            for c in range(col, n + 1):
                m[r][c] -= f * m[col][c]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (m[i][n] - sum(m[i][c] * x[c] for c in range(i + 1, n))) / m[i][i]
    return x


def _fit_weights(xs: list[list[float]], ys: list[int], fixed: list[float], ridge: float) -> list[float]:
    """Newton steps for [intercept, *weights], each row's area offset held fixed."""
    k = len(FEATURES) + 1
    w = [0.0] * k
    penalty = [1e-4] + [ridge] * (k - 1)
    for _ in range(50):
        grad = [-penalty[j] * w[j] for j in range(k)]
        hess = [[penalty[j] if i == j else 0.0 for j in range(k)] for i in range(k)]
        for x, y, off in zip(xs, ys, fixed, strict=True):
            v = [1.0, *x]
            p = _sigmoid(sum(w[j] * v[j] for j in range(k)) + off)
            for i in range(k):
                grad[i] += (y - p) * v[i]
                for j in range(k):
                    hess[i][j] += p * (1 - p) * v[i] * v[j]
        step = _solve(hess, grad)
        biggest = max(abs(s) for s in step)
        scale = min(1.0, 5.0 / biggest) if biggest else 1.0
        w = [w[j] + scale * step[j] for j in range(k)]
        if biggest < 1e-8:
            break
    return w


def _fit_offset(linear: list[float], ys: list[int], prior_sd: float) -> float:
    """One area's offset: the most likely value under a Normal(0, prior_sd) prior."""
    b = 0.0
    for _ in range(50):
        grad, hess = -b / prior_sd ** 2, 1.0 / prior_sd ** 2
        for lin, y in zip(linear, ys, strict=True):
            p = _sigmoid(lin + b)
            grad += y - p
            hess += p * (1 - p)
        step = grad / hess
        b += step
        if abs(step) < 1e-9:
            break
    return b


def fit(rows: list[dict], *, ridge: float = RIDGE, prior_sd: float = PRIOR_SD) -> dict:
    """Fit on area-night rows (`frost` 0/1, `cellId`, `date`, the feature fields). Raises ValueError
    when the rows hold only one kind of answer: there is nothing to learn from that."""
    ys = [int(r["frost"]) for r in rows]
    if len(set(ys)) < 2:
        raise ValueError("need both frost and no-frost nights to fit")
    xs = [features(r) for r in rows]
    cells = [r["cellId"] for r in rows]
    by_cell: dict[str, list[int]] = {}
    for i, cell in enumerate(cells):
        by_cell.setdefault(cell, []).append(i)
    offsets = dict.fromkeys(by_cell, 0.0)
    w = [0.0] * (len(FEATURES) + 1)
    for _ in range(ROUNDS):
        w = _fit_weights(xs, ys, [offsets[c] for c in cells], ridge)
        linear = [w[0] + sum(wj * xj for wj, xj in zip(w[1:], x, strict=True)) for x in xs]
        for cell, idx in by_cell.items():
            offsets[cell] = _fit_offset([linear[i] for i in idx], [ys[i] for i in idx], prior_sd)
    return {
        "modelVersion": MODEL_VERSION,
        "features": list(FEATURES),
        "intercept": round(w[0], 6),
        "weights": {name: round(w[i + 1], 6) for i, name in enumerate(FEATURES)},
        "areas": {cell: {"offset": round(offsets[cell], 6), "nights": len(idx),
                         "frostNights": sum(ys[i] for i in idx)} for cell, idx in sorted(by_cell.items())},
        "trainedOn": {"nights": len(rows), "frostNights": sum(ys),
                      "from": min(r["date"] for r in rows), "to": max(r["date"] for r in rows)},
    }


def predict(model: dict, row: dict) -> float:
    """Chance that the area's farmers see frost. An area the model has never seen gets offset 0."""
    x = features(row)
    linear = model["intercept"] + sum(model["weights"][n] * x[i] for i, n in enumerate(model["features"]))
    return _sigmoid(linear + model["areas"].get(row["cellId"], {}).get("offset", 0.0))


def baseline(row: dict) -> float:
    """What we have today: the station model's chance, read as the chance of frost on the field."""
    return float(row["frostProbModel"])


def brier(probs: list[float], labels: list[int]) -> float:
    return sum((p - y) ** 2 for p, y in zip(probs, labels, strict=True)) / len(labels)


def retrain(rows: list[dict], test_month: str, current: dict | None = None) -> dict:
    """One monthly cycle: fit on every night before `test_month` (YYYY-MM), score on that month,
    and decide. A candidate must beat BOTH the station model's own chance and `current` (the field
    model in use, if any). -> {decision, reason, counts, brier, candidate}, decision one of:
      "promote"  the candidate goes into use;
      "keep"     nothing changes;
      "retire"   no candidate qualified and the model in use did worse this month than the station
                 model's chance, so it is taken out of use."""
    train = [r for r in rows if r["date"] < f"{test_month}-01"]
    test = [r for r in rows if r["date"].startswith(test_month)]
    labels = [int(r["frost"]) for r in test]
    out = {"testMonth": test_month, "decision": "keep", "reason": "", "trainNights": len(train),
           "trainFrostNights": sum(int(r["frost"]) for r in train),
           "testNights": len(test), "testFrostNights": sum(labels), "brier": {}, "candidate": None,
           "rule": {"minTrainNights": MIN_TRAIN_NIGHTS, "minTrainFrostNights": MIN_TRAIN_FROST,
                    "minTestNights": MIN_TEST_NIGHTS, "minTestFrostNights": MIN_TEST_FROST, "minGain": MIN_GAIN}}
    if len(test) < MIN_TEST_NIGHTS or sum(labels) < MIN_TEST_FROST:
        out["reason"] = "the test month is too small to judge"
        return out
    scores = {"baseline": brier([baseline(r) for r in test], labels)}
    if current is not None:
        scores["current"] = brier([predict(current, r) for r in test], labels)
    reference = min(scores.values())

    def done(decision: str, reason: str) -> dict:
        if decision == "keep" and scores.get("current", 0.0) > scores["baseline"]:
            decision = "retire"
            reason += "; the model in use did worse this month than the station model's chance, so it is retired"
        out.update(decision=decision, reason=reason, brier={k: round(v, 6) for k, v in scores.items()})
        return out

    if len(train) < MIN_TRAIN_NIGHTS or out["trainFrostNights"] < MIN_TRAIN_FROST:
        return done("keep", "too few earlier nights to fit on")
    try:
        candidate = fit(train)
    except ValueError as err:
        return done("keep", str(err))
    scores["candidate"] = brier([predict(candidate, r) for r in test], labels)
    out["candidate"] = candidate
    if candidate["weights"]["margin"] <= 0:
        return done("keep", "the candidate says a colder forecast means less frost; refused")
    if scores["candidate"] <= reference * (1 - MIN_GAIN):
        return done("promote", "the candidate beat the station model's chance and the model in use")
    return done("keep", "the candidate did not beat the reference on the held-out month")
