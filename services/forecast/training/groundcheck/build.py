"""Join the station LST pixels (fetch_lst.py) with our season calls and write the tidy result.

Definitions are in services/forecast/GROUND_CHECK.md ("Definitions"); this file implements them
as written and must not be tuned on the outcome.

Run (from this folder):  .venv/bin/python -I build.py
Writes: ground_check_nights.csv (one row per station-night, committed)
        ground_check_summary.json (the tables, committed)
and prints the tables as Markdown for GROUND_CHECK.md.
"""

from __future__ import annotations

import csv
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL = HERE.parent.parent / "model"
RAW = HERE / "data" / "raw" / "lst"
OUT_CSV = HERE / "ground_check_nights.csv"
OUT_JSON = HERE / "ground_check_summary.json"

COLD_C = 4.0
FROST_C = 0.0       # D6
S1_C = -1.0         # D9 S1
BANDS = ["green", "amber", "red"]
PLATFORMS = {"terra": "T", "aqua": "A"}


def lst_c(dn: int) -> float | None:
    return None if dn == 0 else dn * 0.02 - 273.15


def good(qc: int) -> bool:                     # D4
    return qc & 0b11 == 0


def relaxed(qc: int) -> bool:                  # D9 S3
    return qc & 0b11 == 0 or (qc & 0b11 == 1 and (qc >> 6) & 0b11 <= 1)


def centre(px: dict, ok) -> float | None:
    dn, qc = px["LST_Night_1km"][4], px["QC_Night"][4]
    return lst_c(dn) if dn and ok(qc) else None


def median3x3(px: dict) -> float | None:     # D9 S2
    vals = [lst_c(d) for d, q in zip(px["LST_Night_1km"], px["QC_Night"]) if d and good(q)]
    return statistics.median(vals) if len(vals) >= 5 else None


def load_pixels() -> tuple[dict, list]:
    """-> {(wmo, date, platform): pixels}, [(platform, wmo, view hours)]"""
    px, views = {}, []
    for f in sorted(RAW.glob("*.json")):
        rec = json.loads(f.read_text())
        for wmo, p in rec["pixels"].items():
            px[(wmo, rec["date"], rec["platform"])] = p
            vt = p.get("Night_view_time", [255] * 9)[4]
            if vt != 255 and good(p["QC_Night"][4]):
                views.append((rec["platform"], wmo, rec["date"], vt / 10))
    return px, views


def season_rows() -> list[dict]:
    idx = json.loads((MODEL / "season_index.json").read_text())
    rows = []
    for t in idx["towns"]:
        d = json.loads((MODEL / t["file"]).read_text())
        for w in d["winters"]:
            for n in w["nightsDetail"]:
                rows.append({"station": t["station"], "town": t["town"], "winter": w["winter"],
                             "date": n["date"], "band": n["band"], "prob": n["frostProb"],
                             "airMinC": n["observedTminC"]})
    return rows


def r1(x: float | None) -> str:
    return "" if x is None else f"{x:.2f}"


def night(px: dict, wmo: str, d: str) -> dict:
    out = {}
    for plat, tag in PLATFORMS.items():
        p = px.get((wmo, d, plat))
        out[f"{tag}_have"] = p is not None
        out[f"{tag}_lst"] = centre(p, good) if p else None
        out[f"{tag}_rel"] = centre(p, relaxed) if p else None
        out[f"{tag}_med"] = median3x3(p) if p else None
        out[f"{tag}_qc"] = p["QC_Night"][4] if p else None
    return out


def flag(vals: list[float | None], line: float) -> int | None:
    seen = [v for v in vals if v is not None]
    if not seen:
        return None
    return int(min(seen) <= line)


def build() -> tuple[list[dict], list]:
    px, views = load_pixels()
    out = []
    for r in season_rows():
        n = night(px, r["station"], r["date"])
        prim = [n["T_lst"], n["A_lst"]]
        sat_min = min([v for v in prim if v is not None], default=None)
        out.append({
            "station": r["station"], "town": r["town"], "winter": r["winter"], "date": r["date"],
            "band": r["band"], "prob": round(r["prob"], 4), "airMinC": r["airMinC"],
            "cold": int(r["airMinC"] <= COLD_C),
            "terraFile": int(n["T_have"]), "aquaFile": int(n["A_have"]),
            "terraQc": "" if n["T_qc"] is None else n["T_qc"],
            "aquaQc": "" if n["A_qc"] is None else n["A_qc"],
            "terraLstC": r1(n["T_lst"]), "aquaLstC": r1(n["A_lst"]),
            "satMinC": r1(sat_min),
            "clearView": int(sat_min is not None),
            "groundLe0": "" if sat_min is None else int(sat_min <= FROST_C),
            "s1LeMinus1": "" if sat_min is None else int(sat_min <= S1_C),
            "s2Med3x3Le0": "" if flag([n["T_med"], n["A_med"]], FROST_C) is None
            else flag([n["T_med"], n["A_med"]], FROST_C),
            "s3RelaxedLe0": "" if flag([n["T_rel"], n["A_rel"]], FROST_C) is None
            else flag([n["T_rel"], n["A_rel"]], FROST_C),
        })
    with OUT_CSV.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    return out, views


# ---------------------------------------------------------------- tables

def count(rows: list[dict], col: str = "groundLe0") -> dict:
    clear = [r for r in rows if r[col] != ""]
    hit = sum(int(r[col]) for r in clear)
    return {"nights": len(rows), "clearView": len(clear), "groundLe0": hit,
            "share": round(hit / len(clear), 4) if clear else None}


def by_band(rows, col="groundLe0"):
    return {b: count([r for r in rows if r["band"] == b], col) for b in BANDS}


def by_cold(rows, col="groundLe0"):
    return {"airMinLe4": count([r for r in rows if r["cold"] == 1], col),
            "airMinAbove4": count([r for r in rows if r["cold"] == 0], col)}


def quart(xs: list[float]) -> dict:
    if not xs:
        return {"n": 0}
    q = statistics.quantiles(xs, n=4) if len(xs) >= 2 else [xs[0]] * 3
    return {"n": len(xs), "median": round(statistics.median(xs), 2), "q1": round(q[0], 2), "q3": round(q[2], 2)}


def tables(rows: list[dict], views: list) -> dict:
    clear = [r for r in rows if r["clearView"] == 1]
    gap = [r["airMinC"] - float(r["satMinC"]) for r in clear]
    gap_cold = [r["airMinC"] - float(r["satMinC"]) for r in clear if r["cold"] == 1]
    g0 = [r for r in clear if r["groundLe0"] == 1]
    calls = [r for r in clear if r["band"] in ("amber", "red")]
    vt = defaultdict(list)
    for plat, _wmo, d, h in views:
        winter = f"{d[:4]}-{int(d[2:4]) + 1:02d}" if d[5:7] == "12" else f"{int(d[:4]) - 1}-{d[2:4]}"
        vt[(plat, winter)].append(h)
    files = Counter((r["terraFile"], r["aquaFile"]) for r in rows)
    return {
        "nights": len(rows), "coldNights": sum(r["cold"] for r in rows),
        "filesPresent": {"both": files[(1, 1)], "terraOnly": files[(1, 0)], "aquaOnly": files[(0, 1)],
                         "neither": files[(0, 0)]},
        "T1_byBand": by_band(rows),
        "T2_byAirMin": by_cold(rows),
        "T3_clearView": {"all": count(rows), "cold": count([r for r in rows if r["cold"] == 1]),
                         "other": count([r for r in rows if r["cold"] == 0])},
        "T4_byWinter": {w: {"byBand": by_band([r for r in rows if r["winter"] == w]),
                            "byAirMin": by_cold([r for r in rows if r["winter"] == w])}
                        for w in sorted({r["winter"] for r in rows})},
        "T5_gap": {"all": quart(gap), "cold": quart(gap_cold)},
        "T6": {"groundLe0Nights": len(g0), "calledAmberOrRed": sum(r["band"] in ("amber", "red") for r in g0),
               "calledRed": sum(r["band"] == "red" for r in g0),
               "airMinLe4": sum(r["cold"] for r in g0),
               "clearViewAmberOrRedCalls": len(calls), "withGroundLe0": sum(r["groundLe0"] for r in calls)},
        "secondary": {k: {"byBand": by_band(rows, k), "byAirMin": by_cold(rows, k)}
                      for k in ("s1LeMinus1", "s2Med3x3Le0", "s3RelaxedLe0")},
        "viewTimeLocalSolarHours": {f"{p}_{w}": quart(v) for (p, w), v in sorted(vt.items())},
    }


def pct(c: dict) -> str:
    return "–" if c["share"] is None else f"{100 * c['share']:.1f} %"


def md_row(label: str, c: dict) -> str:
    return f"| {label} | {c['nights']} | {c['clearView']} | {c['groundLe0']} | {pct(c)} |"


HEAD = ("| | Station-nights | With a clear view | Ground at or below 0 °C (satellite) | Share of clear-view nights |\n"
        "|---|---:|---:|---:|---:|")
LABEL = {"green": "Called green", "amber": "Called amber", "red": "Called red",
         "airMinLe4": "Air minimum 4.0 °C or below", "airMinAbove4": "Air minimum above 4.0 °C"}


def markdown(t: dict) -> str:
    out = ["T1 and T2 (all four winters)", "", HEAD]
    out += [md_row(LABEL[b], t["T1_byBand"][b]) for b in BANDS]
    out += [md_row(LABEL[k], t["T2_byAirMin"][k]) for k in ("airMinLe4", "airMinAbove4")]
    out += ["", "T3", ""]
    for k, lab in (("all", "All nights"), ("cold", "Cold nights"), ("other", "Other nights")):
        c = t["T3_clearView"][k]
        out.append(f"- {lab}: {c['clearView']} of {c['nights']} with a clear view")
    out += ["", "T4", "", "| Winter " + HEAD.replace("\n|", "\n|---|")]
    for w, d in t["T4_byWinter"].items():
        out += [f"| {w} " + md_row(LABEL[b], d["byBand"][b]) for b in BANDS]
        out += [f"| {w} " + md_row(LABEL[k], d["byAirMin"][k]) for k in ("airMinLe4", "airMinAbove4")]
    out += ["", "T5", "", json.dumps(t["T5_gap"]), "", "T6", "", json.dumps(t["T6"]), "", "Secondary", ""]
    for k, d in t["secondary"].items():
        out += [k, "", HEAD]
        out += [md_row(LABEL[b], d["byBand"][b]) for b in BANDS]
        out += [md_row(LABEL[x], d["byAirMin"][x]) for x in ("airMinLe4", "airMinAbove4")]
        out.append("")
    out += ["View times", "", json.dumps(t["viewTimeLocalSolarHours"], indent=1), "",
            "Files", "", json.dumps(t["filesPresent"])]
    return "\n".join(out)


if __name__ == "__main__":
    rows, views = build()
    t = tables(rows, views)
    OUT_JSON.write_text(json.dumps(t, indent=1) + "\n")
    print(markdown(t))
