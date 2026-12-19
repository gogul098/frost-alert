"""Where a night's forecast comes from: the model files (archives) or Open-Meteo (live).

Model files are the training agent's output, read-only here. They are read from
`s3://$BUCKET/model/...` when `MODEL_SOURCE=s3`, otherwise from `frostkit.paths.model_dir()`
(`MODEL_DIR`, the bundled `model_data/`, or the source tree). Each file is read once per process.

An archived area-night is found in this order:
1. the season file (season/ or season_extra/, listed in season_index.json) of the station in
   that area (its winter's held-out
   coefficients: fitted without that station and that winter, so a replayed area and the
   town's winter strip show the same chance);
2. a replay file (its top-level `coefficients`).
Every archived night carries its features; the stored numbers are `emos.predict` of them with
the coefficients the file names, so re-scoring reproduces them.
"""
from __future__ import annotations

import json
import math
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

import emos
from frostkit import aws, clock, paths
from frostkit.errors import RetryableError

FINAL_COEFFICIENTS = "coefficients.json"
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
FORECAST_DAYS = 4  # tonight's night ends at 08:00 tomorrow; two more nights after it
TIMEOUT_S = 10.0
SOURCE_ARCHIVE = "replay"
SOURCE_LIVE = "live"

_cache: dict[str, Any] = {}


def clear_cache() -> None:
    _cache.clear()


# ---------------------------------------------------------------- model files
def _from_s3() -> bool:
    return os.environ.get("MODEL_SOURCE", "").lower() == "s3"


def load(relpath: str) -> Any:
    """A JSON model file by its path inside the model folder, e.g. `season/hisar.json`."""
    key = f"file:{relpath}"
    if key not in _cache:
        if _from_s3():
            body = aws.client("s3").get_object(Bucket=aws.bucket(), Key=f"model/{relpath}")["Body"]
            _cache[key] = json.loads(body.read())
        else:
            _cache[key] = json.loads((paths.model_dir() / relpath).read_text())
    return _cache[key]


def _names(folder: str) -> list[str]:
    """Stems of the JSON files in `replay/` or `season/`, sorted."""
    key = f"list:{folder}"
    if key not in _cache:
        if _from_s3():
            pages = aws.client("s3").get_paginator("list_objects_v2").paginate(
                Bucket=aws.bucket(), Prefix=f"model/{folder}/")
            keys = [o["Key"] for page in pages for o in page.get("Contents", [])]
            names = [k.rsplit("/", 1)[1][:-5] for k in keys if k.endswith(".json")]
        else:
            names = [p.stem for p in (paths.model_dir() / folder).glob("*.json")]
        _cache[key] = sorted(names)
    return _cache[key]


def coefficients(relpath: str = FINAL_COEFFICIENTS) -> dict:
    return load(relpath)


def accuracy() -> dict:
    return load("accuracy.json")


def stations() -> list[dict]:
    """The 20 stations in `season_index.json` order: {station, town, state, lat, lon, cellId,
    file, slug}. `slug` names the strip (`amritsar`); `file` is in season/ or season_extra/."""
    if "stations" not in _cache:
        _cache["stations"] = [{**t, "slug": t["file"].rsplit("/", 1)[-1].removesuffix(".json")}
                              for t in load("season_index.json")["towns"]]
    return _cache["stations"]


def season_towns() -> list[str]:
    return [s["slug"] for s in stations()]


def season_file(town: str) -> dict | None:
    station = next((s for s in stations() if s["slug"] == town), None)
    return load(station["file"]) if station else None


def station_areas() -> list[dict]:
    """One entry per station area, in index order: {cellId, station, towns, lat, lon}. Two
    stations in one area (the New Delhi pair) keep both names; the first one scores the area."""
    areas: dict[str, dict] = {}
    for s in stations():
        area = areas.setdefault(s["cellId"], {"cellId": s["cellId"], "station": s["station"], "towns": [],
                                              "lat": s["lat"], "lon": s["lon"], "file": s["file"]})
        area["towns"].append(s["town"])
    return list(areas.values())


def replay_files() -> list[str]:
    return _names("replay")


def replay_dates() -> list[str]:
    return sorted({d for name in replay_files() for d in load(f"replay/{name}.json")["nights"]})


def season_dates() -> list[str]:
    return sorted({row["date"] for s in stations() for w in load(s["file"])["winters"] for row in w["nightsDetail"]})


def station_name(station_id: str | None) -> str | None:
    return next((s["town"] for s in stations() if s["station"] == station_id), None)


def station_cells() -> dict[str, str]:
    """Station ID -> area."""
    return {s["station"]: s["cellId"] for s in stations()}


# ---------------------------------------------------------------- archive index
def _index() -> dict[tuple[str, str], dict]:
    """(cellId, date) -> where that area-night is stored. Season entries overwrite replay ones."""
    if "index" in _cache:
        return _cache["index"]
    index: dict[tuple[str, str], dict] = {}
    for name in replay_files():
        doc = load(f"replay/{name}.json")
        coeffs = doc["coefficients"]
        for cell in doc["cells"]:
            for i, row in enumerate(cell["nights"]):
                index[(cell["cellId"], row["date"])] = {
                    "archive": {"kind": "replay", "file": f"replay/{name}.json"},
                    "cellId": cell["cellId"], "towns": cell["towns"], "coefficients": coeffs,
                    "rows": cell["nights"], "i": i,
                }
    slugs = {s["file"]: s["slug"] for s in stations()}
    for area in station_areas():
        cid = area["cellId"]
        for winter in load(area["file"])["winters"]:
            for i, row in enumerate(winter["nightsDetail"]):
                index[(cid, row["date"])] = {
                    "archive": {"kind": "season", "town": slugs[area["file"]], "winter": winter["winter"]},
                    "cellId": cid, "towns": area["towns"], "coefficients": winter["coefficients"],
                    "rows": winter["nightsDetail"], "i": i,
                }
    _cache["index"] = index
    _cache["dates"] = {d for (_, d) in index}
    return index


def is_archived(date: str) -> bool:
    _index()
    return date in _cache["dates"]


def archived_cells(date: str) -> set[str]:
    return {cid for (cid, d) in _index() if d == date}


def has_archive(cell_id: str, date: str) -> bool:
    return (cell_id, date) in _index()


def archive(cell_id: str, date: str) -> dict | None:
    """An archived area-night ready for `score.make_risk`, or None if it is not archived.

    -> {cellId, date, lat, lon, towns, features, following, coefficients, coefficientsFile,
        source, archive}. `following` holds the next nights of the same series, as long as
    they are consecutive."""
    entry = _index().get((cell_id, date))
    if entry is None:
        return None
    rows, i = entry["rows"], entry["i"]
    following = []
    for step, row in enumerate(rows[i + 1:i + 3], start=1):
        if row["date"] != clock.add_days(date, step):
            break
        following.append({"date": row["date"], "features": row["features"]})
    lat, lon = emos.cell_centre(cell_id)
    return {
        "cellId": cell_id,
        "date": date,
        "lat": lat,
        "lon": lon,
        "towns": list(entry["towns"]),
        "features": rows[i]["features"],
        "following": following,
        "coefficients": coefficients(entry["coefficients"]),
        "coefficientsFile": entry["coefficients"],
        "source": SOURCE_ARCHIVE,
        "archive": dict(entry["archive"]),
    }


def station_reading(cell_id: str, date: str) -> dict | None:
    """The station's measured minimum for an archived area-night -> {observedTminC, station,
    stationId, truthSource ("synop" | "meteostat" in the model files), quotable}."""
    entry = _index().get((cell_id, date))
    if entry and entry["archive"]["kind"] == "season":
        row = entry["rows"][entry["i"]]
        if row.get("observedTminC") is not None:
            station_id = next(s["station"] for s in stations() if s["cellId"] == cell_id)
            return {"observedTminC": row["observedTminC"], "station": entry["towns"][0], "stationId": station_id,
                    "truthSource": row.get("truthSource"), "quotable": row.get("truthQuotable", True)}
    cells = station_cells()
    for name in replay_files():
        for station in load(f"replay/{name}.json").get("stationTruth", []):
            value = station["observedTminC"].get(date)
            if value is not None and cells.get(station["station"]) == cell_id:
                return {"observedTminC": value, "station": station["name"], "stationId": station["station"],
                        "truthSource": (station.get("truthSource") or {}).get(date), "quotable": True}
    return None


def towns() -> list[dict]:
    """Every named place with archived data: replay areas at the area centre, season towns at
    their station. -> [{name, lat, lon, cellId}] sorted by name."""
    out: dict[str, dict] = {}
    for name in replay_files():
        for cell in load(f"replay/{name}.json")["cells"]:
            lat, lon = emos.cell_centre(cell["cellId"])
            for town in cell["towns"]:
                out[town] = {"name": town, "lat": lat, "lon": lon, "cellId": cell["cellId"]}
    for s in stations():
        out[s["town"]] = {"name": s["town"], "lat": s["lat"], "lon": s["lon"], "cellId": s["cellId"]}
    return sorted(out.values(), key=lambda t: t["name"])


def town_names(cell_id: str) -> list[str]:
    return [t["name"] for t in towns() if t["cellId"] == cell_id]


def area_names(cell_id: str) -> list[str]:
    """The names an area may be shown under in public, all from the model files in the repo and in a
    fixed order: its station towns (index order), then its replay-file towns (file order). Never a
    village typed at sign-up. [] for an area with no named place."""
    names = _cache.get("areaNames")
    if names is None:
        names = {}
        for area in station_areas():
            names.setdefault(area["cellId"], []).extend(area["towns"])
        for name in replay_files():
            for cell in load(f"replay/{name}.json")["cells"]:
                listed = names.setdefault(cell["cellId"], [])
                listed.extend(t for t in cell["towns"] if t not in listed)
        _cache["areaNames"] = names
    return list(names.get(cell_id, []))


def area_label(cell_id: str) -> str:
    """An area's public name: its first curated name, else "Area near <the closest named place>" from
    the area centre (the area ID if there is no named place at all)."""
    names = area_names(cell_id)
    if names:
        return names[0]
    try:
        lat, lon = emos.cell_centre(cell_id)
    except ValueError:
        return cell_id
    scale = math.cos(math.radians(lat))
    places = towns()  # sorted by name, so a tie goes to the first name
    if not places:
        return cell_id
    near = min(places, key=lambda t: (t["lat"] - lat) ** 2 + ((t["lon"] - lon) * scale) ** 2)
    return f"Area near {near['name']}"


# ---------------------------------------------------------------- live
def _http_get(url: str, timeout: float) -> bytes:
    if not url.startswith("https://"):
        raise ValueError(f"only https addresses are fetched, not {url[:40]}")
    # Only https, to a fixed host, so bandit B310 (file:// or custom schemes) does not apply.
    with urllib.request.urlopen(url, timeout=timeout) as response:  # noqa: S310  # nosec B310
        return response.read()


def fetch_live(lat: float, lon: float) -> dict:
    """One deterministic Open-Meteo forecast at the area centre (the kind the model was tested
    on). HTTP 429, 5xx and network failures raise RetryableError for the state machine."""
    query = urllib.parse.urlencode({
        "latitude": f"{lat:.4f}",
        "longitude": f"{lon:.4f}",
        "hourly": ",".join(emos.HOURLY_VARS),
        "timezone": "Asia/Kolkata",
        "forecast_days": FORECAST_DAYS,
    })
    try:
        return json.loads(_http_get(f"{OPEN_METEO_URL}?{query}", TIMEOUT_S))
    except urllib.error.HTTPError as err:
        if err.code == 429 or err.code >= 500:
            raise RetryableError(f"open-meteo answered {err.code}") from err
        raise
    except (urllib.error.URLError, TimeoutError) as err:
        raise RetryableError(f"open-meteo unreachable: {err}") from err


def live(cell_id: str, date: str, response: dict | None = None) -> dict:
    """Tonight's forecast for an area from Open-Meteo, in the same shape as `archive`."""
    lat, lon = emos.cell_centre(cell_id)
    response = response if response is not None else fetch_live(lat, lon)
    nights = []
    for step in range(3):
        day = clock.add_days(date, step)
        features = emos.features_from_forecast(response, day, lat=lat, lon=lon)
        if features is None:
            break
        nights.append({"date": day, "features": features})
    if not nights:
        raise ValueError(f"the forecast does not cover the night of {date}")
    return {
        "cellId": cell_id,
        "date": date,
        "lat": lat,
        "lon": lon,
        "towns": [],
        "features": nights[0]["features"],
        "following": nights[1:],
        "coefficients": coefficients(),
        "coefficientsFile": FINAL_COEFFICIENTS,
        "source": SOURCE_LIVE,
        "archive": None,
    }
