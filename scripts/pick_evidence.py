"""Evidence for the Fri 10:00 gate, read from the committed model files only (no network, no AWS).

Prints every held-out winter strip (town x winter) with its catches, misses and false alarms; the candidate
hero nights (highest honest chance on a station-confirmed cold morning); the yes/no morning-report loop
against the base model; and the 20% line against the "forecast minimum 5 C or below" rule. The choices go
into contracts/demo.json, the model card and docs/claims.md.
"""

import json
from pathlib import Path

import _repo  # noqa: F401

from frostkit import paths

LOOP_ALPHA = 0.1  # the fit script's alpha
HERO_CANDIDATES = 12


def load(relpath: str) -> dict:
    return json.loads((paths.model_dir() / relpath).read_text())


def season_docs() -> dict[str, dict]:
    return {p.stem: json.loads(p.read_text()) for p in sorted(Path(paths.model_dir(), "season").glob("*.json"))}


def strips_table(docs: dict[str, dict]) -> list[dict]:
    rows = []
    for town, doc in docs.items():
        for w in doc["winters"]:
            a, red, rule = w["amberOrRed"], w["red"], w["rule"]
            rows.append(
                {
                    "town": town,
                    "winter": w["winter"],
                    "nights": w["nights"],
                    "cold": w["coldNights"],
                    "alerts": a["alerts"],
                    "hits": a["hits"],
                    "misses": a["misses"],
                    "falseAlarms": a["falseAlarms"],
                    "redHits": f"{red['hits']}/{red['alerts']}",
                    "ruleHits": f"{rule['hits']}/{rule['alerts']}",
                }
            )
    return sorted(rows, key=lambda r: (-r["cold"], r["misses"], r["falseAlarms"]))


def print_table(rows: list[dict]) -> None:
    header = list(rows[0])
    widths = {h: max(len(h), *(len(str(r[h])) for r in rows)) for h in header}
    print("  ".join(h.ljust(widths[h]) for h in header))
    for row in rows:
        print("  ".join(str(row[h]).ljust(widths[h]) for h in header))


def hero_candidates(docs: dict[str, dict], replay_dates: set[str]) -> list[dict]:
    rows = [
        {
            "town": town,
            "winter": w["winter"],
            "date": n["date"],
            "chancePct": round(n["frostProb"] * 100),
            "band": n["band"],
            "observedC": n["observedTminC"],
            "forecastC": n["forecastTminC"],
            "ruleAlert": n["simpleRuleAlert"],
            "in50AreaReplay": n["date"] in replay_dates,
        }
        for town, doc in docs.items()
        for w in doc["winters"]
        for n in w["nightsDetail"]
        if n["frostObserved"]
    ]
    return sorted(rows, key=lambda r: (-r["chancePct"], r["observedC"]))[:HERO_CANDIDATES]


def loop_rows(accuracy: dict) -> list[dict]:
    loop = accuracy["loopBacktest"]
    yes_no = next(v for v in loop["variants"] if v["reports"] == "yesno" and v["alpha"] == LOOP_ALPHA)
    keys = ("brierSkill", "maeEmosC", "amberOrRedAlerts", "amberOrRedHitRate", "amberOrRedFalseAlarmRatio")
    return [
        {"model": "base (unseen station)", **{k: loop["base"].get(k) for k in keys}},
        {"model": f"yes/no reports, alpha {LOOP_ALPHA}", **{k: yes_no.get(k) for k in keys}},
    ]


def rule_rows(accuracy: dict) -> list[dict]:
    loso = accuracy["leaveOneStationOut"]
    at20, rule = loso["byThreshold"]["0.20"], loso["ruleForecastMinLe5"]
    return [
        {"call": "chance >= 20% (amber or red)", **{k: at20[k] for k in ("alerts", "hits", "events", "falseAlarms")}},
        {"call": "forecast minimum <= 5 C", **{k: rule.get(k) for k in ("alerts", "hits", "events", "falseAlarms")}},
    ]


def main() -> None:
    accuracy = load("accuracy.json")
    docs = season_docs()
    replay_dates = set(load("replay/2023-01-16.json")["nights"])
    strips = strips_table(docs)

    print("== Winter strips (each predicted by a model fitted without that station and that winter)")
    print_table(strips)
    top = strips[0]
    print(
        f"\nmost frost-risk nights: {top['town']} {top['winter']} ({top['cold']} cold nights, {top['misses']} missed)"
    )

    print("\n== Hero night candidates (station at 4 C or below that morning), highest chance first")
    print_table(hero_candidates(docs, replay_dates))

    print("\n== Morning-report loop (station readings standing in for farmers)")
    loop = loop_rows(accuracy)
    print_table(loop)
    base, with_reports = loop
    gain = with_reports["brierSkill"] > base["brierSkill"]
    verdict = accuracy["loopBacktest"].get("plainVerdict")
    print(f"loop gain on Brier skill: {'yes' if gain else 'no'}; the fit script says: {verdict}")

    print("\n== 20% line against the 5 C rule (unseen stations, all winters)")
    print_table(rule_rows(accuracy))


if __name__ == "__main__":
    main()
