"""Fetch MODIS night land-surface temperature (LST) at our 20 stations, no account needed.

Source: Microsoft Planetary Computer, collection `modis-11A1-061` (MOD11A1 = Terra, MYD11A1 = Aqua,
collection 6.1, 1 km sinusoidal grid). Items are found with the public STAC API and the
cloud-optimised GeoTIFFs are read with anonymous SAS tokens. For every item we fetch the TIFF
header and then one byte range that covers only the 512x512 blocks holding station pixels, so a
whole tile is never downloaded.

For each station we keep the 3x3 block of raw values centred on the station's pixel, for
LST_Night_1km (DN, K = DN * 0.02, 0 = fill) and QC_Night (bit flags), plus Night_view_time
(local solar hours * 10, 255 = fill) on every 7th day only (to document overpass times).

Run (from this folder):  .venv/bin/python -I fetch_lst.py            (all four winters)
                         .venv/bin/python -I fetch_lst.py --check    (compare reader with rasterio)
Output: data/raw/stac/*.json (search results), data/raw/lst/<item id>.json (station pixels).
"""

from __future__ import annotations

import argparse
import http.client
import json
import math
import struct
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RAW = HERE / "data" / "raw"
INDEX = HERE.parent.parent / "model" / "season_index.json"

STAC = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
SAS = "https://planetarycomputer.microsoft.com/api/sas/v1/token/modiseuwest/modis-061-cogs"
COLLECTION = "modis-11A1-061"
WINTERS = {"2022-23": ("2022-12-01", "2023-02-28"), "2023-24": ("2023-12-01", "2024-02-29"),
           "2024-25": ("2024-12-01", "2025-02-28"), "2025-26": ("2025-12-01", "2026-02-28")}
ASSETS = ["LST_Night_1km", "QC_Night"]
VIEW_TIME_EVERY = 7  # Night_view_time on every 7th day of the winter only
UA = {"User-Agent": "groundcheck-lst-pixels/1.0"}

# MODIS sinusoidal grid (MODIS Land tiles, 1200 x 1200 pixels of ~926.6 m)
R_EARTH = 6371007.181
TILE_M = 1111950.5197665233
PIX_M = TILE_M / 1200
X_MIN, Y_MAX = -20015109.354, 10007554.677


def station_pixel(lat: float, lon: float) -> tuple[int, int, int, int]:
    """-> (h, v, row, col) of the 1 km pixel containing (lat, lon)."""
    x = R_EARTH * math.radians(lon) * math.cos(math.radians(lat))
    y = R_EARTH * math.radians(lat)
    h = int((x - X_MIN) // TILE_M)
    v = int((Y_MAX - y) // TILE_M)
    col = int((x - (X_MIN + h * TILE_M)) // PIX_M)
    row = int(((Y_MAX - v * TILE_M) - y) // PIX_M)
    return h, v, row, col


def stations() -> list[dict]:
    idx = json.loads(INDEX.read_text())
    out = []
    for t in idx["towns"]:
        h, v, row, col = station_pixel(t["lat"], t["lon"])
        out.append({"wmo": t["station"], "town": t["town"], "lat": t["lat"], "lon": t["lon"],
                    "h": h, "v": v, "row": row, "col": col})
    return out


# ---------------------------------------------------------------- polite HTTP

class Limiter:
    """At most `rate` requests per second across all threads."""

    def __init__(self, rate: float):
        self.gap = 1.0 / rate
        self.lock = threading.Lock()
        self.next = 0.0

    def wait(self) -> None:
        with self.lock:
            now = time.monotonic()
            t = max(now, self.next)
            self.next = t + self.gap
        if t > now:
            time.sleep(t - now)


LIMIT = Limiter(5.0)
N_REQ = [0]


def fetch(url: str, data: bytes | None = None, headers: dict | None = None, tries: int = 6) -> bytes:
    hdr = dict(UA, **(headers or {}))
    for k in range(tries):
        LIMIT.wait()
        N_REQ[0] += 1
        try:
            req = urllib.request.Request(url, data=data, headers=hdr)
            # Fixed https STAC and SAS hosts, so bandit B310 (file:// or custom schemes) does not apply.
            with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310  # nosec B310
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 404):
                raise
            if e.code == 403 and k >= 2:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(min(60, 2 ** (k + 1)))
    raise RuntimeError(f"giving up after {tries} tries: {url.split('?')[0]}")


_LOCAL = threading.local()


def get_range(url: str, lo: int, hi: int, tries: int = 6) -> bytes:
    """GET bytes lo..hi (inclusive) over a kept-alive HTTPS connection (one per thread)."""
    u = urllib.parse.urlsplit(url)
    path = f"{u.path}?{u.query}"
    for k in range(tries):
        LIMIT.wait()
        N_REQ[0] += 1
        conn = getattr(_LOCAL, "conn", None)
        try:
            if conn is None:
                conn = _LOCAL.conn = http.client.HTTPSConnection(u.netloc, timeout=60)
            conn.request("GET", path, headers=dict(UA, Range=f"bytes={lo}-{hi}"))
            r = conn.getresponse()
            body = r.read()
            if r.status in (200, 206):
                return body
            if r.status in (400, 401, 404) or (r.status == 403 and k >= 2):
                raise RuntimeError(f"HTTP {r.status} for {u.path}")
        except (http.client.HTTPException, OSError):
            if conn is not None:
                conn.close()
            _LOCAL.conn = None
        time.sleep(min(60, 2 ** (k + 1)))
    raise RuntimeError(f"giving up after {tries} tries: {u.path}")


class Token:
    def __init__(self):
        self.lock = threading.Lock()
        self.tok, self.exp = "", datetime(2000, 1, 1, tzinfo=UTC)

    def get(self) -> str:
        with self.lock:
            if datetime.now(UTC) > self.exp - timedelta(minutes=8):
                d = json.loads(fetch(SAS))
                self.tok = d["token"]
                self.exp = datetime.fromisoformat(d["msft:expiry"].replace("Z", "+00:00"))
            return self.tok


TOKEN = Token()


# ---------------------------------------------------------------- STAC search

def search(winter: str, pts: list[dict]) -> list[dict]:
    """All MOD11A1/MYD11A1 items for the winter touching any station; cached."""
    cache = RAW / "stac" / f"{winter}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    start, end = WINTERS[winter]
    body = {"collections": [COLLECTION], "limit": 1000,
            "intersects": {"type": "MultiPoint", "coordinates": [[p["lon"], p["lat"]] for p in pts]},
            "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z"}
    items, url, payload = [], STAC, body
    while True:
        d = json.loads(fetch(url, json.dumps(payload).encode(), {"Content-Type": "application/json"}))
        for f in d["features"]:
            p = f["properties"]
            platform = {"MOD11A1": "terra", "MYD11A1": "aqua"}[f["id"].split(".")[0]]  # some items lack it
            items.append({"id": f["id"], "platform": platform, "date": p["start_datetime"][:10],
                          "start": p["start_datetime"], "end": p["end_datetime"],
                          "h": p["modis:horizontal-tile"], "v": p["modis:vertical-tile"],
                          "hrefs": {a: f["assets"][a]["href"] for a in ASSETS + ["Night_view_time"]}})
        nxt = [lk for lk in d.get("links", []) if lk.get("rel") == "next"]
        if not nxt:
            break
        url, payload = nxt[0]["href"], nxt[0].get("body", payload)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(items))
    return items


# ---------------------------------------------------------------- minimal COG reader

TYPES = {1: (1, "B"), 2: (1, "B"), 3: (2, "H"), 4: (4, "I"), 5: (8, "Q"), 6: (1, "b"), 7: (1, "B"),
         8: (2, "h"), 9: (4, "i"), 10: (8, "q"), 11: (4, "f"), 12: (8, "d"), 16: (8, "Q"), 17: (8, "q"),
         18: (8, "Q")}
NEEDED_TAGS = {256, 257, 259, 317, 322, 323, 324, 325}


def _ifd(buf: bytes) -> dict:
    """First IFD of a little-endian classic TIFF or BigTIFF (full-resolution image)."""
    if buf[:2] != b"II":
        raise ValueError("not little-endian TIFF")
    big = struct.unpack_from("<H", buf, 2)[0] == 43
    if big:
        off = struct.unpack_from("<Q", buf, 8)[0]
        n, pos, esz, cfmt, vsz = struct.unpack_from("<Q", buf, off)[0], off + 8, 20, "<HHQ", 8
    else:
        off = struct.unpack_from("<I", buf, 4)[0]
        n, pos, esz, cfmt, vsz = struct.unpack_from("<H", buf, off)[0], off + 2, 12, "<HHI", 4
    tags = {}
    for i in range(n):
        e = pos + i * esz
        tag, typ, cnt = struct.unpack_from(cfmt, buf, e)
        if tag not in NEEDED_TAGS:
            continue
        size, fmt = TYPES[typ]
        vpos = e + struct.calcsize(cfmt)
        if size * cnt > vsz:
            vpos = struct.unpack_from("<Q" if big else "<I", buf, vpos)[0]
        if vpos + size * cnt > len(buf):
            raise ValueError("header longer than fetched")
        tags[tag] = struct.unpack_from(f"<{cnt}{fmt}", buf, vpos)
    return tags


def read_windows(href: str, windows: dict[str, tuple[int, int]], dtype) -> dict[str, list[int]]:
    """3x3 raw values around each (row, col): one header request, then one request per run of
    adjacent blocks that hold station pixels."""
    url = f"{href}?{TOKEN.get()}"
    try:
        t = _ifd(get_range(url, 0, 16383))
    except ValueError:
        t = _ifd(get_range(url, 0, 262143))
    if t.get(259, (1,))[0] not in (8, 32946):
        raise ValueError(f"unexpected compression {t.get(259)}")
    predictor = t.get(317, (1,))[0]
    width, tw, th = t[256][0], t[322][0], t[323][0]
    offsets, counts = t[324], t[325]
    across = -(-width // tw)
    need = set()
    for r, c in windows.values():
        for rr in (r - 1, r, r + 1):
            for cc in (c - 1, c, c + 1):
                need.add((rr // th) * across + cc // tw)
    runs: list[list[int]] = []
    for i in sorted(need, key=lambda j: offsets[j]):
        if runs and offsets[i] - (offsets[runs[-1][-1]] + counts[runs[-1][-1]]) < 16384:
            runs[-1].append(i)
        else:
            runs.append([i])
    data = {}
    for run in runs:
        lo, hi = offsets[run[0]], offsets[run[-1]] + counts[run[-1]]
        span = get_range(url, lo, hi - 1)
        for i in run:
            data[i] = span[offsets[i] - lo: offsets[i] - lo + counts[i]]
    blocks = {}
    for i in need:
        raw = zlib.decompress(data[i])
        a = np.frombuffer(raw, dtype=dtype).reshape(th, tw).copy()
        if predictor == 2:
            a = np.cumsum(a, axis=1, dtype=dtype)
        blocks[i] = a
    out = {}
    for k, (r, c) in windows.items():
        vals = []
        for rr in (r - 1, r, r + 1):
            for cc in (c - 1, c, c + 1):
                b = blocks[(rr // th) * across + cc // tw]
                vals.append(int(b[rr % th, cc % tw]))
        out[k] = vals
    return out


DTYPES = {"LST_Night_1km": np.uint16, "QC_Night": np.uint8, "Night_view_time": np.uint8}


def fetch_item(item: dict, pts: list[dict], day_no: int) -> Path:
    dest = RAW / "lst" / f"{item['id']}.json"
    if dest.exists():
        return dest
    mine = {p["wmo"]: (p["row"], p["col"]) for p in pts if (p["h"], p["v"]) == (item["h"], item["v"])}
    rec = {k: item[k] for k in ("id", "platform", "date", "start", "end", "h", "v")}
    rec["pixels"] = {}
    assets = ASSETS + (["Night_view_time"] if day_no % VIEW_TIME_EVERY == 0 else [])
    for a in assets:
        vals = read_windows(item["hrefs"][a], mine, DTYPES[a])
        for wmo, v in vals.items():
            rec["pixels"].setdefault(wmo, {})[a] = v
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(rec, separators=(",", ":")))
    return dest


def run(winters: list[str], workers: int) -> None:
    pts = stations()
    tiles = {(p["h"], p["v"]) for p in pts}
    for w in winters:
        items = [i for i in search(w, pts) if (i["h"], i["v"]) in tiles]
        start = date.fromisoformat(WINTERS[w][0])
        todo = [i for i in items if not (RAW / "lst" / f"{i['id']}.json").exists()]
        print(f"{w}: {len(items)} items, {len(todo)} to fetch", flush=True)
        t0, done = time.time(), 0
        with ThreadPoolExecutor(workers) as ex:
            futs = [ex.submit(fetch_item, i, pts, (date.fromisoformat(i["date"]) - start).days) for i in todo]
            for f in futs:
                f.result()
                done += 1
                if done % 100 == 0:
                    print(f"  {done}/{len(todo)}  {N_REQ[0]} requests  {time.time() - t0:.0f}s", flush=True)


def check() -> None:
    """Compare the minimal reader with rasterio/GDAL on a few items (needs rasterio)."""
    import rasterio
    pts = stations()
    items = search("2022-23", pts)
    for item in [i for i in items if i["date"] == "2023-01-16"][:4]:
        mine = {p["wmo"]: (p["row"], p["col"]) for p in pts if (p["h"], p["v"]) == (item["h"], item["v"])}
        for a in ASSETS + ["Night_view_time"]:
            got = read_windows(item["hrefs"][a], mine, DTYPES[a])
            with rasterio.open(f"{item['hrefs'][a]}?{TOKEN.get()}") as ds:
                for wmo, (r, c) in mine.items():
                    ref = ds.read(1, window=((r - 1, r + 2), (c - 1, c + 2))).ravel().tolist()
                    assert ref == got[wmo], (item["id"], a, wmo, ref, got[wmo])
        print("ok", item["id"], len(mine), "stations")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--winter", action="append", choices=list(WINTERS))
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    if a.check:
        check()
        sys.exit(0)
    run(a.winter or list(WINTERS), a.workers)
