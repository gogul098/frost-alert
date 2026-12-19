"""The written decision rule (protocol, "Primary metric and decision rule"), standard library only.

Input: the `records` list of results.json (one record per model and design, with subsets "all"
and "source"). Output: conditions 1-6 for each candidate and the choice. Condition 6 (export) is
only checked for a candidate that passes 1-5; `export_ok` maps candidate -> bool for those.
"""
from __future__ import annotations

MIN_GAIN = 0.03          # condition 1
MIN_EXTRA_CATCHES = 3    # condition 3
REL_TOLERANCE = 0.03     # condition 4
MIN_TOP_BIN_NIGHTS = 15  # condition 4 fallback: fewer nights at 50%+ -> use 30%+ for both models
BASE = "emos-v1"
RULE_CANDIDATES = ["C1", "C2", "C3", "C4-platt", "C4-isotonic", "C5", "C5-platt", "C6"]


def _rec(records: list[dict], model: str, design: str, subset: str) -> dict | None:
    for r in records:
        if r["model"] == model and r["design"] == design:
            return r["subsets"][subset]
    return None


def conditions(records: list[dict], model: str) -> dict:
    s = _rec(records, model, "LOSAW", "source")
    e = _rec(records, BASE, "LOSAW", "source")
    out = {}
    out["1"] = {"value": s["gainVsEmos"], "needs": f">= +{MIN_GAIN}", "pass": s["gainVsEmos"] >= MIN_GAIN}
    sw = s["bootstrap"]["stationWinter"]["gain"]["lower1pct"]
    dt = s["bootstrap"]["date"]["gain"]["lower1pct"]
    out["2"] = {"value": {"stationWinter": sw, "date": dt}, "needs": "> 0 under both block types",
                "pass": sw > 0 and dt > 0}
    c = s["caughtAtEqualAlerts"]
    best = max(c["emos"], c["rule"])
    out["3"] = {"value": c, "alerts": s["equalAlertCount"], "needs": f">= {best + MIN_EXTRA_CATCHES}",
                "pass": c["candidate"] >= best + MIN_EXTRA_CATCHES}
    top = "bin50plus" if s["reliability"]["bin50plus"]["nights"] >= MIN_TOP_BIN_NIGHTS else "bin30plus"
    rel_ok, rel = True, {}
    for b in ("bin15to50", top):
        gc, ge = s["reliability"][b]["gap"], e["reliability"][b]["gap"]
        ok = gc is not None and ge is not None and gc <= ge + REL_TOLERANCE
        rel[b] = {"candidateGap": gc, "emosGap": ge, "pass": ok}
        rel_ok &= ok
    out["4"] = {"value": rel, "topBin": top, "needs": f"gap <= emos-v1 gap + {REL_TOLERANCE} in both bins",
                "pass": rel_ok}
    lo = _rec(records, model, "LOSO", "source")["gainVsEmos"]
    lw = _rec(records, model, "LOWO", "source")["gainVsEmos"]
    wall = _rec(records, model, "LOSAW", "all")["caughtAt15"]
    wall_e = _rec(records, BASE, "LOSAW", "all")["caughtAt15"]
    out["5"] = {"value": {"gainLOSOsource": lo, "gainLOWOsource": lw, "wallCaughtAt15": wall,
                          "emosWallCaughtAt15": wall_e},
                "needs": "both gains >= 0 and wall catches >= emos-v1",
                "pass": lo >= 0 and lw >= 0 and wall >= wall_e}
    return out


def decide(records: list[dict], ran: list[str], n_params: dict, export_ok: dict | None = None) -> dict:
    export_ok = export_ok or {}
    table, passing = {}, []
    for m in RULE_CANDIDATES:
        if m not in ran:
            table[m] = {"status": "not run"}
            continue
        c = conditions(records, m)
        first5 = all(c[k]["pass"] for k in "12345")
        if first5:
            c["6"] = {"pass": bool(export_ok.get(m, False)), "checked": m in export_ok}
        else:
            c["6"] = {"pass": None, "checked": False, "note": "not checked: an earlier condition failed"}
        ok = first5 and c["6"]["pass"]
        table[m] = {"conditions": c, "passesAll": bool(ok),
                    "failed": [k for k in "123456" if c[k]["pass"] is False]}
        if ok:
            passing.append(m)
    if not passing:
        chosen, clause = BASE, ("No candidate meets all of conditions 1-6, so emos-v1 stays "
                                "(\"If none passes, emos-v1 stays and the null result is published\").")
    else:
        gain = {m: _rec(records, m, "LOSAW", "source")["gainVsEmos"] for m in passing}
        chosen = sorted(passing, key=lambda m: (n_params[m], -gain[m]))[0]
        clause = ("one candidate passes all six conditions" if len(passing) == 1 else
                  "several pass; fewer parameters, then larger LOSAW gain")
    return {"candidates": table, "passing": passing, "chosen": chosen, "clause": clause}
