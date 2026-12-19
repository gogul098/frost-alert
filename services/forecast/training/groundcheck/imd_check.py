"""T7 of GROUND_CHECK.md: our calls on the nights IMD said ground frost was observed.

Reads imd_ground_frost.json (dated IMD statements of OBSERVED ground frost, with sources) and
ground_check_nights.csv (from build.py). A statement for the morning M is matched to the night that
starts on the evening of M-1 at every station in the named subdivisions (mapping fixed in the
definitions). Stdlib only.

Run (from this folder):  .venv/bin/python -I imd_check.py      (prints Markdown, writes imd_check.json)
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUBDIVISION_STATIONS = {
    "Punjab": ["Amritsar", "Ludhiana", "Patiala"],
    "Haryana, Chandigarh & Delhi": ["Ambala", "Chandigarh", "Hisar", "New Delhi Palam", "New Delhi Safdarjung"],
    "West Rajasthan": ["Sri Ganganagar", "Bikaner", "Churu", "Jodhpur"],
    "East Rajasthan": ["Ajmer", "Jaipur"],
    "Uttarakhand": ["Dehradun"],
    "West Uttar Pradesh": ["Bareilly", "Jhansi"],
    "East Uttar Pradesh": ["Lucknow"],
    "West Madhya Pradesh": ["Gwalior"],
    "East Madhya Pradesh": ["Satna"],
}


def main() -> dict:
    statements = json.loads((HERE / "imd_ground_frost.json").read_text())["statements"]
    with (HERE / "ground_check_nights.csv").open() as f:
        nights = {(r["town"], r["date"]): r for r in csv.DictReader(f)}
    out = []
    for s in statements:
        night = (date.fromisoformat(s["morning"]) - timedelta(days=1)).isoformat()
        towns = [t for sub in s["subdivisions"] for t in SUBDIVISION_STATIONS[sub]]
        rows = [nights[(t, night)] for t in towns if (t, night) in nights]
        out.append({
            "morning": s["morning"], "night": night, "subdivisions": s["subdivisions"],
            "stationsInSubdivisions": len(towns), "stationNightsScored": len(rows),
            "calls": dict(Counter(r["band"] for r in rows)),
            "airMinLe4": sum(int(r["cold"]) for r in rows),
            "clearView": sum(int(r["clearView"]) for r in rows),
            "satelliteLe0": sum(r["groundLe0"] == "1" for r in rows),
            "stations": [{"town": r["town"], "band": r["band"], "prob": float(r["prob"]),
                          "airMinC": float(r["airMinC"]), "satMinC": r["satMinC"] or None} for r in rows],
            "source": s["url"], "sourceType": s["sourceType"],
        })
    res = {"statements": len(statements), "matched": out}
    (HERE / "imd_check.json").write_text(json.dumps(res, indent=1) + "\n")
    return res


def markdown(res: dict) -> str:
    lines = ["| Morning (IMD) | Subdivisions | Station-nights scored | Our calls (red / amber / green) "
             "| Air min 4.0 °C or below | Satellite ground at or below 0 °C (of clear view) |",
             "|---|---|---:|---|---:|---|"]
    for m in res["matched"]:
        c = m["calls"]
        lines.append(f"| {m['morning']} | {', '.join(m['subdivisions'])} | {m['stationNightsScored']} "
                     f"| {c.get('red', 0)} / {c.get('amber', 0)} / {c.get('green', 0)} | {m['airMinLe4']} "
                     f"| {m['satelliteLe0']} of {m['clearView']} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(markdown(main()))
