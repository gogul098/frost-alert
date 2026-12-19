"""Candidate models C0-C5 (protocol, "What we will test and why"). Settings are the fixed values
written in the protocol; nothing here is tuned. Every model has fit(train DataFrame) and
predict(DataFrame) -> (prob, mu or None, sd or None).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import norm

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fit_emos  # noqa: E402

THR = fit_emos.THR                 # 4.0 C
LAMBDA = fit_emos.LAMBDA           # 0.005
INV_SQRT_PI = 1 / math.sqrt(math.pi)
SEED = 20261218


# ---------------------------------------------------------------- EMOS family (emos-v1, C1, C2)
def _G1(x):
    return x * norm.cdf(x) + norm.pdf(x)


def _G2(x):
    c = norm.cdf(x)
    return x * c * c + 2 * norm.pdf(x) * c - norm.cdf(x * math.sqrt(2)) * INV_SQRT_PI


class EmosX:
    """fit_emos.Emos generalised to other inputs and to a threshold-weighted CRPS.

    loss="crps":   the emos-v1 objective, line for line.
    loss="twcrps": CRPS weighted by 1{z <= t} (Gneiting and Ranjan 2011), t = 8 C:
        twCRPS = sd*[G2(a) - 2*G1(a) + 2*G1(b)] + (t - y'),  y' = min(y, t),
        a = (t - mu)/sd, b = (y' - mu)/sd, G1(x) = x*Phi + phi, G2(x) = x*Phi^2 + 2*phi*Phi - Phi(x*sqrt2)/sqrt(pi)
    """

    def __init__(self, features, sd_features, loss="crps", tw_threshold=8.0, lam=LAMBDA):
        self.features, self.sd_features = list(features), list(sd_features)
        self.loss, self.t, self.lam = loss, tw_threshold, lam

    @property
    def inputs(self) -> list[str]:
        """Mean inputs first, then any spread-only inputs (C1's dpd20); all standardised."""
        return self.features + [f for f in self.sd_features if f not in self.features]

    def fit(self, df: pd.DataFrame) -> EmosX:
        X = df[self.inputs].to_numpy(float)
        self.mean, self.sd = X.mean(0), X.std(0)
        self.sd[self.sd == 0] = 1.0
        Zall = (X - self.mean) / self.sd
        y = df.obs.to_numpy(float)
        p = len(self.features)
        Z = Zall[:, :p]
        sidx = [self.inputs.index(f) for f in self.sd_features]
        Zs = Zall[:, sidx]
        A = np.c_[np.ones(len(y)), Z]
        beta = np.linalg.lstsq(A, y, rcond=None)[0]
        resid_sd = np.std(y - A @ beta)
        theta0 = np.r_[beta, math.log(resid_sd), np.zeros(len(sidx))]
        lam, n, t = self.lam, len(y), self.t
        yc = np.minimum(y, t)

        def obj(th):
            a0, a = th[0], th[1:p + 1]
            b0, b = th[p + 1], th[p + 2:]
            mu = a0 + Z @ a
            s = np.exp(b0 + Zs @ b)
            if self.loss == "crps":
                z = (y - mu) / s
                Phi, phi = norm.cdf(z), norm.pdf(z)
                loss = s * (z * (2 * Phi - 1) + 2 * phi - INV_SQRT_PI)
                dmu = -(2 * Phi - 1)
                deta = s * (2 * phi - INV_SQRT_PI)
            else:
                aa, bb = (t - mu) / s, (yc - mu) / s
                Pa, Pb = norm.cdf(aa), norm.cdf(bb)
                pa, pb = norm.pdf(aa), norm.pdf(bb)
                loss = s * (_G2(aa) - 2 * _G1(aa) + 2 * _G1(bb)) + (t - yc)
                dmu = -Pa * Pa + 2 * Pa - 2 * Pb
                dsig = 2 * pa * Pa - norm.cdf(aa * math.sqrt(2)) * INV_SQRT_PI - 2 * pa + 2 * pb
                deta = s * dsig
            f = loss.mean() + lam * (a @ a + b @ b)
            g = np.empty_like(th)
            g[0] = dmu.mean()
            g[1:p + 1] = Z.T @ dmu / n + 2 * lam * a
            g[p + 1] = deta.mean()
            g[p + 2:] = Zs.T @ deta / n + 2 * lam * b
            return f, g

        res = minimize(obj, theta0, jac=True, method="L-BFGS-B", options={"maxiter": 5000})
        if not res.success:
            raise RuntimeError(res.message)
        self.theta = res.x
        return self

    def predict(self, df: pd.DataFrame):
        p = len(self.features)
        Zall = (df[self.inputs].to_numpy(float) - self.mean) / self.sd
        sidx = [self.inputs.index(f) for f in self.sd_features]
        mu = self.theta[0] + Zall[:, :p] @ self.theta[1:p + 1]
        sd = np.exp(self.theta[p + 1] + Zall[:, sidx] @ self.theta[p + 2:])
        return norm.cdf((THR - mu) / sd), mu, sd

    @property
    def n_params(self) -> int:
        return len(self.theta)


# ---------------------------------------------------------------- logistic models (C0, C3)
def _logloss_fit(X: np.ndarray, y: np.ndarray, penalised: np.ndarray, lam: float) -> np.ndarray:
    """Mean log loss + lam * sum(beta[penalised]^2); X has the intercept column first."""
    n = len(y)

    def obj(b):
        eta = X @ b
        p = expit(eta)
        ll = np.logaddexp(0, eta) - y * eta
        g = X.T @ (p - y) / n + 2 * lam * penalised * b
        return ll.mean() + lam * np.sum(penalised * b * b), g

    res = minimize(obj, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B", options={"maxiter": 5000})
    if not res.success:
        raise RuntimeError(res.message)
    return res.x


class LogisticTmin:
    """C0: P(cold) = logistic(b0 + b1 * tmin_fc), maximum likelihood, two parameters."""

    def fit(self, df):
        x = df.tmin_fc.to_numpy(float)
        self.m, self.s = x.mean(), x.std()
        X = np.c_[np.ones(len(x)), (x - self.m) / self.s]
        self.b = _logloss_fit(X, df.event.to_numpy(float), np.zeros(2), 0.0)
        return self

    def predict(self, df):
        x = (df.tmin_fc.to_numpy(float) - self.m) / self.s
        return expit(self.b[0] + self.b[1] * x), None, None

    n_params = 2


class ExtendedLogistic:
    """C3: extended logistic regression (Messner et al.), thresholds 2..6 C pooled, threshold as a
    predictor: P(T <= q) = logistic(b0 + alpha*(q - 4) + sum_j beta_j z_j). Scored at q = 4.
    L2 penalty 0.005 on the standardised input slopes (not on the intercept or the threshold term)."""

    THRESHOLDS = (2.0, 3.0, 4.0, 5.0, 6.0)

    def __init__(self, features, lam=LAMBDA):
        self.features, self.lam = list(features), lam

    def fit(self, df):
        X = df[self.features].to_numpy(float)
        self.mean, self.sd = X.mean(0), X.std(0)
        self.sd[self.sd == 0] = 1.0
        Z = (X - self.mean) / self.sd
        obs = df.obs.to_numpy(float)
        rows, ys = [], []
        for q in self.THRESHOLDS:
            rows.append(np.c_[np.ones(len(Z)), np.full(len(Z), q - THR), Z])
            ys.append((obs <= q).astype(float))
        Xa, ya = np.vstack(rows), np.concatenate(ys)
        pen = np.r_[0.0, 0.0, np.ones(Z.shape[1])]
        self.b = _logloss_fit(Xa, ya, pen, self.lam)
        return self

    def predict(self, df, q=THR):
        Z = (df[self.features].to_numpy(float) - self.mean) / self.sd
        return expit(self.b[0] + self.b[1] * (q - THR) + Z @ self.b[2:]), None, None

    @property
    def n_params(self) -> int:
        return len(self.b)


# ---------------------------------------------------------------- calibration (C4, C5 + Platt)
def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


class Platt:
    """Two parameters: p' = logistic(A * logit(p) + B), maximum likelihood on out-of-fold predictions."""

    def fit(self, p, y):
        X = np.c_[np.ones(len(p)), _logit(np.asarray(p))]
        self.b = _logloss_fit(X, np.asarray(y, float), np.zeros(2), 0.0)
        return self

    def transform(self, p):
        return expit(self.b[0] + self.b[1] * _logit(np.asarray(p)))

    n_params = 2


class Isotonic12:
    """Isotonic regression (pool-adjacent-violators) on out-of-fold predictions, then the closest
    adjacent levels are merged (weighted mean, which keeps the steps monotone) until at most 12
    steps remain. Prediction is the step whose lower edge is the largest one <= p."""

    MAX_STEPS = 12

    def fit(self, p, y):
        p, y = np.asarray(p, float), np.asarray(y, float)
        order = np.argsort(p, kind="stable")
        p, y = p[order], y[order]
        ux, inv = np.unique(p, return_inverse=True)
        wsum = np.bincount(inv).astype(float)
        ysum = np.bincount(inv, weights=y)
        blocks = []   # [lower edge x, weight, sum y]
        for x, w, s in zip(ux, wsum, ysum, strict=True):
            blocks.append([x, w, s])
            while len(blocks) > 1 and blocks[-2][2] / blocks[-2][1] >= blocks[-1][2] / blocks[-1][1]:
                x2, w2, s2 = blocks.pop()
                blocks[-1][1] += w2
                blocks[-1][2] += s2
        while len(blocks) > self.MAX_STEPS:
            lv = [b[2] / b[1] for b in blocks]
            i = int(np.argmin(np.diff(lv)))
            x2, w2, s2 = blocks.pop(i + 1)
            blocks[i][1] += w2
            blocks[i][2] += s2
        self.edges = np.array([b[0] for b in blocks])
        self.levels = np.array([b[2] / b[1] for b in blocks])
        self.edges[0] = -np.inf
        return self

    def transform(self, p):
        i = np.searchsorted(self.edges, np.asarray(p, float), side="right") - 1
        return self.levels[np.clip(i, 0, len(self.levels) - 1)]

    @property
    def n_params(self) -> int:
        return 2 * len(self.levels)


# ---------------------------------------------------------------- C5: gradient-boosted trees
GBT_PARAMS = {
    "objective": "binary", "max_depth": 2, "num_leaves": 4, "n_estimators": 150,
    "learning_rate": 0.05, "min_child_samples": 40, "subsample": 0.7, "subsample_freq": 1,
    "colsample_bytree": 1.0, "reg_lambda": 0.0, "random_state": SEED, "deterministic": True,
    "force_row_wise": True, "n_jobs": 1, "verbose": -1,
}
DECREASING = ("tmin_fc", "dew20", "wind_night")   # chance may not fall when these fall


class Boosted:
    """C5: LightGBM, logistic loss on the 4 C event, fixed settings, monotone constraints."""

    def __init__(self, features):
        self.features = list(features)

    def fit(self, df):
        import lightgbm as lgb
        mono = [-1 if f in DECREASING else 0 for f in self.features]
        self.model = lgb.LGBMClassifier(**GBT_PARAMS, monotone_constraints=mono)
        self.model.fit(df[self.features].to_numpy(float), df.event.to_numpy(int))
        return self

    def raw(self, df):
        return self.model.predict(df[self.features].to_numpy(float), raw_score=True)

    def predict(self, df):
        return expit(self.raw(df)), None, None

    @property
    def n_params(self) -> int:
        d = self.model.booster_.dump_model()
        return sum(_count_nodes(t["tree_structure"]) for t in d["tree_info"])


def _count_nodes(node) -> int:
    if "leaf_value" in node:
        return 1
    return 2 + _count_nodes(node["left_child"]) + _count_nodes(node["right_child"])   # feature+split, children
