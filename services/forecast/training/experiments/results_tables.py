"""Print the Results tables of services/forecast/RESEARCH.md from results.json (Markdown).

Run (from services/forecast/training):  python3 experiments/results_tables.py
Standard library only. The tables in RESEARCH.md are this script's output, pasted.
"""
import json
from pathlib import Path

R = json.loads((Path(__file__).resolve().parent / "results.json").read_text())
ORDER = ["emos-v1", "rule-5C", "C0", "climatology", "C1", "C2", "C3", "C4-platt", "C4-isotonic", "C5", "C5-platt"]
DESIGNS = ["LOSO", "LOWO", "LOSAW"]
NAME = {"rule-5C": "5 C rule", "climatology": "Climatology", "emos-v1": "`emos-v1`"}


def rec(m, d):
    return next(r for r in R["records"] if r["model"] == m and r["design"] == d)


def f(x, k=3, sign=True):
    if x is None:
        return "n/a"
    return f"{x:+.{k}f}" if sign else f"{x:.{k}f}"


def pct(x):
    return "n/a" if x is None else f"{100 * x:.0f}%"


def table1():
    print("| Candidate | Design | Subset | Nights | Cold | Brier | Brier skill | Gain vs `emos-v1` | "
          "1% bound, station-winter blocks | 1% bound, date blocks | AUC |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for m in ORDER:
        for d in DESIGNS:
            for sub in ("all", "source"):
                s = rec(m, d)["subsets"][sub]
                b = s["bootstrap"]
                base = m == "emos-v1"
                print(f"| {NAME.get(m, m)} | {d} | {sub} | {s['nights']} | {s['cold']} | {s['brier']:.4f} | "
                      f"{f(s['brierSkill'])} | {'—' if base else f(s['gainVsEmos'])} | "
                      f"{'—' if base else f(b['stationWinter']['gain']['lower1pct'])} | "
                      f"{'—' if base else f(b['date']['gain']['lower1pct'])} | {f(s['auc'], 3, False)} |")
    print("| C6 | — | — | — | — | — | not run | — | — | — | — |")


def table2():
    print("| Candidate | Design | Alerts at 15% | Caught at 15% | False alarms per town-winter | Equal-alert count | "
          "Caught: candidate / `emos-v1` / 5 C rule | Difference vs best of the two (point, bootstrap) |")
    print("|---|---|---|---|---|---|---|---|")
    for m in ORDER:
        for d in DESIGNS:
            s = rec(m, d)["subsets"]["source"]
            c = s["caughtAtEqualAlerts"]
            e = s["bootstrap"]["stationWinter"]["equalAlertDiff"]
            print(f"| {NAME.get(m, m)} | {d} | {s['alertsAt15']} | {s['caughtAt15']}/{s['cold']} | "
                  f"{s['falseAlarmsPerTownWinterAt15']:.2f} | {s['equalAlertCount']} | "
                  f"{c['candidate']} / {c['emos']} / {c['rule']} | {s['equalAlertDiffVsBest']:+d} "
                  f"({e['p05']:+.0f} to {e['p95']:+.0f}) |")
    print("| C6 | — | not run | | | | | |")


def cell(x):
    return "0 nights" if not x["nights"] else f"{x['nights']}, {pct(x['said'])}, {pct(x['happened'])}"


def gap_diff(s, e, bn):
    if s["reliability"][bn]["gap"] is None:
        return "n/a"
    return f"{s['reliability'][bn]['gap'] - e['reliability'][bn]['gap']:+.3f}"


def table3():
    dec = R["decision"]["candidates"]
    print("| Candidate | Design | Bin 15-50%: nights, said, happened | Bin 50%+ (or 30%+): nights, said, happened | "
          "Gap minus `emos-v1` gap (both bins) | Minimum MAE (C) | Conditions 1-6 (pass/fail) | "
          "Export, file size, ms per area | Train vs test skill | Verdict |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for m in ORDER:
        for d in DESIGNS:
            r = rec(m, d)
            s = r["subsets"]["source"]
            e = rec("emos-v1", d)["subsets"]["source"]
            top = "bin50plus" if s["reliability"]["bin50plus"]["nights"] >= 15 else "bin30plus"
            lab = "50%+" if top == "bin50plus" else "30%+ (fallback)"
            mid, hi = s["reliability"]["bin15to50"], s["reliability"][top]

            conds, export, verdict = "—", "—", "—"
            if d == "LOSAW" and m in dec and "conditions" in dec[m]:
                c = dec[m]["conditions"]
                conds = " ".join(f"{k}:{'P' if c[k]['pass'] else ('F' if c[k]['pass'] is False else '-')}"
                                 for k in "123456")
                if m in R["decision"].get("exportChecks", {}):
                    x = R["decision"]["exportChecks"][m]
                    export = f"stdlib, {x['fileBytes']} B, {x['msPerArea']:.3f} ms"
                else:
                    export = "not checked"
                verdict = "**passes; chosen**" if m == R["decision"]["chosen"] else "fails"
            elif d == "LOSAW" and m in ("emos-v1", "rule-5C", "C0", "climatology"):
                verdict = "reference"
            mae = "n/a" if s["maeC"] is None else f"{s['maeC']:.2f}"
            tt = f"{f(r['trainSkillMeanOverFolds'], 2)} / {f(r['subsets']['all']['brierSkill'], 2)}"
            print(f"| {NAME.get(m, m)} | {d} | {cell(mid)} | {lab}: {cell(hi)} | {gap_diff(s, e, 'bin15to50')} / "
                  f"{gap_diff(s, e, top)} | {mae} | {conds} | {export} | {tt} | {verdict} |")
    print("| C6 | — | not run | | | | | | | not run |")


def table_boot():
    print("| Candidate | LOSAW source gain | Station-winter blocks: 1% bound; 5th-95th | Date blocks: 1% bound; "
          "5th-95th | Equal-alert difference, 5th-95th (station-winter; date) |")
    print("|---|---|---|---|---|")
    for m in ORDER[4:]:
        s = rec(m, "LOSAW")["subsets"]["source"]
        sw, dt = s["bootstrap"]["stationWinter"], s["bootstrap"]["date"]
        print(f"| {m} | {f(s['gainVsEmos'])} | {f(sw['gain']['lower1pct'])}; {f(sw['gain']['p05'])} to "
              f"{f(sw['gain']['p95'])} | {f(dt['gain']['lower1pct'])}; {f(dt['gain']['p05'])} to "
              f"{f(dt['gain']['p95'])} | "
              f"{sw['equalAlertDiff']['p05']:+.0f} to {sw['equalAlertDiff']['p95']:+.0f}; "
              f"{dt['equalAlertDiff']['p05']:+.0f} to {dt['equalAlertDiff']['p95']:+.0f} |")
    s = rec("emos-v1", "LOSAW")["subsets"]["source"]
    print(f"\nBlocks on the source subset: {s['bootstrap']['stationWinter']['gain']['blocks']} station-winters, "
          f"{s['bootstrap']['date']['gain']['blocks']} dates.")


def table_dec():
    x = R["december2026"]
    print("| Final check, chosen model only | Evenings | Cold mornings | Caught | Alerts | False alarms | "
          "`emos-v1` caught | 5 C rule caught |")
    print("|---|---|---|---|---|---|---|---|")
    m = x["chosen"]
    c = x[m] if m != "emos-v1" else x["emos-v1"]
    print(f"| December 2026 ({m}) | {x.get('evenings', 320)} | {x.get('coldMornings', 3)} | {c['caught']} | "
          f"{c['alerts']} | {c['falseAlarms']} | {x['emos-v1']['caught']} (alerts {x['emos-v1']['alerts']}) | "
          f"{x['rule5C']['caught']} (alerts {x['rule5C']['alerts']}) |")


if __name__ == "__main__":
    for t in (table1, table2, table3, table_boot, table_dec):
        t()
        print()
