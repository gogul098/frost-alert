"""The three hold-out designs, identical to emos-v1's (protocol, "Splits").

LOSO and LOWO follow fit_emos.cross_validate (groups in sorted order). LOSAW follows the loop in
fit_emos.season_strips: stations in download.STATIONS order, winters sorted, train on every night
that is neither that station nor that winter, and the test rows' stored features rounded to
FEATURE_DECIMALS before prediction. season_strips itself writes the deployed model files, so the
loop is repeated here without any file output; reproduce_baseline.py checks that it gives the
published numbers.
"""
from __future__ import annotations

import sys
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import download  # noqa: E402
import fit_emos  # noqa: E402

DESIGNS = ["LOSO", "LOWO", "LOSAW"]


def folds(df: pd.DataFrame, design: str) -> Iterator[tuple[str, np.ndarray, np.ndarray]]:
    """Yield (fold label, train mask, test mask) over df's rows."""
    st, wi = df.station.to_numpy(), df.winter.to_numpy()
    if design == "LOSO":
        for g in sorted(df.station.unique()):
            yield g, st != g, st == g
    elif design == "LOWO":
        for g in sorted(df.winter.unique()):
            yield g, wi != g, wi == g
    elif design == "LOSAW":
        order = [s for s, _, _ in download.STATIONS]
        for sid in order:
            if not (st == sid).any():
                continue
            for w in sorted(df.winter.unique()):
                te = (st == sid) & (wi == w)
                if not te.any():
                    continue
                yield f"{sid}_{w}", (st != sid) & (wi != w), te
    else:
        raise ValueError(design)


def test_rows(df: pd.DataFrame, mask: np.ndarray, design: str) -> pd.DataFrame:
    te = df[mask].copy()
    if design == "LOSAW":   # as season_strips: stored features rounded before prediction
        te[fit_emos.STORED_FEATURES] = te[fit_emos.STORED_FEATURES].round(fit_emos.FEATURE_DECIMALS)
    return te
