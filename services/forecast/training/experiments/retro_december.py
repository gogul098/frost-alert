"""December 2026 check (protocol, "December 2026 check"): scored once, AFTER the decision, for the
chosen model and emos-v1 only. Never used to select, tune or break a tie.

Run (from services/forecast/training), after finalize_decision.py:
    .venv/bin/python experiments/retro_december.py
Uses the same evenings and the same official minima as model/retro/2026-12.json (no new truth is
fetched), the cached December forecasts that retro.py downloaded, and the cached SYNOP minima.
emos-v1's calls are recomputed and must equal the stored ones. Writes results.json["december2026"].
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRAINING = HERE.parent
MODEL = TRAINING.parent / "model"
sys.path.insert(0, str(MODEL))
sys.path.insert(0, str(TRAINING))
sys.path.insert(0, str(HERE / "export"))
import c1_infer  # noqa: E402
import download  # noqa: E402
import emos  # noqa: E402
import truth_sources as ts  # noqa: E402

RESULTS = HERE / "results.json"
RETRO = MODEL / "retro" / "2026-12.json"
F_START, F_END = "2026-11-30", "2026-12-18"


def hourly(wmo: str) -> dict:
    resp = json.loads((download.OM_DIR / f"prev_st{wmo}_{F_START}_{F_END}.json").read_text())
    h = {"time": resp["hourly"]["time"]}
    for v in emos.HOURLY_VARS:
        h[v] = resp["hourly"][f"{v}_previous_day1"]
    return {"hourly": h, "elevation": resp["elevation"]}


def t20_of(h: dict, d: str) -> float | None:
    for t, v in zip(h["hourly"]["time"], h["hourly"]["temperature_2m"], strict=True):
        if t == f"{d}T20:00":
            return v
    return None


def main() -> None:
    r = json.loads(RESULTS.read_text())
    chosen = r["decision"]["chosen"]
    retro = json.loads(RETRO.read_text())
    if chosen == "emos-v1":
        t = retro["totals"]
        r["december2026"] = {"chosen": "emos-v1", "note": "no candidate chosen: nothing new scored; emos-v1's "
                             "numbers from model/retro/2026-12.json", "emos-v1": t["base"], "rule5C": t["rule5C"]}
        RESULTS.write_text(json.dumps(r, indent=1) + "\n")
        return
    assert chosen == "C1", "only C1 has an export to score with"
    c1 = c1_infer.load(str(HERE / "export" / "c1_coefficients.json"))
    base_coef = emos.load_coefficients(str(MODEL / "coefficients.json"))
    syn = {}
    with (download.RAW / "synop_tn.csv").open() as f:
        for row in csv.DictReader(f):
            if row["tn"] != "":
                syn[(row["station"], row["morningDate"])] = float(row["tn"])
    rows = []
    for st in ts.STATIONS:
        h = hourly(st["wmo"])
        stored = next(s for s in retro["stations"] if s["station"] == st["wmo"])
        for n in stored["nights"]:
            if n.get("outcome") in (None, "unscored"):
                continue
            d = n["date"]
            feats = emos.night_features(h["hourly"], d, st["lat"], st["lon"], h["elevation"], src_gfs=0)
            prev_night = (date.fromisoformat(d) - timedelta(days=1)).isoformat()
            fprev = emos.night_features(h["hourly"], prev_night, st["lat"], st["lon"], h["elevation"], src_gfs=0)
            e = emos.predict(feats, base_coef)
            assert abs(round(e["frostProb"], 4) - n["frostProb"]) < 1e-9, (st["wmo"], d)
            x = c1_infer.c1_features(feats, t20_of(h, d), syn.get((st["wmo"], d)),
                                     None if fprev is None else fprev["tmin_fc"])
            c = c1_infer.predict(x, c1)
            obs = n["observedTminC"]
            rows.append({"station": st["wmo"], "name": st["name"], "date": d, "observedTminC": obs,
                         "cold": obs <= emos.THRESHOLD_C, "forecastTminC": feats["tmin_fc"],
                         "emos": e["frostProb"], "c1": c["frostProb"], "c1TminC": c["tminC"],
                         "emosTminC": e["tminC"], "prevMissing": x["prev_missing"],
                         "prevObs": x["prev_obs"], "prevErr": x["prev_err"]})

    def summ(key):
        caught = sum(1 for x in rows if x["cold"] and x[key] >= emos.AMBER_LINE)
        alerts = sum(1 for x in rows if x[key] >= emos.AMBER_LINE)
        brier = sum((x[key] - x["cold"]) ** 2 for x in rows) / len(rows)
        return {"caught": caught, "alerts": alerts, "falseAlarms": alerts - caught,
                "missed": sum(x["cold"] for x in rows) - caught, "brier": round(brier, 5)}

    rule_caught = sum(1 for x in rows if x["cold"] and x["forecastTminC"] <= 5.0)
    out = {"chosen": chosen, "evenings": len(rows), "coldMornings": sum(x["cold"] for x in rows),
           "amberLine": emos.AMBER_LINE, "C1": summ("c1"), "emos-v1": summ("emos"),
           "rule5C": {"caught": rule_caught, "alerts": sum(1 for x in rows if x["forecastTminC"] <= 5.0)},
           "emosMatchesStoredRetro": True,
           "previousMorningMissing": sum(x["prevMissing"] for x in rows),
           "coldMorningDetail": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in x.items()}
                                 for x in rows if x["cold"]],
           "note": "scored once, after the decision; same 320 evenings and SYNOP minima as "
                   "model/retro/2026-12.json; C1 = export/c1_coefficients.json (fitted on the four "
                   "training winters only)"}
    r["december2026"] = out
    RESULTS.write_text(json.dumps(r, indent=1) + "\n")
    print(json.dumps({k: out[k] for k in ("evenings", "coldMornings", "C1", "emos-v1", "rule5C",
                                           "previousMorningMissing")}, indent=1))
    for x in out["coldMorningDetail"]:
        print(x)


if __name__ == "__main__":
    main()
