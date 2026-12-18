"""Fetch official station minima (SYNOP 03 UTC Tn via OGIMET) for the 20 stations.

Run:  .venv/bin/python fetch_truth.py           (4 training winters + Dec 2026; ~85 calls, 10 s apart)
Cached under <repo>/data/raw/ogimet/ (gitignored). Writes <repo>/data/raw/synop_tn.csv with one row
per station and morning: station, morningDate, nightDate, tn (C), air03 (C, the 08:30 IST reading).
"""
import csv
import sys
from datetime import datetime, timedelta, UTC
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "model"))
import truth_sources as ts  # noqa: E402

RAW = HERE.parents[2] / "data" / "raw"
CACHE = RAW / "ogimet"
PERIODS = [(datetime(y, 12, 1, tzinfo=UTC), datetime(y + 1, 3, 1, 6, tzinfo=UTC))
           for y in (2022, 2023, 2024, 2025)]
PERIODS.append((datetime(2026, 11, 30, tzinfo=UTC), datetime(2026, 12, 17, 6, tzinfo=UTC)))


def main() -> None:
    rows = []
    for st in ts.STATIONS:
        for b, e in PERIODS:
            try:
                text = ts.fetch_synop_text(st["wmo"], b, e, cache_dir=CACHE)
            except ts.FetchError as err:
                print(f"{st['wmo']} {b:%Y-%m}: {err}", flush=True)
                continue
            got = 0
            for r in ts.parse_synop_lines(text):
                if r["time"].hour == 3 and r["time"].minute == 0:
                    tn = ts.synop_min_temp(r["report"])
                    rows.append({"station": st["wmo"], "morningDate": r["time"].date().isoformat(),
                                 "nightDate": (r["time"].date() - timedelta(days=1)).isoformat(),
                                 "tn": "" if tn is None else tn,
                                 "air03": "" if (a := ts.synop_air_temp(r["report"])) is None else a})
                    got += tn is not None
            print(f"{st['wmo']} {st['name']} {b:%Y-%m}: {got} minima", flush=True)
    out = RAW / "synop_tn.csv"
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["station", "morningDate", "nightDate", "tn", "air03"])
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
