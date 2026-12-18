"""Print every headline number of the Frost Alert model, one per line, with a STABLE label.

Run (from services/forecast/training):   .venv/bin/python report.py
Look up one claim:                        .venv/bin/python report.py | grep '^loso.brierSkill '
No network and no refit: it only reads the committed JSON in ../model/ (accuracy.json,
season/*.json, replay/2023-01-16.json, coefficients.json). docs/claims.md cites these labels.

Line format:  <label> = <value>   # <meaning>
Labels never contain spaces; they only change if the meaning changes.
"""
import json
from pathlib import Path

MODEL = Path(__file__).resolve().parent.parent / "model"


def pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


def line(label, value, meaning=""):
    assert " " not in label, label
    print(f"{label} = {value}" + (f"   # {meaning}" if meaning else ""))


def alerts(label, a, what="alerts"):
    line(f"{label}.caught", f"{a['hits']}/{a['events']} ({pct(a['hitRate'])})", "cold nights that got an alert")
    line(f"{label}.alerts", a["alerts"], f"number of {what}")
    line(f"{label}.falseAlarms", f"{a['falseAlarms']} ({pct(a['falseAlarmRatio'])} of alerts; "
                                 f"{pct(a.get('falseAlarmRate'))} of not-cold nights)")


def bands(label, bb):
    for b in ("red", "amber", "green"):
        v = bb[b]
        line(f"{label}.band.{b}", f"cold on {v['coldNights']}/{v['nights']} nights "
                                  f"({pct(v['observedFrequency'])}; said {pct(v['meanPredicted'])})")


def block(label, s):
    line(f"{label}.nights", f"{s['n']} ({s['events']} cold)")
    line(f"{label}.maeRawC", f"{s['maeRawC']:.2f}", "raw forecast night minimum vs station minimum")
    line(f"{label}.maeEmosC", f"{s['maeEmosC']:.2f}", "model mean vs station minimum")
    line(f"{label}.within2C", f"raw {pct(s['within2CRaw'])}, model {pct(s['within2CEmos'])}")
    line(f"{label}.biasRawC", f"{s['biasRawC']:+.2f}", "raw forecast minus station (warm if +)")
    line(f"{label}.brier", f"{s['brier']:.4f}", f"climatology {s['brierClimatology']:.4f}")
    line(f"{label}.brierSkill", f"{s['brierSkill']:+.3f}", "vs the training data's long-run cold-night rate")
    line(f"{label}.ruleBrierSkill", f"{1 - s['ruleForecastMinLe5']['brier'] / s['brierClimatology']:+.3f}",
         "the 5 C rule read as a 0/1 probability")
    line(f"{label}.auc", f"{s['auc']:.3f}", f"raw forecast minimum alone {s['aucRawForecast']:.3f}")
    for t, a in s["byThreshold"].items():
        alerts(f"{label}.at{int(round(float(t) * 100)):02d}pct", a)
    alerts(f"{label}.rule5C", s["ruleForecastMinLe5"], "rule alerts (forecast minimum <= 5 C)")
    bands(label, s["byBand"])
    sv = s["severeNightsLe2C"]
    line(f"{label}.severeLe2C", f"{sv['nights']} nights; amber/red caught {sv['caughtAmberOrRed']}, "
                                f"rule caught {sv['caughtRule']}")


def short(v):
    return (f"mae {v['maeEmosC']:.3f}, brier {v['brier']:.4f}, brierSkill {v['brierSkill']:+.3f}, "
            f"amber/red caught {pct(v.get('amberOrRedHitRate'))} with {v.get('amberOrRedAlerts')} alerts")


def main():
    acc = json.loads((MODEL / "accuracy.json").read_text())
    coef = json.loads((MODEL / "coefficients.json").read_text())
    replay = json.loads((MODEL / "replay" / "2023-01-16.json").read_text())
    seasons = {p.stem: json.loads(p.read_text()) for p in sorted((MODEL / "season").glob("*.json"))}

    print("## data")
    d = acc["data"]
    line("data.stations", d["stations"])
    line("data.winters", ",".join(d["winters"]))
    line("data.stationNights", d["stationNights"])
    line("data.coldNights", f"{d['coldNights']} ({pct(d['coldNightRate'])})", "station minimum <= 4.0 C")
    for w, n in d["coldNightsByWinter"].items():
        line(f"data.coldNights.{w}", n)
    line("model.version", coef["modelVersion"])
    line("model.trainingRows", coef["trainingRows"])

    print("\n## all nights, out of sample")
    block("loso", acc["leaveOneStationOut"])
    block("lowo", acc["leaveOneWinterOut"])

    print("\n## today's forecast source only (nights from 20 Jan 2024; same source as live)")
    block("current.loso", acc["currentForecastSourceOnly"]["leaveOneStationOut"])
    block("current.lowo", acc["currentForecastSourceOnly"]["leaveOneWinterOut"])

    print("\n## each winter held out")
    for w, s in acc["leaveOneWinterOutByWinter"].items():
        line(f"winter.{w}.cold", f"{s['events']}/{s['n']}")
        line(f"winter.{w}.mae", f"raw {s['maeRawC']:.2f}, model {s['maeEmosC']:.2f}")
        line(f"winter.{w}.brierSkill", f"{s['brierSkill']:+.3f}")
        line(f"winter.{w}.auc", f"{s['auc']:.3f}")
        line(f"winter.{w}.amberOrRed", f"caught {pct(s['amberOrRedHitRate'])} with {s['amberOrRedAlerts']} alerts")

    print("\n## reliability (said -> happened)")
    for key, lab in [("reliabilityLeaveOneStationOut", "rel.loso"), ("reliabilityLeaveOneWinterOut", "rel.lowo")]:
        for b in acc[key]:
            line(f"{lab}.{b['binLow']:.2f}-{b['binHigh']:.2f}",
                 f"said {pct(b['meanPredicted'])}, happened {pct(b['observedFrequency'])} (n={b['count']})")

    print("\n## loop backtest (station minimum on earlier nights stands in for morning reports)")
    L = acc["loopBacktest"]
    line("loop.loso.base", short(L["base"]))
    for v in L["variants"]:
        line(f"loop.loso.{v['reports']}.alpha{v['alpha']}", short(v))
    for k in ("base", "temperatureReports", "yesNoReports"):
        line(f"loop.current.{k}", short(L["currentSourceOnly"][k]))
    for k in ("base", "temperatureReports", "yesNoReports"):
        line(f"loop.strips.{k}", short(L["seasonStrips"][k]))
    line("loop.verdict", L["plainVerdict"])

    print("\n## sensitivity")
    for k, v in acc["sensitivity"].items():
        line(f"sens.{k.replace('=', '_')}", short(v))

    print("\n## per station, unseen station (raw -> model MAE, C)")
    for s in acc["perStationLeaveOneStationOut"]:
        line(f"station.{s['station']}.mae", f"{s['maeRawC']:.2f} -> {s['maeEmosC']:.2f}",
             f"{s['name']}, {s['coldNights']} cold nights")

    print("\n## winter-test strips (station AND winter unseen; model/season/<town>.json)")
    for slug, season in seasons.items():
        for w in season["winters"]:
            lab = f"strip.{slug}.{w['winter']}"
            a, r = w["amberOrRed"], w["rule"]
            line(f"{lab}.cold", f"{w['coldNights']}/{w['nights']}", w["forecastSource"])
            line(f"{lab}.model", f"caught {a['hits']}/{a['events']} with {a['alerts']} alerts "
                                 f"({a['falseAlarms']} false)")
            line(f"{lab}.rule5C", f"caught {r['hits']}/{r['events']} with {r['alerts']} alerts "
                                  f"({r['falseAlarms']} false)")
            bb = w["byBand"]
            line(f"{lab}.bands", "; ".join(f"{b} cold {bb[b]['coldNights']}/{bb[b]['nights']}"
                                           for b in ("red", "amber", "green")))
            line(f"{lab}.mae", f"raw {w['maeRawC']:.2f}, model {w['maeEmosC']:.2f}")
            for k, nm in (("withTempReports", "tempReports"), ("withYesNoReports", "yesNoReports")):
                aa = w[k]["amberOrRed"]
                line(f"{lab}.{nm}", f"caught {aa['hits']}/{aa['events']} with {aa['alerts']} alerts")
            line(f"{lab}.coefficients", w["coefficients"])

    print("\n## hero nights (from the strips: that station and winter unseen)")
    for slug, dt in [("amritsar", "2023-01-16"), ("hisar", "2023-01-16"), ("sri-ganganagar", "2023-01-16"),
                     ("amritsar", "2026-01-09"), ("amritsar", "2026-01-10"), ("amritsar", "2026-01-23")]:
        if slug not in seasons:
            continue
        for w in seasons[slug]["winters"]:
            for n in w["nightsDetail"]:
                if n["date"] == dt:
                    line(f"hero.{slug}.{dt}",
                         f"said {pct(n['frostProb'])} ({n['band']}), forecast min {n['forecastTminC']:.1f} C, "
                         f"model {n['predictedTminC']:.1f} C, measured {n['observedTminC']:.1f} C, "
                         f"5C rule {'alert' if n['simpleRuleAlert'] else 'no alert'}")

    print("\n## replay of 15-18 Jan 2023 (50 areas; model/replay/2023-01-16.json)")
    line("replay.coefficients", replay["coefficients"], "fitted without winter 2022-23")
    line("replay.cells", len(replay["cells"]))
    for nd, c in replay["bandCounts"].items():
        line(f"replay.{nd}", f"red {c['red']}, amber {c['amber']}, green {c['green']}", "held-out-winter model")
    for nd, c in replay["bandCountsMainModel"].items():
        line(f"replay.mainModel.{nd}", f"red {c['red']}, amber {c['amber']}, green {c['green']}")
    for t in replay["stationTruth"]:
        v = t["observedTminC"].get("2023-01-16")
        line(f"replay.truth.{t['station']}.2023-01-16", "n/a" if v is None else f"{v:.1f} C",
             f"{t['name']} station minimum")

    extra_sections(acc)

    truth_comparison()

    print("\n## headlines (plain English, generated from the numbers above)")
    for i, h in enumerate(acc["headlines"], 1):
        line(f"headline.{i}", h)


def truth_comparison():
    """The current fit (official SYNOP truth) beside the earlier fit (Meteostat truth), same test
    designs and band lines. Each is scored against its own truth: not strictly comparable."""
    files = {"synop": MODEL / "accuracy_synop_truth.json", "meteostat": MODEL / "accuracy_meteostat_truth.json"}
    if not all(f.exists() for f in files.values()):
        return
    print("\n## truth comparison (each fit scored against its own truth; not strictly comparable)")
    for name, f in files.items():
        t = json.loads(f.read_text())
        lab = f"truthcmp.{name}"
        line(f"{lab}.coldNights", f"{t['coldNights']}/{t['stationNights']}")
        for key, short_key in (("leaveOneStationOut", "loso"), ("leaveOneWinterOut", "lowo"),
                               ("currentSourceLeaveOneStationOut", "current.loso")):
            v = t[key]
            line(f"{lab}.{short_key}.brierSkill", f"{v['brierSkill']:+.3f}")
            a = v["amberOrRed"]
            line(f"{lab}.{short_key}.caughtAt{int(round(t['amberLine'] * 100))}pct",
                 f"{a['hits']}/{a['events']} with {a['alerts']} alerts")
            bb = v["byBand"]
            line(f"{lab}.{short_key}.bands", "; ".join(f"{b} cold {bb[b]['coldNights']}/{bb[b]['nights']}"
                                                       for b in ("red", "amber", "green")))


def extra_sections(acc):
    print("\n## truth check (Meteostat station minimum)")
    tc = acc["truthCheck"]
    line("truth.nightsExactlyZero", tc["nightsExactlyZero"])
    line("truth.nightsBelowZero", tc["nightsBelowZero"])
    for r in tc["rows"]:
        syn = r.get("synopTn")
        line(f"truth.row.{r['station']}.{r['eveningDate']}",
             f"Meteostat {r['obs']:.1f} C, official SYNOP {'n/a' if syn is None else f'{syn:.1f} C'}",
             f"{r['town']}; never quote the Meteostat value")
    line("truth.maxEffectOnMaeAllNightsC", f"{tc['maxEffectOnMaeAllNightsC']:.4f}")
    line("truth.source", tc.get("truthSource"))
    line("truth.sourceCounts", tc.get("truthSourceCounts"), "station-nights by truth source")
    if "synopComparison" in tc:
        for k, v in tc["synopComparison"].items():
            line(f"truth.synop.{k}", v)

    print("\n## band lines (amber varied, red fixed; per town-winter = per town per winter)")
    be = acc["bandLineEvidence"]
    line("bandline.currentAmberLine", f"{be['currentAmberLine']:.2f}")
    line("bandline.costLossRule", be["costLossRule"])
    for test in ("leaveOneStationOut", "leaveOneWinterOut", "leaveOneStationAndWinterOut"):
        for sub in ("allNights", "currentSourceOnly"):
            e = be[test][sub]
            lab = f"bandline.{test}.{sub}"
            for x in e["lines"] + [e["rule"]]:
                key = f"amber{int(round(x['amberLine'] * 100)):02d}" if "amberLine" in x else "rule5C"
                line(f"{lab}.{key}", f"caught {x['caught']}/{x['coldNights']}, missed {x['missed']}, "
                                     f"alerts {x['alerts']}, false alarms {x['falseAlarms']} "
                                     f"({x['falseAlarmsPerTownWinter']:.2f} per town per winter), "
                                     f"expense {x['expensePerTownWinter']:.3f}")
            q = e["equalAlertsWithRule"]
            line(f"{lab}.equalAlerts", f"at {q['alerts']} alerts (line {q['impliedLine']:.2f}) model caught "
                                       f"{q['caught']}, rule caught {q['ruleCaught']}")
            line(f"{lab}.lowestExpense", e["lowestExpense"].replace(" ", "_"))

    print("\n## each winter held out (table for the score page)")
    for w in acc["leaveOneWinterOutTable"]:
        line(f"lowoTable.{w['winter']}", f"cold {w['coldNights']}, caught {w['caught']}, missed {w['missed']}, "
                                         f"alerts {w['alerts']}, false alarms {w['falseAlarms']}; rule caught "
                                         f"{w['ruleCaught']} with {w['ruleAlerts']} alerts; {w['forecastSource']}")
    for key, lab in [("reliabilityCurrentSourceLeaveOneStationOut", "rel.current.loso"),
                     ("reliabilityCurrentSourceLeaveOneWinterOut", "rel.current.lowo")]:
        for b in acc[key]:
            line(f"{lab}.{b['binLow']:.2f}-{b['binHigh']:.2f}",
                 f"said {pct(b['meanPredicted'])}, happened {pct(b['observedFrequency'])} (n={b['count']})")

    print("\n## correction weight chosen on the training winters (leave-one-winter-out)")
    sel = acc["loopWeightSelection"]
    for mode in ("temperature", "yesno"):
        line(f"loopWeight.{mode}.chosen", sel[mode]["chosenAlpha"])
        for a, v in sel[mode]["byAlpha"].items():
            line(f"loopWeight.{mode}.alpha{a}",
                 f"brier {v['brier']:.4f}, brierSkill {v['brierSkill']:+.3f}, "
                 f"mae {v['maeEmosC']:.3f}, caught {v['caught']} with {v['alerts']} alerts")
    line("loopWeight.base", f"brier {sel['base']['brier']:.4f}, brierSkill {sel['base']['brierSkill']:+.3f}")

    print("\n## hero nights (2025-26, today's forecast source, town and winter unseen)")
    h = acc["heroNights"]
    for i, x in enumerate(h["proposed"] + h["alternatives2025_26"]):
        lab = "hero.proposed" if i < len(h["proposed"]) else f"hero.alt{i - len(h['proposed']) + 1}"
        line(lab, f"{x['town']} evening {x['eveningDate']}: said {pct(x['frostProb'])} ({x['band']}); "
                  f"morning {x['morningDate']} station {x['observedTminC']:.1f} C; forecast min "
                  f"{x['forecastTminC']:.1f} C; 5C rule {'alert' if x['simpleRuleAlert'] else 'no alert'}")

    idx_path = MODEL / "season_index.json"
    if idx_path.exists():
        idx = json.loads(idx_path.read_text())
        print("\n## all 80 town-winter strips (season_index.json)")
        t = idx["totals"]
        line("strips.all.totals", f"{t['townWinters']} town-winters, {t['nights']} nights, cold {t['coldNights']}, "
                                  f"caught {t['caught']}, missed {t['missed']}, alerts {t['alerts']}, "
                                  f"false alarms {t['falseAlarms']}; rule caught {t['ruleCaught']} with "
                                  f"{t['ruleAlerts']} alerts")
        for w in idx["byWinter"]:
            line(f"strips.all.{w['winter']}", f"cold {w['coldNights']}, caught {w['caught']}, missed {w['missed']}, "
                                              f"alerts {w['alerts']}, false alarms {w['falseAlarms']}")
        line("strips.all.worstWinter", idx["worstWinterOverall"])

    retro_path = MODEL / "retro" / "2026-12.json"
    if retro_path.exists():
        rt = json.loads(retro_path.read_text())
        t, sm, lab = rt["totals"], rt["summary"], "retro.2026-12"
        print("\n## December 2026 retro (never seen; model/retro/2026-12.json)")
        line(f"{lab}.period", rt["period"].replace("evenings ", "evenings_").replace(" to ", "_to_"))
        line(f"{lab}.weights", f"temperature {rt['correctionWeights']['temperature']}, "
                               f"yes/no {rt['correctionWeights']['yesNo']} (chosen on training winters)")
        line(f"{lab}.scored", f"{sm['nights']} station-evenings, {sm['coldNights']} cold mornings, "
                              f"{t['unscored']} unscored")
        line(f"{lab}.observedSources", t["observedSources"])
        line(f"{lab}.nearLine", f"{t['nightsWithin0.5CofLine']} mornings within 0.5 C of 4.0 C "
                                f"({t['coldNightsWithin0.5CofLine']} of them cold)")
        for k, nm in (("base", "base"), ("corrected", "corrected"), ("yesNo", "yesNo"), ("rule5C", "rule5C")):
            v = t[k]
            extra = (f", brier {v['brier']:.4f}, cold-night error {v['maeColdC']:.2f} C"
                     if "brier" in v and v["maeColdC"] is not None else "")
            line(f"{lab}.{nm}", f"caught {v['caught']}/{sm['coldNights']}, missed {v['missed']}, "
                                f"alerts {v['alerts']}, false alarms {v['falseAlarms']}{extra}")
        line(f"{lab}.forecastMinusObservedColdC", t["meanForecastMinusObservedColdC"],
             "raw forecast minimum minus SYNOP minimum on cold mornings")
        line(f"{lab}.forecastMinusObservedAllC", t["meanForecastMinusObservedAllC"])
        r = rt["selfCorrectionRule"]
        line(f"{lab}.rule", r["rule"], r["text"])
        line(f"{lab}.ruleDetail", f"extra catches {r['extraCatches']}, extra false alarms {r['extraFalseAlarms']}, "
                                  f"cold-night error better by {r['coldNightErrorImprovement']:.0%}, "
                                  f"Brier better by {r['brierImprovement']:.0%}")
        for c in rt["coldMornings"]:
            line(f"{lab}.cold.{c['name'].lower().replace(' ', '-')}.{c['date']}",
                 f"forecast {c['forecastTminC']:.1f} C, measured {c['observedTminC']:.1f} C ({c['observedSource']}); "
                 f"base {c['base']}, corrected {c['corrected']} (area correction {c['areaCorrectionC']:+.2f} C), "
                 f"yes/no {c['yesNo']}; 5C rule {'alert' if c['rule5C'] else 'no alert'}")


if __name__ == "__main__":
    main()
