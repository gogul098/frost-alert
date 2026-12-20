"""Fit and validate the Frost Alert EMOS model (Gneiting et al. 2005, non-homogeneous Gaussian
regression fitted by minimum CRPS).

Run after download.py:   .venv/bin/python fit_emos.py

Writes
  ../model/coefficients.json        final model, fitted on all station-nights
  ../model/accuracy.json            out-of-sample scores for the web accuracy page
  ../model/replay/2023-01-16.json   replay of the Jan 2023 frost nights on ~0.25 deg cells
  ../tests/emos_reference.json      NumPy-computed predictions the pure-Python code must match
and prints a text summary (copied into MODEL_RESULTS.md by hand).
"""
from __future__ import annotations

import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
MODEL = HERE.parent / "model"
TESTS = HERE.parent / "tests"
sys.path.insert(0, str(MODEL))
sys.path.insert(0, str(HERE))
import emos  # noqa: E402
import download  # noqa: E402

FEATURES = emos.FEATURES
SD_FEATURES = emos.SD_FEATURES
THR = emos.THRESHOLD_C
# Truth: "synop" = official minimum (03 UTC SYNOP Tn via OGIMET, the same source the live service
# scores against), falling back to Meteostat where a SYNOP minimum is missing; "meteostat" = the
# Meteostat daily minimum (found 2026-12-18 to follow the synoptic air readings, not the
# minimum thermometer). Override with --truth meteostat|synop.
TRUTH_SOURCE = "synop"
if "--truth" in sys.argv:
    TRUTH_SOURCE = sys.argv[sys.argv.index("--truth") + 1]
AMBER, RED = emos.AMBER_LINE, emos.RED_LINE   # band lines live in emos.py only
AMBER_LINES_TESTED = [0.10, 0.15, 0.20]       # evidence table for the amber-line decision
COST_LOSS = 0.1                                # amber action cost / loss avoided (lead's assumption)
LAMBDA = 0.005          # L2 penalty on standardized slopes (fixed before looking at test scores)
RULE_C = 5.0            # baseline rule: alert if forecast night minimum <= 5 C
REL_EDGES = [0.0, 0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0001]
ALPHAS = [0.05, 0.1, 0.2, 0.3]
SELECT_ALPHAS = [0.1, 0.2, 0.3, 0.5]  # correction weights compared by leave-one-winter-out
ALERT_THRESHOLDS = [0.10, 0.15, 0.20, 0.50]
LOOP_ALPHA = 0.1        # fixed a priori for the season strips
SEASON_STATIONS = ["42071", "42101", "42131", "42099", "42123", "42170"]  # the six "candidate" towns
TRUTH_NOTE = ("station minimum at or below 0 C: do not quote. Meteostat shows exactly 0.0 C at Churu "
              "on the nights of 14-16 Jan 2023 where IMD reported about -2.5 C, so values at or "
              "below 0 are not trusted; the cold label (<= 4 C) is unaffected")
HOLDOUT = MODEL / "coefficients_holdout"
STORED_FEATURES = FEATURES + ["precip_night"]
FEATURE_DECIMALS = 6    # features are stored rounded; stored predictions are computed from these
INV_SQRT_PI = 1 / math.sqrt(math.pi)


# ---------------------------------------------------------------- data
def load() -> tuple[pd.DataFrame, dict]:
    df = pd.read_csv(download.RAW / "station_nights.csv", dtype={"station": str})
    df = df.dropna(subset=FEATURES)
    info = {}
    for col in ["obs_tmin_next", "obs_tmin_same"]:
        ok = df.dropna(subset=[col])
        info[col] = {"mae": float((ok.tmin_fc - ok[col]).abs().mean()),
                     "corr": float(np.corrcoef(ok.tmin_fc, ok[col])[0, 1]), "n": int(len(ok))}
    # Meteostat dates its daily minimum by calendar day; the night that starts on the evening of
    # D bottoms out around dawn of D+1. Pick the alignment that matches the forecast best.
    obs_col = min(info, key=lambda c: info[c]["mae"])
    df["meteostat"] = df[obs_col]
    syn_path = download.RAW / "synop_tn.csv"
    cmp = None
    if syn_path.exists():
        syn = pd.read_csv(syn_path, dtype={"station": str}).dropna(subset=["tn"])
        syn = syn.rename(columns={"nightDate": "date", "tn": "synop_tn", "air03": "synop_air03"})
        df = df.merge(syn[["station", "date", "synop_tn", "synop_air03"]], on=["station", "date"], how="left")
        both = df.dropna(subset=["meteostat", "synop_tn"])
        cmp = {"pairs": int(len(both)),
               "meanMeteostatMinusSynopC": float((both.meteostat - both.synop_tn).mean()),
               "medianMeteostatMinusSynopC": float((both.meteostat - both.synop_tn).median()),
               "maeMeteostatVsSynopC": float((both.meteostat - both.synop_tn).abs().mean()),
               "shareMeteostatEqualsAir0830": float((both.meteostat == both.synop_air03).mean()),
               "coldBySynop": int((both.synop_tn <= THR).sum()),
               "coldByMeteostat": int((both.meteostat <= THR).sum()),
               "coldBySynopNotMeteostat": int(((both.synop_tn <= THR) & (both.meteostat > THR)).sum()),
               "coldByMeteostatNotSynop": int(((both.synop_tn > THR) & (both.meteostat <= THR)).sum())}
    if TRUTH_SOURCE == "synop":
        if "synop_tn" not in df:
            raise SystemExit("TRUTH_SOURCE=synop needs data/raw/synop_tn.csv (run fetch_truth.py)")
        df["obs"] = df.synop_tn.fillna(df.meteostat)
        df["truth_source"] = np.where(df.synop_tn.notna(), "synop", "meteostat")
    else:
        df["obs"] = df.meteostat
        df["truth_source"] = "meteostat"
    df = df.dropna(subset=["obs"]).copy()
    df["event"] = (df.obs <= THR).astype(int)
    df["src_gfs"] = (pd.to_datetime(df.date) <= pd.Timestamp(download.GFS_ERA_LAST_NIGHT)).astype(int)
    df = df.sort_values(["station", "date"]).reset_index(drop=True)
    return df, {"alignment": info, "obsColumn": obs_col, "truthSource": TRUTH_SOURCE,
                "truthSourceCounts": df.truth_source.value_counts().to_dict(),
                "meteostatVsSynop": cmp}


# ---------------------------------------------------------------- model
class Emos:
    def __init__(self, lam: float = LAMBDA):
        self.lam = lam

    def _z(self, df: pd.DataFrame) -> np.ndarray:
        return (df[FEATURES].to_numpy(float) - self.mean) / self.sd

    def fit(self, df: pd.DataFrame) -> "Emos":
        X = df[FEATURES].to_numpy(float)
        self.mean, self.sd = X.mean(0), X.std(0)
        self.sd[self.sd == 0] = 1.0
        Z = (X - self.mean) / self.sd
        y = df.obs.to_numpy(float)
        p = len(FEATURES)
        sidx = [FEATURES.index(f) for f in SD_FEATURES]
        Zs = Z[:, sidx]
        # start from OLS
        A = np.c_[np.ones(len(y)), Z]
        beta = np.linalg.lstsq(A, y, rcond=None)[0]
        resid_sd = np.std(y - A @ beta)
        theta0 = np.r_[beta, math.log(resid_sd), np.zeros(len(sidx))]
        lam, n = self.lam, len(y)

        def obj(th):
            a0, a = th[0], th[1:p + 1]
            b0, b = th[p + 1], th[p + 2:]
            mu = a0 + Z @ a
            eta = b0 + Zs @ b
            s = np.exp(eta)
            z = (y - mu) / s
            Phi, phi = norm.cdf(z), norm.pdf(z)
            crps = s * (z * (2 * Phi - 1) + 2 * phi - INV_SQRT_PI)
            f = crps.mean() + lam * (a @ a + b @ b)
            dmu = -(2 * Phi - 1)                    # d crps / d mu
            deta = s * (2 * phi - INV_SQRT_PI)      # d crps / d eta
            g = np.empty_like(th)
            g[0] = dmu.mean()
            g[1:p + 1] = Z.T @ dmu / n + 2 * lam * a
            g[p + 1] = deta.mean()
            g[p + 2:] = Zs.T @ deta / n + 2 * lam * b
            return f, g

        res = minimize(obj, theta0, jac=True, method="L-BFGS-B", options={"maxiter": 5000})
        if not res.success:
            raise RuntimeError(res.message)
        self.theta, self.crps_train = res.x, float(res.fun)
        return self

    def predict(self, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        p = len(FEATURES)
        Z = self._z(df)
        sidx = [FEATURES.index(f) for f in SD_FEATURES]
        mu = self.theta[0] + Z @ self.theta[1:p + 1]
        sd = np.exp(self.theta[p + 1] + Z[:, sidx] @ self.theta[p + 2:])
        prob = norm.cdf((THR - mu) / sd)
        return mu, sd, prob

    def to_json(self, meta: dict) -> dict:
        p = len(FEATURES)
        return {
            "modelVersion": "emos-v1",
            "method": "EMOS / non-homogeneous Gaussian regression, min-CRPS fit "
                      "(Gneiting et al. 2005), L2 penalty on standardized slopes",
            "thresholdC": THR,
            "bands": band_text(), "amberLine": AMBER, "redLine": RED,
            "features": FEATURES,
            "featureMeans": [float(x) for x in self.mean],
            "featureSds": [float(x) for x in self.sd],
            "meanCoefs": {"intercept": float(self.theta[0]),
                          **{f: float(self.theta[1 + i]) for i, f in enumerate(FEATURES)}},
            "sdFeatures": SD_FEATURES,
            "sdCoefs": {"intercept": float(self.theta[p + 1]),
                        **{f: float(self.theta[p + 2 + i]) for i, f in enumerate(SD_FEATURES)}},
            "l2Penalty": self.lam,
            "featureDefinitions": {
                "tmin_fc": "forecast lowest 2 m temperature 18:00-08:00 IST (C)",
                "dew20": "forecast dew point at 20:00 IST (C)",
                "rh20": "forecast relative humidity at 20:00 IST (%)",
                "cloud_night": "mean forecast cloud cover 18:00-08:00 IST (%)",
                "wind_night": "mean forecast 10 m wind 18:00-08:00 IST (km/h)",
                "tmax_day": "forecast highest temperature 08:00-17:00 IST on the evening's date (C)",
                "doy_sin": "sin(2 pi dayOfYear / 365.25) of the evening's date",
                "doy_cos": "cos(2 pi dayOfYear / 365.25)",
                "lat": "latitude (deg)", "lon": "longitude (deg)",
                "elev": "elevation Open-Meteo reports for the point (m)",
            },
            **meta,
        }


# ---------------------------------------------------------------- scores
def auc(y: np.ndarray, s: np.ndarray) -> float | None:
    pos, neg = s[y == 1], s[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return None
    ranks = pd.Series(np.r_[pos, neg]).rank().to_numpy()
    return float((ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def band_text() -> dict:
    return {"green": f"< {AMBER:.0%}", "amber": f"{AMBER:.0%}-{RED:.0%}", "red": f">= {RED:.0%}"}


def alert_stats(y: np.ndarray, alert: np.ndarray) -> dict:
    """hitRate = share of cold nights alerted (catch rate); falseAlarmRatio = share of alerts
    that were not cold nights; falseAlarmRate = share of not-cold nights that got an alert."""
    hits = int((alert & (y == 1)).sum())
    n_alert, n_event, n_non = int(alert.sum()), int(y.sum()), int((y == 0).sum())
    return {"alerts": n_alert, "hits": hits, "events": n_event, "misses": n_event - hits,
            "falseAlarms": n_alert - hits,
            "hitRate": hits / n_event if n_event else None,
            "falseAlarmRatio": (n_alert - hits) / n_alert if n_alert else None,
            "falseAlarmRate": (n_alert - hits) / n_non if n_non else None}


def by_band(y: np.ndarray, p: np.ndarray) -> dict:
    out = {}
    for name, lo, hi in [("green", 0.0, AMBER), ("amber", AMBER, RED), ("red", RED, 1.01)]:
        m = (p >= lo) & (p < hi)
        out[name] = {"nights": int(m.sum()), "coldNights": int(y[m].sum()),
                     "observedFrequency": float(y[m].mean()) if m.any() else None,
                     "meanPredicted": float(p[m].mean()) if m.any() else None}
    return out


def reliability(y: np.ndarray, p: np.ndarray, min_count: int = 5) -> list[dict]:
    bins = []
    for lo, hi in zip(REL_EDGES[:-1], REL_EDGES[1:]):
        m = (p >= lo) & (p < hi)
        bins.append([lo, min(hi, 1.0), m])
    # merge sparse bins into their left neighbour (from the top down)
    merged = []
    for lo, hi, m in bins:
        if merged and (m.sum() < min_count or merged[-1][2].sum() < min_count):
            merged[-1] = [merged[-1][0], hi, merged[-1][2] | m]
        else:
            merged.append([lo, hi, m])
    out = []
    for lo, hi, m in merged:
        if m.sum() == 0:
            continue
        out.append({"binLow": round(lo, 3), "binHigh": round(hi, 3), "count": int(m.sum()),
                    "meanPredicted": float(p[m].mean()), "observedFrequency": float(y[m].mean()),
                    "events": int(y[m].sum())})
    return out


def scores(d: pd.DataFrame, prob_col="prob", mu_col="mu", sd_col="sd") -> dict:
    y = d.event.to_numpy()
    p = d[prob_col].to_numpy()
    mu, sd, obs, raw = d[mu_col].to_numpy(), d[sd_col].to_numpy(), d.obs.to_numpy(), d.tmin_fc.to_numpy()
    z = (obs - mu) / sd
    crps = sd * (z * (2 * norm.cdf(z) - 1) + 2 * norm.pdf(z) - INV_SQRT_PI)
    brier = float(((p - y) ** 2).mean())
    brier_clim = float(((d.clim.to_numpy() - y) ** 2).mean())
    severe = (obs <= 2.0)
    return {
        "n": int(len(d)), "events": int(y.sum()), "eventRate": float(y.mean()),
        "maeRawC": float(np.abs(raw - obs).mean()), "maeEmosC": float(np.abs(mu - obs).mean()),
        "biasRawC": float((raw - obs).mean()), "biasEmosC": float((mu - obs).mean()),
        "within2CRaw": float((np.abs(raw - obs) <= 2).mean()),
        "within2CEmos": float((np.abs(mu - obs) <= 2).mean()),
        "crpsEmosC": float(crps.mean()),
        "brier": brier, "brierClimatology": brier_clim,
        "brierSkill": 1 - brier / brier_clim if brier_clim > 0 else None,
        "auc": auc(y, p), "aucRawForecast": auc(y, -raw),
        "amberOrRed": alert_stats(y, p >= AMBER), "red": alert_stats(y, p >= RED),
        "byThreshold": {f"{t:.2f}": alert_stats(y, p >= t) for t in ALERT_THRESHOLDS},
        "byBand": by_band(y, p),
        "ruleForecastMinLe5": {**alert_stats(y, raw <= RULE_C),
                               "brier": float((((raw <= RULE_C).astype(float) - y) ** 2).mean())},
        "severeNightsLe2C": {"nights": int(severe.sum()),
                             "caughtAmberOrRed": int((severe & (p >= AMBER)).sum()),
                             "caughtRule": int((severe & (raw <= RULE_C)).sum())},
    }


def cross_validate(df: pd.DataFrame, group: str, lam: float = LAMBDA) -> pd.DataFrame:
    parts = []
    for g in sorted(df[group].unique()):
        tr, te = df[df[group] != g], df[df[group] == g].copy()
        m = Emos(lam).fit(tr)
        te["mu"], te["sd"], te["prob"] = m.predict(te)
        te["clim"] = tr.event.mean()
        parts.append(te)
    return pd.concat(parts).sort_values(["station", "date"])


# ---------------------------------------------------------------- loop backtest
def loop_backtest(pred: pd.DataFrame, alpha: float, mode: str, reset_each_winter=True) -> pd.DataFrame:
    """Running per-station bias from earlier morning reports (never the same night).
    mode='temperature': report = observed tmin; mode='yesno': report = observed tmin <= 4 C."""
    out = pred.copy()
    mu_c = np.empty(len(out))
    for st, g in out.groupby("station", sort=False):
        bias, last_winter = 0.0, None
        for i in g.index:
            row = out.loc[i]
            if reset_each_winter and row.winter != last_winter:
                bias, last_winter = 0.0, row.winter
            mu_c[out.index.get_loc(i)] = row.mu + bias
            if mode == "temperature":
                bias = emos.update_bias(bias, row.obs, row.mu, alpha)
            else:
                bias = emos.update_bias_from_report(bias, bool(row.obs <= THR), row.mu, row.sd, alpha)
    out["mu_c"] = mu_c
    out["prob_c"] = norm.cdf((THR - out.mu_c) / out.sd)
    return out


def loop_section(pred: pd.DataFrame, label: str) -> dict:
    base = scores(pred)
    res = {"testedOn": label, "base": pick(base), "variants": []}
    for mode in ["temperature", "yesno"]:
        for a in ALPHAS:
            c = loop_backtest(pred, a, mode)
            s = scores(c, prob_col="prob_c", mu_col="mu_c")
            res["variants"].append({"reports": mode, "alpha": a, **pick(s)})
    return res


def loop_weight_selection(lowo: pd.DataFrame) -> dict:
    """Choose the correction weight on the training winters only (leave-one-winter-out base
    predictions, running correction within each held-out winter). Lowest Brier wins."""
    out = {}
    for mode in ["temperature", "yesno"]:
        by = {}
        for a in SELECT_ALPHAS:
            c = scores(loop_backtest(lowo, a, mode), prob_col="prob_c", mu_col="mu_c")
            by[f"{a:g}"] = {"brier": c["brier"], "brierSkill": c["brierSkill"], "maeEmosC": c["maeEmosC"],
                            "caught": c["amberOrRed"]["hits"], "alerts": c["amberOrRed"]["alerts"]}
        best = min(by, key=lambda k: by[k]["brier"])
        out[mode] = {"byAlpha": by, "chosenAlpha": float(best),
                     "criterion": "lowest Brier score, leave-one-winter-out on the training winters"}
    base = scores(lowo)
    out["base"] = {"brier": base["brier"], "brierSkill": base["brierSkill"], "maeEmosC": base["maeEmosC"]}
    out["note"] = ("Used unchanged for the December 2026 retro test (model/retro/2026-12.json). The season "
                   f"strips and loopBacktest keep alpha {LOOP_ALPHA} for comparability.")
    return out


def loop_verdict(loop: dict) -> str:
    b = loop["base"]
    v = next(x for x in loop["variants"] if x["reports"] == "temperature" and x["alpha"] == LOOP_ALPHA)
    y = next(x for x in loop["variants"] if x["reports"] == "yesno" and x["alpha"] == LOOP_ALPHA)
    def ch(a, c, k):
        return f"{k} {a[k]:.4f} -> {c[k]:.4f}"
    return (f"Leave-one-station-out, alpha {LOOP_ALPHA}: with temperature reports "
            f"{ch(b, v, 'maeEmosC')}, {ch(b, v, 'brier')}; with yes/no frost reports "
            f"{ch(b, y, 'maeEmosC')}, {ch(b, y, 'brier')} (lower is better).")


def pick(s: dict) -> dict:
    return {k: s[k] for k in ["maeEmosC", "brier", "brierSkill", "auc", "crpsEmosC"]} | {
        "amberOrRedHitRate": s["amberOrRed"]["hitRate"],
        "amberOrRedFalseAlarmRatio": s["amberOrRed"]["falseAlarmRatio"],
        "amberOrRedAlerts": s["amberOrRed"]["alerts"]}


# ---------------------------------------------------------------- season strips ("winter test")
def season_strips(df: pd.DataFrame) -> tuple[list[dict], pd.DataFrame]:
    """For each candidate station and each winter: fit WITHOUT that station AND without that
    winter, then predict every night of it. Adds the morning-report corrected probability, where
    the correction for a night uses only that station's earlier nights of the same winter.

    Each night row carries the exact `features` used and the correction applied, and each winter
    names its held-out coefficient file (path relative to services/forecast/model/), so
    emos.predict(row.features, coeffs, bias_c=...) reproduces the stored numbers."""
    (MODEL / "season").mkdir(exist_ok=True)
    HOLDOUT.mkdir(exist_ok=True)
    summary, allp = [], []
    index = []
    for sid in [x[0] for x in download.STATIONS]:
        st = df[df.station == sid]
        if st.empty:
            continue
        name = st.name.iloc[0]
        slug = name.lower().replace(" ", "-")
        winters_out = []
        for w in sorted(df.winter.unique()):
            te = st[st.winter == w].copy()
            if te.empty:
                continue
            te[STORED_FEATURES] = te[STORED_FEATURES].round(FEATURE_DECIMALS)
            train = df[(df.station != sid) & (df.winter != w)]
            m = Emos().fit(train)
            coef_ref = f"{HOLDOUT.name}/{slug}_{w}.json"
            cj = m.to_json({"modelVersion": f"emos-v1-holdout-{slug}-{w}",
                            "excludedStation": sid, "excludedStationName": name,
                            "excludedWinter": w, "trainingRows": int(len(train)),
                            "trainingColdNights": int(train.event.sum()),
                            "purpose": f"season strip for {name} {w}: fitted without this "
                                       "station and without this winter"})
            (MODEL / coef_ref).write_text(json.dumps(cj, indent=1) + "\n")
            te["mu"], te["sd"], te["prob"] = m.predict(te)
            te["clim"] = train.event.mean()
            ct = loop_backtest(te, LOOP_ALPHA, "temperature")
            cy = loop_backtest(te, LOOP_ALPHA, "yesno")
            te["prob_ct"], te["mu_ct"] = ct.prob_c.values, ct.mu_c.values
            te["prob_cy"], te["mu_cy"] = cy.prob_c.values, cy.mu_c.values
            allp.append(te)
            nights = []
            for row in te.itertuples():
                feats = {k: (int(getattr(row, k)) if k == "src_gfs" else float(getattr(row, k)))
                         for k in STORED_FEATURES}
                pp = emos.predict(feats, cj)  # pure Python, from the stored features
                pt = emos.predict(feats, cj, bias_c=row.mu_ct - row.mu)
                py = emos.predict(feats, cj, bias_c=row.mu_cy - row.mu)
                assert abs(pp["frostProb"] - row.prob) < 1e-9
                nights.append({
                    "date": row.date, "forecastTminC": round(row.tmin_fc, 2),
                    "predictedTminC": round(pp["tminC"], 4), "sdC": round(pp["sdC"], 4),
                    "frostProb": round(pp["frostProb"], 6), "band": pp["band"],
                    "observedTminC": round(row.obs, 1), "frostObserved": bool(row.event),
                    "simpleRuleAlert": bool(row.tmin_fc <= RULE_C),
                    "biasTempReportsC": round(row.mu_ct - row.mu, 8),
                    "frostProbCorrectedTempReports": round(pt["frostProb"], 6),
                    "bandCorrectedTempReports": pt["band"],
                    "biasYesNoReportsC": round(row.mu_cy - row.mu, 8),
                    "frostProbCorrectedYesNoReports": round(py["frostProb"], 6),
                    "bandCorrectedYesNoReports": py["band"],
                    "forecastFromGfsEra": bool(row.src_gfs),
                    "features": feats,
                    "truthSource": row.truth_source,
                    "truthQuotable": bool(row.truth_source == "synop" or row.obs > 0.0),
                })
                if not nights[-1]["truthQuotable"]:
                    nights[-1]["truthNote"] = TRUTH_NOTE
            sc = scores(te)
            sct = scores(te.assign(prob=te.prob_ct, mu=te.mu_ct))
            scy = scores(te.assign(prob=te.prob_cy, mu=te.mu_cy))
            info = {"winter": w, "coefficients": coef_ref,
                    "nights": sc["n"], "coldNights": sc["events"],
                    "maeRawC": sc["maeRawC"], "maeEmosC": sc["maeEmosC"],
                    "brier": sc["brier"], "brierClimatology": sc["brierClimatology"],
                    "amberOrRed": sc["amberOrRed"], "red": sc["red"],
                    "rule": sc["ruleForecastMinLe5"], "byBand": sc["byBand"],
                    "withTempReports": {"maeEmosC": sct["maeEmosC"], "brier": sct["brier"],
                                        "amberOrRed": sct["amberOrRed"], "byBand": sct["byBand"]},
                    "withYesNoReports": {"maeEmosC": scy["maeEmosC"], "brier": scy["brier"],
                                         "amberOrRed": scy["amberOrRed"], "byBand": scy["byBand"]},
                    "forecastSource": source_label(te)}
            winters_out.append({**r(info, 4), "nightsDetail": nights})
            summary.append({"station": sid, "name": name, **info})
        out = {"station": sid, "name": name, "state": st.state.iloc[0],
               "lat": float(st.lat.iloc[0]), "lon": float(st.lon.iloc[0]),
               "modelVersion": "emos-v1",
               "method": "each winter predicted by a model fitted WITHOUT this station and WITHOUT "
                         "that winter (its file is winters[].coefficients, relative to "
                         "services/forecast/model/); corrected probabilities add the row's bias "
                         "(biasTempReportsC / biasYesNoReportsC) to the mean, learned only from "
                         f"earlier nights' observed minimum (alpha={LOOP_ALPHA}, reset each winter) "
                         "as stand-in morning reports. Reproduce a row with "
                         "emos.predict(row.features, coeffs, bias_c=...)",
               "thresholdC": THR, "ruleC": RULE_C, "winters": winters_out}
        # the six candidate towns stay in season/ (the runtime reads that folder); the other 14
        # towns go to season_extra/ with the same schema, so nothing the runtime globs changes
        folder = "season" if sid in SEASON_STATIONS else "season_extra"
        (MODEL / folder).mkdir(exist_ok=True)
        (MODEL / folder / f"{slug}.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")
        index.append(index_entry(sid, name, st, f"{folder}/{slug}.json", winters_out))
    write_index(index)
    return summary, pd.concat(allp)


def source_label(te: pd.DataFrame) -> str:
    if te.src_gfs.min() == 1:
        return "GFS era (archived best_match = GFS)"
    if te.src_gfs.max() == 0:
        return "current best_match blend"
    return "mixed: GFS era to 28 Dec 2023, current best_match blend from 20 Jan 2024"


def index_entry(sid, name, st, file, winters_out) -> dict:
    ws = []
    for w in winters_out:
        a = w["amberOrRed"]
        ws.append({"winter": w["winter"], "nights": w["nights"], "coldNights": w["coldNights"],
                   "caught": a["hits"], "missed": a["misses"], "alerts": a["alerts"],
                   "falseAlarms": a["falseAlarms"], "ruleCaught": w["rule"]["hits"],
                   "ruleAlerts": w["rule"]["alerts"], "forecastSource": w["forecastSource"]})
    with_cold = [x for x in ws if x["coldNights"] > 0]
    worst = (min(with_cold, key=lambda x: (x["caught"] / x["coldNights"], -x["missed"]))["winter"]
             if with_cold else None)
    tot = {k: sum(x[k] for x in ws) for k in ("nights", "coldNights", "caught", "missed",
                                              "alerts", "falseAlarms", "ruleCaught", "ruleAlerts")}
    return {"station": sid, "town": name, "state": st.state.iloc[0], "lat": float(st.lat.iloc[0]),
            "lon": float(st.lon.iloc[0]), "file": file,
            "cellId": emos.cell_id(float(st.lat.iloc[0]), float(st.lon.iloc[0])), "winters": ws,
            "worstWinter": worst, "totals": tot}


def write_index(index: list[dict]) -> None:
    winters = sorted({w["winter"] for e in index for w in e["winters"]})
    by_w = []
    for wn in winters:
        rows = [w for e in index for w in e["winters"] if w["winter"] == wn]
        t = {k: sum(x[k] for x in rows) for k in ("nights", "coldNights", "caught", "missed",
                                                  "alerts", "falseAlarms", "ruleCaught", "ruleAlerts")}
        by_w.append({"winter": wn, "towns": len(rows), **t})
    worst = min((x for x in by_w if x["coldNights"]), key=lambda x: x["caught"] / x["coldNights"])
    tot = {k: sum(x[k] for x in by_w) for k in ("nights", "coldNights", "caught", "missed",
                                                "alerts", "falseAlarms", "ruleCaught", "ruleAlerts")}
    out = {"modelVersion": "emos-v1", "amberLine": AMBER, "redLine": RED, "thresholdC": THR,
           "method": "every town-winter scored by a model fitted without that town and without "
                     "that winter; caught/missed/alerts/falseAlarms at the amber line (amber or red)",
           "files": "season/ holds the six candidate towns, season_extra/ the other 14 (same schema). "
                    "New Delhi Palam and New Delhi Safdarjung fall in the same 0.25 deg area 28.50_77.00.",
           "towns": index, "byWinter": by_w, "worstWinterOverall": worst["winter"],
           "totals": {"townWinters": sum(len(e["winters"]) for e in index), **tot}}
    (MODEL / "season_index.json").write_text(json.dumps(r(out, 4), indent=1) + "\n")


# ---------------------------------------------------------------- band-line evidence
def band_line_evidence(pred: pd.DataFrame) -> dict:
    y = pred.event.to_numpy()
    p = pred.prob.to_numpy()
    raw = pred.tmin_fc.to_numpy()
    tw = int(pred.groupby(["station", "winter"]).ngroups)

    def row(alert, label):
        a = alert_stats(y, alert)
        return {"line": label, "caught": a["hits"], "coldNights": a["events"], "missed": a["misses"],
                "alerts": a["alerts"], "falseAlarms": a["falseAlarms"], "hitRate": a["hitRate"],
                "falseAlarmRatio": a["falseAlarmRatio"],
                "alertsPerTownWinter": a["alerts"] / tw, "falseAlarmsPerTownWinter": a["falseAlarms"] / tw,
                "missedPerTownWinter": a["misses"] / tw,
                "expensePerTownWinter": (COST_LOSS * a["alerts"] + a["misses"]) / tw}
    def amber_band(t):
        m = (p >= t) & (p < RED)
        return {"amberLine": t, "amberBandNights": int(m.sum()), "amberBandCold": int(y[m].sum()),
                "amberBandColdRate": float(y[m].mean()) if m.any() else None}
    rows = [row(p >= t, f"amber {t:.0%} (red {RED:.0%})") | amber_band(t) for t in AMBER_LINES_TESTED]
    rule = row(raw <= RULE_C, f"rule: forecast minimum <= {RULE_C:g} C")
    k = rule["alerts"]
    order = np.argsort(-p, kind="stable")
    eq = {"alerts": k, "caught": int(y[order[:k]].sum()), "impliedLine": float(p[order[k - 1]]),
          "ruleCaught": rule["caught"]}
    best = min(rows + [rule], key=lambda x: x["expensePerTownWinter"])
    return {"townWinters": tw, "nights": int(len(y)), "lines": rows, "rule": rule,
            "equalAlertsWithRule": eq, "lowestExpense": best["line"]}


def amber_line_decision(sec: dict) -> dict:
    """The written rule (MODEL_CARD.md, "Band lines and the written rule"), applied in order 10%, 15%, 20%:
    adopt a line if, on today's forecast source, false alarms stay at or under 4 per town per
    winter (unseen stations AND unseen winters) and amber nights turn cold at least 1 time in 8
    on unseen winters (today's source). Else try the next line; 20% is the fallback."""
    checks = []
    for i, t in enumerate(AMBER_LINES_TESTED):
        lo = sec["leaveOneStationOut"]["currentSourceOnly"]["lines"][i]
        lw = sec["leaveOneWinterOut"]["currentSourceOnly"]["lines"][i]
        fa_ok = max(lo["falseAlarmsPerTownWinter"], lw["falseAlarmsPerTownWinter"]) <= 4.0
        rate = lw["amberBandColdRate"]
        cold_ok = rate is not None and rate >= 1 / 8
        checks.append({"amberLine": t, "falseAlarmsPerTownWinterUnseenStations": lo["falseAlarmsPerTownWinter"],
                       "falseAlarmsPerTownWinterUnseenWinters": lw["falseAlarmsPerTownWinter"],
                       "amberColdRateUnseenWinters": rate,
                       "amberNightsUnseenWinters": lw["amberBandNights"],
                       "amberColdUnseenWinters": lw["amberBandCold"],
                       "falseAlarmsOk": fa_ok, "amberColdOk": cold_ok, "passes": fa_ok and cold_ok})
    chosen = next((c["amberLine"] for c in checks if c["passes"]), AMBER_LINES_TESTED[-1])
    return {"rule": "adopt the lowest of 10/15/20% where, on today's forecast source, false alarms "
                    "<= 4 per town per winter and amber nights turn cold >= 1 in 8 on unseen winters; "
                    "else 20%", "checks": checks, "ruleChooses": chosen, "inUse": AMBER}


def band_line_section(loso, lowo, strip_all) -> dict:
    sec = {"note": f"red fixed at {RED:.0%}; amber line varied. expensePerTownWinter = "
                   f"({COST_LOSS:g} x alerts + missed cold nights) / town-winters, in units of one "
                   "avoided loss, assuming the amber action costs about a tenth of the loss.",
           "costLossRule": f"For a calibrated chance, acting pays when chance > cost/loss = {COST_LOSS:g}, "
                           f"so a cost/loss rule picks the {COST_LOSS:.0%} amber line.",
           "currentAmberLine": AMBER}
    for lab, d in [("leaveOneStationOut", loso), ("leaveOneWinterOut", lowo),
                   ("leaveOneStationAndWinterOut", strip_all)]:
        sec[lab] = {"allNights": band_line_evidence(d),
                    "currentSourceOnly": band_line_evidence(d[d.src_gfs == 0])}
    sec["decision"] = amber_line_decision(sec)
    return sec


def truth_check(df: pd.DataFrame, meta: dict) -> dict:
    m = df.meteostat
    z = df[m == 0.0]
    neg = df[m < 0.0]
    return {"note": "Meteostat bulk daily CSV is read as-is (pandas, no clipping; negatives such as "
                    "Sri Ganganagar -0.6 C come through). Churu shows exactly 0.0 C on the mornings "
                    "of 15-17 Jan 2023 in the raw source file and in Meteostat's hourly data. The "
                    "official SYNOP minimum group (OGIMET) for those mornings says -2.5, -2.5 and "
                    "-2.7 C, and the 08:30 IST air reading was 0.0 C: Meteostat's daily minimum "
                    "follows the synoptic air readings, not the minimum thermometer. The model is "
                    "therefore trained on the official SYNOP minimum where it exists "
                    f"(truthSource = {TRUTH_SOURCE}). Rule: quote no MeteoStat-only value at or "
                    "below 0 C.",
            "truthSource": TRUTH_SOURCE, "truthSourceCounts": meta.get("truthSourceCounts"),
            "synopComparison": meta.get("meteostatVsSynop"),
            "nightsExactlyZero": int(len(z)), "nightsBelowZero": int(len(neg)),
            "rows": [{"station": x.station, "town": x.name, "eveningDate": x.date,
                      "obs": float(x.meteostat),
                      "synopTn": None if pd.isna(getattr(x, "synop_tn", np.nan)) else float(x.synop_tn)}
                     for x in pd.concat([z, neg]).itertuples()],
            "maxEffectOnMaeAllNightsC": float(len(z) * 2.7 / len(df)),
            "maxEffectOnMaeChuruC": float(len(z) * 2.7 / max(1, int((df.station == "42170").sum())))}


def lowo_table(lowo: pd.DataFrame) -> list[dict]:
    out = []
    for w, g in lowo.groupby("winter"):
        y, p, raw = g.event.to_numpy(), g.prob.to_numpy(), g.tmin_fc.to_numpy()
        a, rd, ru = alert_stats(y, p >= AMBER), alert_stats(y, p >= RED), alert_stats(y, raw <= RULE_C)
        out.append({"winter": w, "nights": int(len(g)), "towns": int(g.station.nunique()),
                    "coldNights": a["events"], "caught": a["hits"], "missed": a["misses"],
                    "alerts": a["alerts"], "falseAlarms": a["falseAlarms"],
                    "redAlerts": rd["alerts"], "redCaught": rd["hits"],
                    "ruleCaught": ru["hits"], "ruleAlerts": ru["alerts"],
                    "byAmberLine": {f"{t:.2f}": {k: v for k, v in alert_stats(y, p >= t).items()
                                                 if k in ("hits", "alerts", "falseAlarms", "misses")}
                                    for t in AMBER_LINES_TESTED},
                    "forecastSource": source_label(g)})
    return out


def hero_candidates(strip_pred: pd.DataFrame, winter: str = "2025-26", n: int = 5) -> list[dict]:
    c = strip_pred[(strip_pred.winter == winter) & (strip_pred.prob >= RED) & (strip_pred.event == 1)
                   & (strip_pred.obs > 0) & (strip_pred.src_gfs == 0)].copy()
    c["ruleAlert"] = c.tmin_fc <= RULE_C
    c = c.sort_values(["ruleAlert", "obs", "prob"], ascending=[True, True, False])
    return [hero_row(x) for x in c.head(n).itertuples()]


def hero_row(x) -> dict:
    return {"station": x.station, "town": x.name, "eveningDate": x.date,
            "morningDate": (date.fromisoformat(x.date) + timedelta(days=1)).isoformat(),
            "frostProb": float(x.prob), "band": emos.band_for(x.prob),
            "forecastTminC": float(x.tmin_fc), "predictedTminC": float(x.mu),
            "observedTminC": float(x.obs), "simpleRuleAlert": bool(x.tmin_fc <= RULE_C),
            "forecastSource": "current best_match blend (previous-day run)" if x.src_gfs == 0
            else "GFS era archive",
            "scoredBy": f"model fitted without {x.name} and without winter {x.winter}"}


# ---------------------------------------------------------------- replay
def build_replay(model_json: dict, df_meta: dict, unseen_json: dict, unseen_ref: str,
                 df: pd.DataFrame | None = None) -> dict:
    """Primary stored predictions use the model fitted WITHOUT winter 2022-23 (`unseen_ref`,
    named in the top-level `coefficients`); `mainModel` per night is the final model."""
    nights = ["2023-01-15", "2023-01-16", "2023-01-17", "2023-01-18"]
    cells = []
    for c in download.replay_cells():
        resp, aux = download.fetch_replay_cell(c)
        per = []
        for nd in nights:
            f = emos.night_features(resp["hourly"], nd, c["lat"], c["lon"], resp["elevation"],
                                    src_gfs=int(date.fromisoformat(nd) <= download.GFS_ERA_LAST_NIGHT))
            if f is None:
                continue
            f = {k: (int(v) if k == "src_gfs" else round(float(v), FEATURE_DECIMALS))
                 for k, v in f.items()}
            u = emos.predict(f, unseen_json)
            p = emos.predict(f, model_json)
            per.append({"date": nd, "features": f,
                        "tminC": round(u["tminC"], 4), "sdC": round(u["sdC"], 4),
                        "frostProb": round(u["frostProb"], 6), "band": u["band"],
                        "mainModel": {"tminC": round(p["tminC"], 4), "sdC": round(p["sdC"], 4),
                                      "frostProb": round(p["frostProb"], 6), "band": p["band"]},
                        "rainOrCloudyNight": emos.rain_or_cloudy_night(f)})
        cells.append({"cellId": c["cellId"], "lat": c["lat"], "lon": c["lon"], "towns": c["towns"],
                      "elevationM": resp["elevation"], "auxSource": aux, "nights": per})
    summary, summary_main = {}, {}
    for nd in nights:
        cnt = {"red": 0, "amber": 0, "green": 0}
        cnt_m = {"red": 0, "amber": 0, "green": 0}
        for c in cells:
            for n in c["nights"]:
                if n["date"] == nd:
                    cnt[n["band"]] += 1
                    cnt_m[n["mainModel"]["band"]] += 1
        summary[nd], summary_main[nd] = cnt, cnt_m
    # what the stations in the area actually measured (truth), for the demo narrative
    truth = []
    obs_shift = 1 if df_meta["obsColumn"] == "obs_tmin_next" else 0
    for sid, name, state in download.STATIONS:
        if state not in ("PB", "HR", "RJ", "CH", "DL"):
            continue
        t = download.read_meteostat(sid).set_index("date")["tmin"]
        vals = {nd: (None if pd.isna(v := t.get(pd.Timestamp(date.fromisoformat(nd)
                                                             + timedelta(days=obs_shift))))
                     else float(v)) for nd in nights}
        src = {nd: "meteostat" for nd in nights}
        if df is not None:  # use the training truth (official SYNOP minimum where available)
            g = df[(df.station == sid) & (df.date.isin(nights))].set_index("date")
            for nd in nights:
                if nd in g.index:
                    vals[nd], src[nd] = float(g.loc[nd, "obs"]), g.loc[nd, "truth_source"]
        entry = {"station": sid, "name": name, "state": state, "observedTminC": vals,
                 "truthSource": src}
        if any(v is not None and v <= 0.0 and src[nd] != "synop" for nd, v in vals.items()):
            entry["truthNote"] = TRUTH_NOTE
        truth.append(entry)
    return {
        "date": "2023-01-16", "nights": nights, "modelVersion": model_json["modelVersion"],
        "source": "replay",
        "forecastSource": "Open-Meteo previous-runs API, temperature_2m_previous_day1 (run made the "
                          "day before); dew point/humidity/cloud/wind/precipitation from the Open-Meteo "
                          "historical-forecast API because the previous-day archive for those starts "
                          "in early 2024",
        "cellIdRule": "lat/lon floored to 0.25 deg; forecast taken at cell centre (floor + 0.125)",
        "coefficients": unseen_ref,
        "coefficientsNote": "path relative to services/forecast/model/. The stored tminC, sdC, "
                            "frostProb and band of every night = emos.predict(features, that file): "
                            "a model fitted WITHOUT winter 2022-23, so these nights are unseen. "
                            "nights[].mainModel = the same features scored by coefficients.json "
                            "(fitted on all winters, which has seen these nights).",
        "mainModelCoefficients": "coefficients.json",
        "bandCounts": summary,
        "bandCountsMainModel": summary_main,
        "stationTruth": truth,
        "cells": cells,
    }


# ---------------------------------------------------------------- main
def r(x, k=3):
    if isinstance(x, float):
        return round(x, k)
    if isinstance(x, dict):
        return {a: r(b, k) for a, b in x.items()}
    if isinstance(x, list):
        return [r(b, k) for b in x]
    return x


def truth_summary(df: pd.DataFrame, loso: pd.DataFrame, lowo: pd.DataFrame) -> dict:
    """Headline scores of one fit, for comparing truth sources (same designs, same lines)."""
    def one(s):
        return {"brierSkill": s["brierSkill"], "brier": s["brier"], "auc": s["auc"],
                "byBand": s["byBand"], "amberOrRed": s["amberOrRed"],
                "rule": s["ruleForecastMinLe5"]}
    return {"truthSource": TRUTH_SOURCE, "amberLine": AMBER, "redLine": RED,
            "stationNights": int(len(df)), "coldNights": int(df.event.sum()),
            "coldNightsByWinter": {w: int(g.event.sum()) for w, g in df.groupby("winter")},
            "leaveOneStationOut": one(scores(loso)), "leaveOneWinterOut": one(scores(lowo)),
            "currentSourceLeaveOneStationOut": one(scores(loso[loso.src_gfs == 0])),
            "note": "each fit is scored against its own truth, so the two are not strictly comparable"}


def main() -> None:
    df, meta = load()
    print("truth alignment:", json.dumps(meta, indent=1))
    print(f"rows {len(df)}, events {df.event.sum()} ({df.event.mean():.3%})")
    print(df.groupby("winter").agg(n=("event", "size"), ev=("event", "sum")))

    loso = cross_validate(df, "station")
    lowo = cross_validate(df, "winter")
    s_loso, s_lowo = scores(loso), scores(lowo)
    if "--summary-out" in sys.argv:
        # comparison mode: write only a small summary file, touch no model file
        out = Path(sys.argv[sys.argv.index("--summary-out") + 1])
        out.write_text(json.dumps(r(truth_summary(df, loso, lowo), 4), indent=1) + "\n")
        print(f"wrote {out}")
        return
    per_winter = {w: scores(g) for w, g in lowo.groupby("winter")}

    # sensitivity: penalty, and the clean previous-day-only winters
    sens = {}
    for lam in [0.0, 0.05]:
        sens[f"lambda={lam}"] = pick(scores(cross_validate(df, "station", lam)))
    clean = df[df.aux_source == "previous_day1"]
    clean_cv = cross_validate(clean, "winter")
    sens["cleanWintersOnly_trainOneTestOther"] = pick(scores(clean_cv)) | {
        "n": int(len(clean_cv)), "events": int(clean_cv.event.sum())}

    per_station = []
    for st, g in loso.groupby("station"):
        s = scores(g)
        per_station.append({"station": st, "name": g.name.iloc[0], "state": g.state.iloc[0],
                            "lat": float(g.lat.iloc[0]), "lon": float(g.lon.iloc[0]),
                            "nights": s["n"], "coldNights": s["events"],
                            "maeRawC": s["maeRawC"], "maeEmosC": s["maeEmosC"],
                            "biasRawC": s["biasRawC"], "biasEmosC": s["biasEmosC"]})

    loop = {"note": "Station-observed minimum on past nights stands in for farmers' morning reports. "
                    "Base model = leave-one-station-out predictions (the station is new to the model). "
                    "Correction for a night uses only reports from earlier nights; reset each winter.",
            **loop_section(loso, "leave-one-station-out")}

    strips_all, strip_all = season_strips(df)
    strips = [x for x in strips_all if x["station"] in SEASON_STATIONS]
    strip_pred = strip_all[strip_all.station.isin(SEASON_STATIONS)]
    sp, sa = scores(strip_pred), scores(strip_all)
    loop["allStrips"] = {
        "testedOn": "leave-one-station-and-winter-out, all 20 stations x 4 winters",
        "alpha": LOOP_ALPHA, "base": pick(sa),
        "temperatureReports": pick(scores(strip_all.assign(prob=strip_all.prob_ct, mu=strip_all.mu_ct))),
        "yesNoReports": pick(scores(strip_all.assign(prob=strip_all.prob_cy, mu=strip_all.mu_cy))),
    }
    loop["seasonStrips"] = {
        "testedOn": "leave-one-station-and-winter-out, candidate stations " + ", ".join(SEASON_STATIONS),
        "alpha": LOOP_ALPHA, "base": pick(sp),
        "temperatureReports": pick(scores(strip_pred.assign(prob=strip_pred.prob_ct, mu=strip_pred.mu_ct))),
        "yesNoReports": pick(scores(strip_pred.assign(prob=strip_pred.prob_cy, mu=strip_pred.mu_cy))),
    }
    cur = {}
    for mode in ["temperature", "yesno"]:
        c = loop_backtest(loso, LOOP_ALPHA, mode)
        c = c[c.src_gfs == 0]
        cur[mode] = pick(scores(c, prob_col="prob_c", mu_col="mu_c"))
    loop["currentSourceOnly"] = {"alpha": LOOP_ALPHA, "base": pick(scores(loso[loso.src_gfs == 0])),
                                 "temperatureReports": cur["temperature"], "yesNoReports": cur["yesno"]}
    loop["plainVerdict"] = loop_verdict(loop)

    final = Emos().fit(df)
    stations = [{"station": s, "name": n, "state": st} for s, n, st in download.STATIONS]
    winters = sorted(df.winter.unique())
    coef = final.to_json({
        "trainingPeriod": f"nights 1 Dec - end Feb, winters {winters[0]} to {winters[-1]}",
        "trainingRows": int(len(df)), "trainingColdNights": int(df.event.sum()),
        "stations": stations,
        "truth": ("official station minimum: 03 UTC SYNOP Tn via OGIMET, Meteostat daily minimum "
                  f"({meta['obsColumn']} alignment) where SYNOP is missing" if TRUTH_SOURCE == "synop"
                  else f"Meteostat daily station minimum ({meta['obsColumn']} alignment)"),
        "truthSource": TRUTH_SOURCE,
        "forecast": "Open-Meteo previous-runs API, best_match, *_previous_day1; non-temperature "
                    "variables for 2022-23 and 2023-24 from the historical-forecast API",
        "liveInput": "deterministic https://api.open-meteo.com/v1/forecast (best_match), same hourly "
                     "variables, Asia/Kolkata; see emos.features_from_forecast",
        "fittedOn": date.today().isoformat(),
    })
    (MODEL / "coefficients.json").write_text(json.dumps(coef, indent=1) + "\n")

    # reference predictions for the pure-Python unit test
    sample = df.sample(60, random_state=1)
    sample = pd.concat([sample, df[df.event == 1].sample(20, random_state=2)])
    mu, sd, pr = final.predict(sample)
    ref = [{"features": {k: float(row[k]) for k in FEATURES}, "tminC": float(m), "sdC": float(s),
            "frostProb": float(p)} for (_, row), m, s, p in zip(sample.iterrows(), mu, sd, pr)]
    TESTS.mkdir(exist_ok=True)
    (TESTS / "emos_reference.json").write_text(json.dumps(ref) + "\n")

    acc = {
        "modelVersion": "emos-v1",
        "generatedOn": date.today().isoformat(),
        "event": "station air minimum <= 4.0 C (Meteostat, ~1.5-2 m above ground)",
        "data": {"stations": len(stations), "winters": winters, "stationNights": int(len(df)),
                 "coldNights": int(df.event.sum()), "coldNightRate": float(df.event.mean()),
                 "coldNightsByWinter": {w: int(g.event.sum()) for w, g in df.groupby("winter")}},
        "bands": band_text(), "amberLine": AMBER, "redLine": RED,
        "regenerate": "edit AMBER_LINE / RED_LINE in model/emos.py, then run "
                      "`cd services/forecast/training && .venv/bin/python fit_emos.py`",
        "leaveOneStationOut": s_loso,
        "leaveOneWinterOut": s_lowo,
        "currentForecastSourceOnly": {
            "note": "Only nights whose archived forecast is the current best_match blend (from "
                    "20 Jan 2024 on), i.e. the same source the live service uses. Raw forecasts "
                    "from the GFS era were ~2.4 C too warm, which flatters the all-nights MAE gain.",
            "leaveOneStationOut": scores(loso[loso.src_gfs == 0]),
            "leaveOneWinterOut": scores(lowo[lowo.src_gfs == 0])},
        "leaveOneWinterOutByWinter": {w: pick(s) | {"n": s["n"], "events": s["events"],
                                                    "maeRawC": s["maeRawC"]}
                                      for w, s in per_winter.items()},
        "reliabilityLeaveOneStationOut": reliability(loso.event.to_numpy(), loso.prob.to_numpy()),
        "reliabilityLeaveOneWinterOut": reliability(lowo.event.to_numpy(), lowo.prob.to_numpy()),
        "perStationLeaveOneStationOut": per_station,
        "sensitivity": sens,
        "loopBacktest": loop,
        "seasonStripSummary": strips,
        "leaveOneStationAndWinterOutCandidates": pick(sp) | {
            "n": sp["n"], "events": sp["events"], "maeRawC": sp["maeRawC"],
            "byBand": sp["byBand"], "byThreshold": sp["byThreshold"],
            "rule": sp["ruleForecastMinLe5"]},
        "leaveOneStationAndWinterOutAll": pick(sa) | {
            "n": sa["n"], "events": sa["events"], "maeRawC": sa["maeRawC"],
            "byBand": sa["byBand"], "byThreshold": sa["byThreshold"],
            "rule": sa["ruleForecastMinLe5"]},
        "leaveOneWinterOutTable": lowo_table(lowo),
        "reliabilityCurrentSourceLeaveOneStationOut": reliability(
            loso[loso.src_gfs == 0].event.to_numpy(), loso[loso.src_gfs == 0].prob.to_numpy()),
        "reliabilityCurrentSourceLeaveOneWinterOut": reliability(
            lowo[lowo.src_gfs == 0].event.to_numpy(), lowo[lowo.src_gfs == 0].prob.to_numpy()),
        "bandLineEvidence": band_line_section(loso, lowo, strip_all),
        "loopWeightSelection": loop_weight_selection(lowo),
        "heroNights": {
            "proposed": [hero_row(x) for x in strip_all[(strip_all.station == "42071")
                                                        & (strip_all.date == "2026-01-10")].itertuples()],
            "alternatives2025_26": hero_candidates(strip_all),
            "rule": "from the all-town strips: winter 2025-26 (today's forecast source), red, cold, "
                    "station minimum above 0 C; nights the 5 C rule missed first, then coldest"},
        "truthCheck": truth_check(df, meta),
        "alignment": meta,
    }
    acc["headlines"] = headlines(acc)
    (MODEL / "accuracy.json").write_text(json.dumps(r(acc, 4), indent=1) + "\n")

    unseen_ref = f"{HOLDOUT.name}/all-stations_2022-23.json"
    unseen = Emos().fit(df[df.winter != "2022-23"]).to_json({
        "modelVersion": "emos-v1-holdout-all-stations-2022-23",
        "excludedWinter": "2022-23",
        "purpose": "out-of-sample replay of the Jan 2023 frost nights: fitted on all stations "
                   "WITHOUT winter 2022-23",
        "trainingRows": int((df.winter != "2022-23").sum()),
        "trainingColdNights": int(df[df.winter != "2022-23"].event.sum())})
    (MODEL / unseen_ref).write_text(json.dumps(unseen, indent=1) + "\n")
    replay = build_replay(coef, meta, unseen, unseen_ref, df)
    acc["replay2023_01_16"] = {"coefficients": unseen_ref, "bandCounts": replay["bandCounts"],
                               "bandCountsMainModel": replay["bandCountsMainModel"],
                               "cells": len(replay["cells"]),
                               "stationTruth": replay["stationTruth"]}
    (MODEL / "accuracy.json").write_text(json.dumps(r(acc, 4), indent=1) + "\n")
    (MODEL / "replay").mkdir(exist_ok=True)
    (MODEL / "replay" / "2023-01-16.json").write_text(json.dumps(replay, separators=(",", ":")) + "\n")

    print(json.dumps(r({"LOSO": s_loso, "LOWO": s_lowo}, 3), indent=1))
    print(json.dumps(r(per_winter, 3), indent=1))
    print("sensitivity", json.dumps(r(sens, 3), indent=1))
    print("loop", json.dumps(r(loop, 3), indent=1))
    print("reliability LOSO", json.dumps(r(acc["reliabilityLeaveOneStationOut"], 3)))
    print("replay band counts (held-out winter model)", replay["bandCounts"])
    for h in acc["headlines"]:
        print("-", h)


def headlines(a: dict) -> list[str]:
    s, w = a["leaveOneStationOut"], a["leaveOneWinterOut"]
    out = [
        f"Tested on {a['data']['stations']} North India weather stations the model had never seen, "
        f"its forecast of the night's lowest temperature was off by {s['maeEmosC']:.2f} C on average, "
        f"versus {s['maeRawC']:.2f} C for the raw weather forecast.",
        f"Frost-risk nights (station minimum 4 C or below) were rare: {a['data']['coldNights']} of "
        f"{a['data']['stationNights']} station-nights ({a['data']['coldNightRate']:.1%}).",
        f"Frost chance beat a fixed long-run average: Brier skill {s['brierSkill']:+.2f} on unseen "
        f"stations and {w['brierSkill']:+.2f} on unseen winters (0 = no better, 1 = perfect).",
        f"At amber or red ({AMBER:.0%} or more) it caught {s['amberOrRed']['hits']} of {s['amberOrRed']['events']} "
        f"cold nights with {s['amberOrRed']['alerts']} alerts; the simple rule 'forecast minimum 5 C or "
        f"below' caught {s['ruleForecastMinLe5']['hits']} with {s['ruleForecastMinLe5']['alerts']} alerts.",
    ]
    c = a["currentForecastSourceOnly"]["leaveOneStationOut"]
    out.append(f"On nights forecast by today's Open-Meteo model mix (from 2024 on; unseen stations), the "
               f"raw forecast minimum was already off by only {c['maeRawC']:.2f} C and the model by "
               f"{c['maeEmosC']:.2f} C; the model's value there is the frost chance: Brier skill "
               f"{c['brierSkill']:+.2f}, amber or red caught {c['amberOrRed']['hits']} of "
               f"{c['amberOrRed']['events']} cold nights with {c['amberOrRed']['alerts']} alerts vs the "
               f"5 C rule's {c['ruleForecastMinLe5']['hits']} with {c['ruleForecastMinLe5']['alerts']}.")
    bb = s["byBand"]
    out.append(f"On stations it had never seen: when it said red, the station reached 4 C or below on "
               f"{bb['red']['coldNights']} of {bb['red']['nights']} nights; amber, "
               f"{bb['amber']['coldNights']} of {bb['amber']['nights']}; green, "
               f"{bb['green']['coldNights']} of {bb['green']['nights']}.")
    lp = a["loopBacktest"]
    b0 = lp["base"]
    vt = next(x for x in lp["variants"] if x["reports"] == "temperature" and x["alpha"] == LOOP_ALPHA)
    vy = next(x for x in lp["variants"] if x["reports"] == "yesno" and x["alpha"] == LOOP_ALPHA)
    out.append(f"Learning from morning reports (backtest, station readings standing in for farmers): "
               f"with measured minimum temperatures the average error fell from {b0['maeEmosC']:.2f} C "
               f"to {vt['maeEmosC']:.2f} C and Brier skill rose from {b0['brierSkill']:+.2f} to "
               f"{vt['brierSkill']:+.2f}; with yes/no frost reports only, Brier skill rose to "
               f"{vy['brierSkill']:+.2f} (error {vy['maeEmosC']:.2f} C), a smaller gain.")
    rel = [b for b in a["reliabilityLeaveOneStationOut"] if b["meanPredicted"] >= AMBER]
    if rel:
        b = max(rel, key=lambda x: x["count"])
        out.append(f"When it said about {b['meanPredicted']:.0%} (from {b['count']} nights), a cold night "
                   f"happened {b['observedFrequency']:.0%} of the time.")
    return out


if __name__ == "__main__":
    main()
