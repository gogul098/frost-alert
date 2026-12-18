"""Download truth and archived forecasts for the Frost Alert EMOS model.

Run:  .venv/bin/python download.py            (stations + replay cells)
      .venv/bin/python download.py --stations (stations only)
      .venv/bin/python download.py --replay   (replay cells only)

Everything raw is cached under <repo>/data/raw/ (gitignored), so reruns are free.

Sources
- Truth: Meteostat bulk daily CSV (https://bulk.meteostat.net/v2/daily/<id>.csv.gz), station tmin.
- Forecast: Open-Meteo previous-runs API, `<var>_previous_day1` (the run made the day before),
  default (best_match) model.
  Measured on 2026-12-17: in the previous-runs archive, only `temperature_2m_previous_day1`
  reaches back to Dec 2022. Dew point, humidity, cloud, wind and precipitation `_previous_day1`
  are empty (null) until early 2024 (null on 2024-01-15, present on 2024-03-01).
  For the winters 2022-23 and 2023-24 those non-temperature variables are therefore taken from the
  Open-Meteo historical-forecast API (stitched short-lead forecasts, best_match). The temperature
  forecast (the main predictor) is a true previous-day forecast in every winter.
  Each row records where its humidity/cloud/wind came from (`aux_source`).
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
RAW = REPO / "data" / "raw"
MS_DIR = RAW / "meteostat"
OM_DIR = RAW / "openmeteo"
sys.path.insert(0, str(HERE.parent / "model"))
import emos  # noqa: E402  (pure-Python feature builder shared with inference)

PREV_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
HIST_URL = "https://historical-forecast-api.open-meteo.com/v1/forecast"
VARS = emos.HOURLY_VARS

# 20 plains stations with full Meteostat winter coverage 2022-23..2025-26 (checked 2026-12-17).
# Hill stations (Shimla, Mukteshwar) left out on purpose: not farmland, and they would dominate
# the cold-night count.
STATIONS = [
    ("42071", "Amritsar", "PB"), ("42099", "Ludhiana", "PB"), ("42101", "Patiala", "PB"),
    ("42103", "Ambala", "HR"), ("42105", "Chandigarh", "CH"), ("42111", "Dehradun", "UK"),
    ("42123", "Sri Ganganagar", "RJ"), ("42131", "Hisar", "HR"), ("42165", "Bikaner", "RJ"),
    ("42170", "Churu", "RJ"), ("42181", "New Delhi Palam", "DL"),
    ("42182", "New Delhi Safdarjung", "DL"), ("42189", "Bareilly", "UP"),
    ("42339", "Jodhpur", "RJ"), ("42343", "Ajmer", "RJ"), ("42348", "Jaipur", "RJ"),
    ("42361", "Gwalior", "MP"), ("42369", "Lucknow", "UP"), ("42463", "Jhansi", "UP"),
    ("42571", "Satna", "MP"),
]
WINTERS = [2022, 2023, 2024, 2025]  # winter Y = nights 1 Dec Y .. end Feb Y+1
AUX_FROM_PREV_RUNS_SINCE = date(2024, 3, 1)  # measured, see docstring
# measured: best_match previous-day temperature == gfs_seamless up to this night; newer blend from
# 2024-01-20 (nights 2023-12-29..2024-01-19 are missing from the archive)
GFS_ERA_LAST_NIGHT = date(2023, 12, 28)

# Replay: towns in Punjab / Haryana / north Rajasthan -> the 0.25 deg cell they fall in.
REPLAY_TOWNS = [
    ("Amritsar", 31.63, 74.87), ("Jalandhar", 31.33, 75.58), ("Ludhiana", 30.90, 75.85),
    ("Patiala", 30.34, 76.39), ("Bathinda", 30.21, 74.95), ("Sri Ganganagar", 29.91, 73.88),
    ("Hisar", 29.15, 75.72), ("Karnal", 29.69, 76.99), ("Faridkot", 30.67, 74.76),
    ("Firozpur", 30.92, 74.61), ("Moga", 30.82, 75.17), ("Sangrur", 30.25, 75.84),
    ("Gurdaspur", 32.04, 75.40), ("Hoshiarpur", 31.53, 75.91), ("Kapurthala", 31.38, 75.38),
    ("Tarn Taran", 31.45, 74.93), ("Mansa", 29.99, 75.39), ("Barnala", 30.38, 75.55),
    ("Fazilka", 30.40, 74.03), ("Muktsar", 30.47, 74.52), ("Abohar", 30.14, 74.20),
    ("Hanumangarh", 29.58, 74.32), ("Sirsa", 29.53, 75.03), ("Fatehabad", 29.52, 75.45),
    ("Jind", 29.32, 76.31), ("Kaithal", 29.80, 76.40), ("Kurukshetra", 29.97, 76.85),
    ("Ambala", 30.38, 76.78), ("Yamunanagar", 30.13, 77.28), ("Panipat", 29.39, 76.97),
    ("Sonipat", 28.99, 77.02), ("Rohtak", 28.89, 76.61), ("Bhiwani", 28.79, 76.13),
    ("Nawanshahr", 31.12, 76.12), ("Rupnagar", 30.97, 76.53), ("Fatehgarh Sahib", 30.65, 76.39),
    ("Malerkotla", 30.53, 75.88), ("Zira", 30.97, 74.99), ("Phagwara", 31.22, 75.77),
    ("Batala", 31.82, 75.20), ("Pathankot", 32.27, 75.65), ("Suratgarh", 29.32, 73.90),
    ("Nohar", 29.18, 74.77), ("Bhadra", 29.11, 75.17), ("Tohana", 29.71, 75.90),
    ("Narwana", 29.60, 76.12), ("Rajpura", 30.48, 76.59), ("Samana", 30.15, 76.19),
    ("Jalalabad", 30.61, 74.26), ("Ellenabad", 29.45, 74.66),
]
REPLAY_START, REPLAY_END = "2023-01-13", "2023-01-20"

SESSION = requests.Session()
SESSION.headers["User-Agent"] = "frost-alert-training/1.0"


def get_json(url: str, params: dict, cache: Path, sleep_s: float = 2.0):
    """GET with on-disk cache, sequential sleeps and exponential backoff on 429/5xx."""
    if cache.exists():
        return json.loads(cache.read_text())
    for attempt in range(8):
        r = SESSION.get(url, params=params, timeout=120)
        if r.status_code == 200:
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(r.text)
            time.sleep(sleep_s)
            return r.json()
        wait = min(30 * 2 ** attempt, 600) if r.status_code == 429 else 10 * (attempt + 1)
        print(f"  HTTP {r.status_code} {r.text[:120]!r}; retry in {wait}s", flush=True)
        time.sleep(wait)
    raise RuntimeError(f"giving up on {url} {params}")


def ensure_meteostat() -> None:
    MS_DIR.mkdir(parents=True, exist_ok=True)
    lite = MS_DIR / "stations_lite.json.gz"
    if not lite.exists():
        lite.write_bytes(SESSION.get("https://bulk.meteostat.net/v2/stations/lite.json.gz",
                                     timeout=120).content)
    for sid, _, _ in STATIONS:
        f = MS_DIR / f"daily_{sid}.csv.gz"
        if not f.exists():
            r = SESSION.get(f"https://bulk.meteostat.net/v2/daily/{sid}.csv.gz", timeout=120)
            r.raise_for_status()
            f.write_bytes(r.content)
            time.sleep(0.5)


def station_meta() -> dict[str, dict]:
    return {s["id"]: s for s in json.load(gzip.open(MS_DIR / "stations_lite.json.gz"))}


def read_meteostat(sid: str) -> pd.DataFrame:
    cols = ["date", "tavg", "tmin", "tmax", "prcp", "snow", "wdir", "wspd", "wpgt", "pres", "tsun"]
    d = pd.read_csv(MS_DIR / f"daily_{sid}.csv.gz", names=cols, parse_dates=["date"])
    return d[["date", "tmin", "tmax"]]


def window(y: int) -> tuple[str, str]:
    # nights from 1 Dec y to last day of Feb y+1; need hours up to 08:00 on 1 Mar
    return f"{y}-12-01", f"{y + 1}-03-01"


def fetch_point(lat: float, lon: float, start: str, end: str, tag: str) -> tuple[dict, str]:
    """Hourly forecast series (Asia/Kolkata) for one point, merged from the two archives.

    Returns ({"hourly": {...plain variable names...}, "elevation": ...}, aux_source)."""
    prev = get_json(PREV_URL, {
        "latitude": lat, "longitude": lon, "timezone": "Asia/Kolkata",
        "start_date": start, "end_date": end,
        "hourly": ",".join(f"{v}_previous_day1" for v in VARS),
    }, OM_DIR / f"prev_{tag}_{start}_{end}.json")
    hourly = {"time": prev["hourly"]["time"]}
    for v in VARS:
        hourly[v] = prev["hourly"][f"{v}_previous_day1"]
    aux_source = "previous_day1"
    if date.fromisoformat(start) < AUX_FROM_PREV_RUNS_SINCE:
        hist = get_json(HIST_URL, {
            "latitude": lat, "longitude": lon, "timezone": "Asia/Kolkata",
            "start_date": start, "end_date": end,
            "hourly": ",".join(v for v in VARS if v != "temperature_2m"),
        }, OM_DIR / f"hist_{tag}_{start}_{end}.json")
        assert hist["hourly"]["time"] == hourly["time"]
        for v in VARS:
            if v == "temperature_2m":
                continue
            hourly[v] = [a if a is not None else b for a, b in zip(hourly[v], hist["hourly"][v])]
        aux_source = "historical_forecast"
    return {"hourly": hourly, "elevation": prev["elevation"],
            "grid_lat": prev["latitude"], "grid_lon": prev["longitude"]}, aux_source


def build_station_table() -> pd.DataFrame:
    meta = station_meta()
    rows = []
    for sid, name, state in STATIONS:
        m = meta[sid]["location"]
        lat, lon = m["latitude"], m["longitude"]
        truth = read_meteostat(sid).set_index("date")["tmin"]
        for y in WINTERS:
            start, end = window(y)
            print(f"{sid} {name} winter {y}-{(y + 1) % 100:02d}", flush=True)
            resp, aux = fetch_point(lat, lon, start, end, f"st{sid}")
            d = date.fromisoformat(start)
            last = date(y + 1, 3, 1) - timedelta(days=1)
            while d <= last:
                f = emos.night_features(resp["hourly"], d.isoformat(), lat, lon, resp["elevation"],
                                        src_gfs=int(d <= GFS_ERA_LAST_NIGHT))
                rows.append({
                    "station": sid, "name": name, "state": state,
                    "winter": f"{y}-{(y + 1) % 100:02d}", "date": d.isoformat(), "aux_source": aux,
                    "obs_tmin_next": truth.get(pd.Timestamp(d + timedelta(days=1))),
                    "obs_tmin_same": truth.get(pd.Timestamp(d)),
                    **(f or {}),
                })
                d += timedelta(days=1)
    df = pd.DataFrame(rows)
    out = RAW / "station_nights.csv"
    df.to_csv(out, index=False)
    print(f"wrote {out} ({len(df)} rows)")
    return df


def replay_cells() -> list[dict]:
    seen: dict[str, dict] = {}
    cells = []
    for town, lat, lon in REPLAY_TOWNS:
        cid = emos.cell_id(lat, lon)
        if cid in seen:
            seen[cid]["towns"].append(town)
            continue
        clat, clon = emos.cell_centre(cid)
        c = {"cellId": cid, "lat": clat, "lon": clon, "towns": [town]}
        seen[cid] = c
        cells.append(c)
    return cells


def fetch_replay_cell(c: dict) -> tuple[dict, str]:
    return fetch_point(c["lat"], c["lon"], REPLAY_START, REPLAY_END, f"cell{c['cellId']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stations", action="store_true")
    ap.add_argument("--replay", action="store_true")
    a = ap.parse_args()
    both = not (a.stations or a.replay)
    ensure_meteostat()
    if a.stations or both:
        build_station_table()
    if a.replay or both:
        for c in replay_cells():
            print(f"replay cell {c['cellId']} {c['towns']}", flush=True)
            fetch_replay_cell(c)


if __name__ == "__main__":
    main()
