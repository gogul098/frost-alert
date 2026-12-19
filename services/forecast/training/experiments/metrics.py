"""Metrics and the paired block bootstrap, as written in the protocol.

Brier skill uses the same reference as emos-v1: each night's training-fold cold rate (`clim`).
Equal alerts: k = the 5 C rule's alert count on the same nights; a model's alerts are its k
highest chances, ties broken by station then date (stable sort on rows ordered by station, date).
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fit_emos  # noqa: E402

AMBER = fit_emos.AMBER          # 0.15
RED = fit_emos.RED              # 0.50
RULE_C = fit_emos.RULE_C        # 5.0
SEED = 20261218
RESAMPLES = 10_000


def subset(pred: pd.DataFrame, name: str) -> pd.DataFrame:
    p = pred.sort_values(["station", "date"], kind="stable")
    return p if name == "all" else p[p.src_gfs == 0]


def brier_parts(d: pd.DataFrame, col: str) -> tuple[float, float]:
    y = d.event.to_numpy(float)
    return float(((d[col].to_numpy() - y) ** 2).mean()), float(((d.clim.to_numpy() - y) ** 2).mean())


def skill(d: pd.DataFrame, col: str) -> float:
    b, ref = brier_parts(d, col)
    return 1 - b / ref


def top_k(d: pd.DataFrame, col: str, k: int) -> np.ndarray:
    order = np.argsort(-d[col].to_numpy(), kind="stable")
    alert = np.zeros(len(d), bool)
    alert[order[:k]] = True
    return alert


def rule_alert(d: pd.DataFrame) -> np.ndarray:
    return d.tmin_fc.to_numpy() <= RULE_C


def rel_bin(d: pd.DataFrame, col: str, lo: float, hi: float) -> dict:
    p, y = d[col].to_numpy(), d.event.to_numpy()
    m = (p >= lo) & (p < hi)
    if not m.any():
        return {"lo": lo, "hi": hi, "nights": 0, "said": None, "happened": None, "gap": None}
    said, hap = float(p[m].mean()), float(y[m].mean())
    return {"lo": lo, "hi": hi, "nights": int(m.sum()), "said": said, "happened": hap, "gap": abs(said - hap)}


def block_ids(d: pd.DataFrame, kind: str) -> np.ndarray:
    if kind == "stationWinter":
        key = d.station.astype(str) + "|" + d.winter.astype(str)
    elif kind == "date":
        key = d.date.astype(str)
    else:
        raise ValueError(kind)
    return pd.factorize(key, sort=True)[0]


@lru_cache(maxsize=16)
def resample_weights(n_blocks: int) -> np.ndarray:
    """(RESAMPLES x n_blocks) counts: how often each block is drawn. Fresh generator from the
    fixed seed, so every comparison on the same nights uses the same draws (paired)."""
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, n_blocks, size=(RESAMPLES, n_blocks))
    w = np.zeros((RESAMPLES, n_blocks))
    np.add.at(w, (np.arange(RESAMPLES)[:, None], idx), 1.0)
    return w


def block_sums(values: np.ndarray, blocks: np.ndarray, n_blocks: int) -> np.ndarray:
    return np.bincount(blocks, weights=values.astype(float), minlength=n_blocks)


def bootstrap_gain(d: pd.DataFrame, col: str, base_col: str, kind: str) -> dict:
    """Skill gain of `col` over `base_col` on resampled blocks: (SSE_base - SSE_cand) / SSE_ref."""
    y = d.event.to_numpy(float)
    blocks = block_ids(d, kind)
    nb = int(blocks.max()) + 1
    w = resample_weights(nb)
    sc = w @ block_sums((d[col].to_numpy() - y) ** 2, blocks, nb)
    sb = w @ block_sums((d[base_col].to_numpy() - y) ** 2, blocks, nb)
    sr = w @ block_sums((d.clim.to_numpy() - y) ** 2, blocks, nb)
    g = (sb - sc) / sr
    return {"blocks": nb, "lower1pct": float(np.quantile(g, 0.01)), "p05": float(np.quantile(g, 0.05)),
            "p95": float(np.quantile(g, 0.95)), "median": float(np.median(g))}


def bootstrap_catch_diff(d: pd.DataFrame, a_cand: np.ndarray, a_base: np.ndarray, a_rule: np.ndarray,
                         kind: str) -> dict:
    """Caught(candidate) - max(caught(emos-v1), caught(rule)) on resampled blocks, alert sets fixed."""
    y = d.event.to_numpy()
    blocks = block_ids(d, kind)
    nb = int(blocks.max()) + 1
    w = resample_weights(nb)
    hc = w @ block_sums(a_cand & (y == 1), blocks, nb)
    hb = w @ block_sums(a_base & (y == 1), blocks, nb)
    hr = w @ block_sums(a_rule & (y == 1), blocks, nb)
    diff = hc - np.maximum(hb, hr)
    return {"p01": float(np.quantile(diff, 0.01)), "p05": float(np.quantile(diff, 0.05)),
            "p95": float(np.quantile(diff, 0.95))}


def subset_metrics(d: pd.DataFrame, col: str, base_col: str = "p_emos") -> dict:
    """All per-row numbers for one model (`col`) on one design's predictions restricted to a subset."""
    y = d.event.to_numpy()
    p = d[col].to_numpy()
    b, ref = brier_parts(d, col)
    tw = int(d.groupby(["station", "winter"]).ngroups)
    a15 = p >= AMBER
    k = int(rule_alert(d).sum())
    a_c, a_b, a_r = top_k(d, col, k), top_k(d, base_col, k), rule_alert(d)
    caught = {"candidate": int((a_c & (y == 1)).sum()), "emos": int((a_b & (y == 1)).sum()),
              "rule": int((a_r & (y == 1)).sum())}
    out = {
        "nights": int(len(d)), "cold": int(y.sum()), "townWinters": tw,
        "brier": b, "brierReference": ref, "brierSkill": 1 - b / ref,
        "gainVsEmos": (1 - b / ref) - skill(d, base_col),
        "auc": fit_emos.auc(y, p) if np.unique(p).size > 1 else None,
        "alertsAt15": int(a15.sum()), "caughtAt15": int((a15 & (y == 1)).sum()),
        "falseAlarmsPerTownWinterAt15": float((a15 & (y == 0)).sum() / tw),
        "equalAlertCount": k, "caughtAtEqualAlerts": caught,
        "equalAlertDiffVsBest": caught["candidate"] - max(caught["emos"], caught["rule"]),
        "reliability": {"bin15to50": rel_bin(d, col, AMBER, RED), "bin50plus": rel_bin(d, col, RED, 1.01),
                        "bin30plus": rel_bin(d, col, 0.30, 1.01)},
        "bootstrap": {},
    }
    if f"mu_{col[2:]}" in d and d[f"mu_{col[2:]}"].notna().all():
        out["maeC"] = float((d[f"mu_{col[2:]}"] - d.obs).abs().mean())
    else:
        out["maeC"] = None
    for kind in ("stationWinter", "date"):
        out["bootstrap"][kind] = {"gain": bootstrap_gain(d, col, base_col, kind),
                                  "equalAlertDiff": bootstrap_catch_diff(d, a_c, a_b, a_r, kind)}
    return out
