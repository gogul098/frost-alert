"""December 2026 retro test: evenings the model never saw, 20 stations, scored against SYNOP.

Run after fetch_truth.py and fit_emos.py:
    .venv/bin/python retro.py                  (writes ../model/retro/2026-12.json)
    .venv/bin/python retro.py --download-only  (only fetch the archived forecasts)

- Forecast: Open-Meteo previous-runs API, *_previous_day1, best_match, at the station
  coordinates. This is the same input as training (src_gfs = 0).
- Truth: the official minimum from the 03 UTC SYNOP (Tn, tenths of a degree, OGIMET). Airport
  METAR (whole degrees) is used only where SYNOP is missing. A METAR reading between 3 and 5 C
  stays "unscored", because whole degrees cannot judge the 4.0 C line.
- Calls:
  - base: coefficients.json.
  - corrected: the temperature-report correction. It is a running area bias updated each morning
    from that morning's minimum, with the weight taken from
    accuracy.json["loopWeightSelection"], which was chosen by leave-one-winter-out on the four
    training winters.
  - yes/no-report variant: reported as well.
  Nothing is fitted or tuned on December 2026.
- Output: the C9 shape (docs/CONTRACTS.md, round 3), plus extra fields. The self-correction
  rule (MODEL_CARD.md, "Learning from morning readings") is evaluated in code: A, B or C.
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import date, datetime, timedelta, UTC
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL = HERE.parent / "model"
sys.path.insert(0, str(MODEL))
sys.path.insert(0, str(HERE))
import download  # noqa: E402
import emos  # noqa: E402
import truth_sources as ts  # noqa: E402

FIRST, LAST = date(2026, 12, 1), date(2026, 12, 17)     # evenings
F_START, F_END = "2026-11-30", "2026-12-18"              # forecast archive window (IST dates)
OUTCOME = {(True, True): "hit", (True, False): "miss", (False, True): "falseAlarm", (False, False): "quiet"}


def slug(name: str) -> str:
    return name.lower().replace(" ", "-")


def forecasts() -> dict[str, dict]:
    out = {}
    for st in ts.STATIONS:
        resp = download.get_json(download.PREV_URL, {
            "latitude": st["lat"], "longitude": st["lon"], "timezone": "Asia/Kolkata",
            "start_date": F_START, "end_date": F_END,
            "hourly": ",".join(f"{v}_previous_day1" for v in emos.HOURLY_VARS),
        }, download.OM_DIR / f"prev_st{st['wmo']}_{F_START}_{F_END}.json")
        hourly = {"time": resp["hourly"]["time"]}
        for v in emos.HOURLY_VARS:
            hourly[v] = resp["hourly"][f"{v}_previous_day1"]
        out[st["wmo"]] = {"hourly": hourly, "elevation": resp["elevation"]}
    return out


def synop_minima() -> dict[tuple[str, str], float]:
    """(station, eveningDate) -> SYNOP Tn, from cached OGIMET files (fetch_truth.py) plus a
    fresh polite fetch for mornings after the cache."""
    out = {}
    with (download.RAW / "synop_tn.csv").open() as f:
        for row in csv.DictReader(f):
            if row["tn"] != "":
                out[(row["station"], row["nightDate"])] = float(row["tn"])
    need_after = datetime(LAST.year, LAST.month, LAST.day, tzinfo=UTC) + timedelta(days=1)
    now = datetime.now(UTC)
    if now >= need_after + timedelta(hours=4):  # 03 UTC report plus margin
        for st in ts.STATIONS:
            if (st["wmo"], LAST.isoformat()) in out:
                continue
            try:
                text = ts.fetch_synop_text(st["wmo"], need_after - timedelta(days=2),
                                           need_after + timedelta(hours=6))
            except ts.FetchError:
                continue
            for d in (LAST - timedelta(days=1), LAST):
                v = ts.official_min(text, d + timedelta(days=1))
                if v is not None:
                    out.setdefault((st["wmo"], d.isoformat()), v)
    return out


def metars() -> dict[str, list]:
    out = {}
    for st in ts.STATIONS:
        if not st["icao"]:
            continue
        cache = download.RAW / "metar" / f"metar_{st['icao']}_{date.today().isoformat()}.json"
        if cache.exists():
            out[st["wmo"]] = json.loads(cache.read_text())
            continue
        try:
            m = ts.fetch_metar(st["icao"], hours=480)
        except ts.FetchError:
            m = []
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(m))
        out[st["wmo"]] = m
    return out


def decide(base: dict, corr: dict) -> dict:
    """Self-correction rule A/B/C (MODEL_CARD.md, "Learning from morning readings")."""
    extra = corr["caught"] - base["caught"]
    extra_fa = corr["falseAlarms"] - base["falseAlarms"]
    err_gain = (1 - corr["maeColdC"] / base["maeColdC"]) if base["maeColdC"] else 0.0
    brier_gain = (1 - corr["brier"] / base["brier"]) if base["brier"] else 0.0
    if extra >= 2 and extra_fa <= extra:
        rule = "A"
    elif extra in (0, 1) and max(err_gain, brier_gain) >= 0.10:
        rule = "B"
    else:
        rule = "C"
    return {"rule": rule, "extraCatches": extra, "extraFalseAlarms": extra_fa,
            "coldNightErrorImprovement": round(err_gain, 4), "brierImprovement": round(brier_gain, 4),
            "text": {"A": "corrected catches >= 2 more cold mornings with <= 1 extra false alarm per extra "
                          "catch: AREA_ADJUST on",
                     "B": "0-1 more catches but cold-night error or Brier improves >= 10%: on, say only "
                          "that it narrows the error",
                     "C": "neither: AREA_ADJUST off for live nights; show December plainly"}[rule]}


def main() -> None:
    fc = forecasts()
    if "--download-only" in sys.argv:
        return
    coeffs = emos.load_coefficients(str(MODEL / "coefficients.json"))
    acc = json.loads((MODEL / "accuracy.json").read_text())
    sel = acc["loopWeightSelection"]
    a_t, a_y = sel["temperature"]["chosenAlpha"], sel["yesno"]["chosenAlpha"]
    syn = synop_minima()
    met = metars()
    stations, flat = [], []
    for st in ts.STATIONS:
        f = fc[st["wmo"]]
        bias_t = bias_y = 0.0
        nights = []
        d = FIRST
        while d <= LAST:
            nd = d.isoformat()
            feats = emos.night_features(f["hourly"], nd, st["lat"], st["lon"], f["elevation"], src_gfs=0)
            n = {"date": nd}
            if feats is None:
                n.update({"outcome": "unscored", "outcomeCorrected": "unscored", "note": "no archived forecast"})
                nights.append(n)
                d += timedelta(days=1)
                continue
            base = emos.predict(feats, coeffs)
            cor = emos.predict(feats, coeffs, bias_c=bias_t)
            yn = emos.predict(feats, coeffs, bias_c=bias_y)
            n.update({
                "frostProb": round(base["frostProb"], 4), "chancePct": round(100 * base["frostProb"]),
                "band": base["band"],
                "frostProbCorrected": round(cor["frostProb"], 4), "bandCorrected": cor["band"],
                "areaCorrectionC": round(bias_t, 3),
                "forecastTminC": round(feats["tmin_fc"], 1),
                "predictedTminC": round(base["tminC"], 2), "predictedTminCCorrected": round(cor["tminC"], 2),
                "sdC": round(base["sdC"], 2),
                "frostProbYesNo": round(yn["frostProb"], 4), "bandYesNo": yn["band"],
                "areaCorrectionYesNoC": round(bias_y, 3),
                "simpleRuleAlert": feats["tmin_fc"] <= 5.0,
                "cloudNightPct": round(feats["cloud_night"]), "rh20": round(feats["rh20"]),
                "observedTminC": None, "observedSource": None,
            })
            obs, src = None, None
            if (st["wmo"], nd) in syn:
                obs, src = syn[(st["wmo"], nd)], "synop"
            elif st["wmo"] in met and (v := ts.metar_night_min(met[st["wmo"]], nd)) is not None:
                obs, src = v, "metar"
            n["observedTminC"], n["observedSource"] = obs, src
            if obs is None or (src == "metar" and 3.0 <= obs <= 5.0):
                n["outcome"] = n["outcomeCorrected"] = n["outcomeYesNo"] = "unscored"
            else:
                cold = obs <= emos.THRESHOLD_C
                n["cold"] = cold
                n["nearLine"] = abs(obs - emos.THRESHOLD_C) <= 0.5
                n["outcome"] = OUTCOME[(cold, base["band"] != "green")]
                n["outcomeCorrected"] = OUTCOME[(cold, cor["band"] != "green")]
                n["outcomeYesNo"] = OUTCOME[(cold, yn["band"] != "green")]
                n["outcomeRule"] = OUTCOME[(cold, feats["tmin_fc"] <= 5.0)]
                # the morning reading updates the correction used from the NEXT evening on
                bias_t = emos.update_bias(bias_t, obs, base["tminC"], a_t)
                bias_y = emos.update_bias_from_report(bias_y, cold, base["tminC"], base["sdC"], a_y)
            nights.append(n)
            flat.append(n | {"station": st["wmo"], "name": st["name"]})
            d += timedelta(days=1)
        stations.append({"town": slug(st["name"]), "name": st["name"], "station": st["wmo"],
                         "cellId": emos.cell_id(st["lat"], st["lon"]), "nights": nights})

    scored = [n for n in flat if n.get("outcome") not in (None, "unscored")]
    cold = [n for n in scored if n["cold"]]

    def summ(prob_key, out_key, mu_key):
        o = [n[out_key] for n in scored]
        brier = sum((n[prob_key] - (1.0 if n["cold"] else 0.0)) ** 2 for n in scored) / len(scored)
        mae_cold = (sum(abs(n[mu_key] - n["observedTminC"]) for n in cold) / len(cold)) if cold else None
        return {"caught": o.count("hit"), "missed": o.count("miss"), "falseAlarms": o.count("falseAlarm"),
                "quiet": o.count("quiet"), "alerts": o.count("hit") + o.count("falseAlarm"),
                "brier": round(brier, 5), "maeColdC": round(mae_cold, 3) if mae_cold is not None else None}
    base_s = summ("frostProb", "outcome", "predictedTminC")
    cor_s = summ("frostProbCorrected", "outcomeCorrected", "predictedTminCCorrected")
    yn_s = summ("frostProbYesNo", "outcomeYesNo", "predictedTminC")
    rule_o = [n["outcomeRule"] for n in scored]
    syn_cmp = acc.get("truthCheck", {}).get("synopComparison")
    out = {
        "winter": "2026-27", "kind": "retro",
        "scoredOn": datetime.now(UTC).strftime("%Y-%m-%dT%H:%MZ"),
        "truthSource": "synop", "alphaChosenOn": "training winters",
        "summary": {"nights": len(scored), "coldNights": len(cold),
                    "caughtBase": base_s["caught"], "caughtCorrected": cor_s["caught"],
                    "alertsBase": base_s["alerts"], "alertsCorrected": cor_s["alerts"]},
        "period": f"evenings {FIRST} to {LAST}",
        "amberLine": emos.AMBER_LINE, "redLine": emos.RED_LINE, "thresholdC": emos.THRESHOLD_C,
        "modelVersion": coeffs["modelVersion"],
        "correctionWeights": {"temperature": a_t, "yesNo": a_y,
                              "chosenOn": "leave-one-winter-out on the four training winters; not tuned "
                                          "on December 2026", "start": "0 on the evening of 1 Dec"},
        "totals": {"base": base_s, "corrected": cor_s, "yesNo": yn_s,
                   "rule5C": {"caught": rule_o.count("hit"), "missed": rule_o.count("miss"),
                              "falseAlarms": rule_o.count("falseAlarm"),
                              "alerts": rule_o.count("hit") + rule_o.count("falseAlarm")},
                   "unscored": sum(1 for n in flat if n.get("outcome") == "unscored"),
                   "observedSources": {s: sum(1 for n in scored if n["observedSource"] == s)
                                       for s in ("synop", "metar")},
                   "nightsWithin0.5CofLine": sum(1 for n in scored if n["nearLine"]),
                   "coldNightsWithin0.5CofLine": sum(1 for n in cold if n["nearLine"]),
                   "meanForecastMinusObservedColdC":
                       round(sum(n["forecastTminC"] - n["observedTminC"] for n in cold) / len(cold), 2)
                       if cold else None,
                   "meanForecastMinusObservedAllC":
                       round(sum(n["forecastTminC"] - n["observedTminC"] for n in scored) / len(scored), 2)
                       if scored else None},
        "selfCorrectionRule": decide(base_s, cor_s),
        "trainingTruthVsSynop": syn_cmp,
        "coldMornings": [{"name": n["name"], "date": n["date"], "forecastTminC": n["forecastTminC"],
                          "observedTminC": n["observedTminC"], "observedSource": n["observedSource"],
                          "base": f"{n['chancePct']}% {n['band']}",
                          "corrected": f"{round(100 * n['frostProbCorrected'])}% {n['bandCorrected']}",
                          "yesNo": f"{round(100 * n['frostProbYesNo'])}% {n['bandYesNo']}",
                          "areaCorrectionC": n["areaCorrectionC"], "cloudNightPct": n["cloudNightPct"],
                          "rule5C": n["simpleRuleAlert"]}
                         for n in sorted(cold, key=lambda x: (x["date"], x["name"]))],
        "stations": stations,
    }
    (MODEL / "retro").mkdir(exist_ok=True)
    (MODEL / "retro" / "2026-12.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: out[k] for k in ("summary", "totals", "selfCorrectionRule")}, indent=1))
    for c in out["coldMornings"]:
        print(c)


if __name__ == "__main__":
    main()
