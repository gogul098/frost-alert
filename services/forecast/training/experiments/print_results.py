"""Print the benchmark results from results.json, one labelled line each (no refit, no network).

Run (from services/forecast/training):  .venv/bin/python experiments/print_results.py
Standard library only, so any Python 3.12 works:  python3 experiments/print_results.py
Labels: bench.<model>.<design>.<subset>.<metric>; bench.decision.*; bench.conditions.<model>.
"""
import json
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results.json"


def f(x, k=3, sign=True):
    return "n/a" if x is None else (f"{x:+.{k}f}" if sign else f"{x:.{k}f}")


def main():
    r = json.loads(RESULTS.read_text())
    print(f"bench.run = {r['run']['started']} to {r['run']['finished']}, seed {r['run']['seed']}, "
          f"{r['run']['bootstrapResamples']} resamples, protocol commit {r['protocol']['commit'][:7]}")
    print(f"bench.baselineReproduced = {r['baselineReproduction']['ok']}")
    for rec in r["records"]:
        for sub, s in rec["subsets"].items():
            lab = f"bench.{rec['model']}.{rec['design']}.{sub}"
            b = s["bootstrap"]
            c = s["caughtAtEqualAlerts"]
            print(f"{lab}.skill = {f(s['brierSkill'])} (gain {f(s['gainVsEmos'])}; 1% bound station-winter "
                  f"{f(b['stationWinter']['gain']['lower1pct'])}, date {f(b['date']['gain']['lower1pct'])}); "
                  f"AUC {f(s['auc'], 3, False)}")
            print(f"{lab}.alerts = at 15%: caught {s['caughtAt15']}/{s['cold']} with {s['alertsAt15']}; at "
                  f"{s['equalAlertCount']}: {c['candidate']} / emos-v1 {c['emos']} / rule {c['rule']}")
    d = r["decision"]
    for m, v in d["candidates"].items():
        if "conditions" in v:
            print(f"bench.conditions.{m} = " + ", ".join(
                f"{k}:{'pass' if c['pass'] else ('fail' if c['pass'] is False else '-')}"
                for k, c in v["conditions"].items()))
        else:
            print(f"bench.conditions.{m} = {v['status']}")
    print(f"bench.decision.chosen = {d['chosen']}")
    print(f"bench.decision.clause = {d['clause']}")


if __name__ == "__main__":
    main()
