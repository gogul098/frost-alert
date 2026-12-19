"""Morning truth for Frost Alert: the station's official overnight minimum. Stdlib only.

Primary: the WMO SYNOP report at 03 UTC (08:30 IST), fetched from OGIMET
(https://www.ogimet.com/cgi-bin/getsynop). The minimum is the section-3 group 2snTnTnTn (tenths
of a degree, sign digit 1 = below zero). This is the minimum-thermometer reading IMD publishes
for the night. Example: Amritsar on 17 Dec 2026, "333 10191 20042" -> minimum 4.2 C.

Fallback: airport METAR (https://aviationweather.gov/api/data/metar), used only where SYNOP is
missing. METAR gives whole degrees every 30-60 min, so its night minimum is the lowest REPORTED
reading. That is coarser and usually a little warmer than the true minimum. Each value is
labelled with its source and precision. Measured 2026-12-18: a 480-hour METAR request returned
only the last ~400 reports (about 8.5 days for a half-hourly airport), so METAR cannot
backfill far.

Night convention: the night that starts on the evening of D is scored by the minimum reported
on the morning of D+1.

Politeness: one OGIMET call at a time, at least MIN_INTERVAL_S apart, a descriptive
User-Agent, and an optional on-disk cache so the same period is never fetched twice.
Use `fetch=` to inject a fake getter in tests or in the runtime.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

OGIMET_URL = "https://www.ogimet.com/cgi-bin/getsynop"
METAR_URL = "https://aviationweather.gov/api/data/metar"
USER_AGENT = "frost-alert/1.0 (hackathon research; contact via repo)"
MIN_INTERVAL_S = 10.0
TIMEOUT_S = 30.0

# The 20 training stations. icao = nearest airport with METAR (None if none known); airports can
# sit some km from the WMO station, so METAR is only a fallback.
STATIONS = [
    {"wmo": "42071", "name": "Amritsar", "state": "PB", "lat": 31.6333, "lon": 74.8667, "icao": "VIAR"},
    {"wmo": "42099", "name": "Ludhiana", "state": "PB", "lat": 30.8667, "lon": 75.9333, "icao": "VILD"},
    {"wmo": "42101", "name": "Patiala", "state": "PB", "lat": 30.3333, "lon": 76.4667, "icao": None},
    {"wmo": "42103", "name": "Ambala", "state": "HR", "lat": 30.3833, "lon": 76.7667, "icao": "VIAM"},
    {"wmo": "42105", "name": "Chandigarh", "state": "CH", "lat": 30.7333, "lon": 76.8833, "icao": "VICG"},
    {"wmo": "42111", "name": "Dehradun", "state": "UK", "lat": 30.3167, "lon": 78.0333, "icao": "VIDN"},
    {"wmo": "42123", "name": "Sri Ganganagar", "state": "RJ", "lat": 29.9167, "lon": 73.9167, "icao": None},
    {"wmo": "42131", "name": "Hisar", "state": "HR", "lat": 29.1667, "lon": 75.7333, "icao": None},
    {"wmo": "42165", "name": "Bikaner", "state": "RJ", "lat": 28.0, "lon": 73.3, "icao": "VIBK"},
    {"wmo": "42170", "name": "Churu", "state": "RJ", "lat": 28.25, "lon": 74.9167, "icao": None},
    {"wmo": "42181", "name": "New Delhi Palam", "state": "DL", "lat": 28.5667, "lon": 77.1167, "icao": "VIDP"},
    {"wmo": "42182", "name": "New Delhi Safdarjung", "state": "DL", "lat": 28.5833, "lon": 77.2, "icao": None},
    {"wmo": "42189", "name": "Bareilly", "state": "UP", "lat": 28.3667, "lon": 79.4, "icao": "VIBY"},
    {"wmo": "42339", "name": "Jodhpur", "state": "RJ", "lat": 26.3, "lon": 73.0167, "icao": "VIJO"},
    {"wmo": "42343", "name": "Ajmer", "state": "RJ", "lat": 26.45, "lon": 74.6167, "icao": None},
    {"wmo": "42348", "name": "Jaipur", "state": "RJ", "lat": 26.8167, "lon": 75.8, "icao": "VIJP"},
    {"wmo": "42361", "name": "Gwalior", "state": "MP", "lat": 26.2333, "lon": 78.25, "icao": "VIGR"},
    {"wmo": "42369", "name": "Lucknow", "state": "UP", "lat": 26.75, "lon": 80.8833, "icao": "VILK"},
    {"wmo": "42463", "name": "Jhansi", "state": "UP", "lat": 25.45, "lon": 78.5833, "icao": None},
    {"wmo": "42571", "name": "Satna", "state": "MP", "lat": 24.5667, "lon": 80.8333, "icao": "VIST"},
]
BY_WMO = {s["wmo"]: s for s in STATIONS}

_last_call: dict[str, float] = {}


class FetchError(Exception):
    """Network or service failure (retryable by the caller)."""


# ---------------------------------------------------------------- HTTP (polite, cached)
def _http_get(url: str, timeout: float = TIMEOUT_S) -> str:
    if not url.startswith("https://"):
        raise ValueError(f"only https addresses are fetched, not {url[:40]}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    # Only https, to a fixed host, so bandit B310 (file:// or custom schemes) does not apply.
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310  # nosec B310
        return r.read().decode("utf-8", "replace")


def _polite_get(url: str, host: str, fetch: Callable[[str], str] | None = None,
                min_interval: float = MIN_INTERVAL_S, retries: int = 3) -> str:
    get = fetch or _http_get
    for attempt in range(retries):
        wait = _last_call.get(host, 0.0) + min_interval - time.monotonic()
        if wait > 0 and fetch is None:
            time.sleep(wait)
        try:
            text = get(url)
            _last_call[host] = time.monotonic()
            return text
        except urllib.error.HTTPError as e:  # 429 / 5xx: back off and retry
            _last_call[host] = time.monotonic()
            if e.code not in (429, 500, 501, 502, 503, 504) or attempt == retries - 1:
                raise FetchError(f"{host} HTTP {e.code}") from e
            time.sleep(min_interval * (2 ** attempt) if fetch is None else 0)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            _last_call[host] = time.monotonic()
            if attempt == retries - 1:
                raise FetchError(f"{host}: {e}") from e
            time.sleep(min_interval if fetch is None else 0)
    raise FetchError(host)


def ogimet_url(wmo: str, begin: datetime, end: datetime) -> str:
    q = {"block": wmo, "begin": begin.strftime("%Y%m%d%H%M"), "end": end.strftime("%Y%m%d%H%M")}
    return f"{OGIMET_URL}?{urllib.parse.urlencode(q)}"


def fetch_synop_text(wmo: str, begin: datetime, end: datetime, cache_dir: str | Path | None = None,
                     fetch: Callable[[str], str] | None = None) -> str:
    """Raw OGIMET getsynop text for one station and UTC period (cached if cache_dir is given).
    Do not cache a period that includes the last 24 h: late reports may still arrive."""
    cache = None
    if cache_dir is not None:
        cache = Path(cache_dir) / f"synop_{wmo}_{begin:%Y%m%d%H}_{end:%Y%m%d%H}.txt"
        if cache.exists():
            return cache.read_text()
    text = _polite_get(ogimet_url(wmo, begin, end), "ogimet", fetch)
    if text.lstrip().startswith("<") or "Status: 5" in text[:200]:
        raise FetchError(f"ogimet returned a page, not SYNOP lines: {text[:120]!r}")
    if cache is not None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(text)
    return text


def fetch_metar(icao: str, hours: int = 36, fetch: Callable[[str], str] | None = None) -> list[dict]:
    url = f"{METAR_URL}?{urllib.parse.urlencode({'ids': icao, 'format': 'json', 'hours': hours})}"
    text = _polite_get(url, "aviationweather", fetch, min_interval=2.0)
    return json.loads(text) if text.strip() else []


# ---------------------------------------------------------------- SYNOP parsing
def parse_synop_lines(text: str) -> list[dict]:
    """OGIMET lines 'IIiii,YYYY,MM,DD,HH,mm,AAXX ...=' -> [{wmo, time (UTC), report}]."""
    out = []
    for line in text.splitlines():
        parts = line.strip().split(",", 6)
        if len(parts) < 7 or not parts[0].isdigit():
            continue
        try:
            t = datetime(int(parts[1]), int(parts[2]), int(parts[3]), int(parts[4]), int(parts[5]),
                         tzinfo=UTC)
        except ValueError:
            continue
        out.append({"wmo": parts[0], "time": t, "report": parts[6].strip().rstrip("=")})
    return out


def _sections(report: str) -> tuple[list[str], list[str]]:
    """-> (section 1 groups, section 3 groups) of a land SYNOP (AAXX)."""
    toks = report.split()
    if "AAXX" in toks:
        toks = toks[toks.index("AAXX") + 3:]  # skip AAXX YYGGi IIiii
    s1: list[str] = []
    s3: list[str] = []
    cur = s1
    for g in toks:
        if g == "333":
            cur = s3
            continue
        if g in ("555", "444"):
            break
        cur.append(g)
    return s1, s3


def _temp_group(g: str, lead: str) -> float | None:
    if len(g) != 5 or g[0] != lead or g[1] not in "01" or not g[2:].isdigit():
        return None
    v = int(g[2:]) / 10.0
    return -v if g[1] == "1" else v


def synop_min_temp(report: str) -> float | None:
    """Section-3 group 2snTnTnTn (the overnight minimum in the 03 UTC report)."""
    _, s3 = _sections(report)
    for g in s3:
        if g[0] == "2":
            return _temp_group(g, "2")
        if g[0] > "2":
            break
    return None


def synop_air_temp(report: str) -> float | None:
    """Section-1 group 1snTTT (air temperature at observation time)."""
    s1, _ = _sections(report)
    for g in s1[2:]:  # after iRiXhVV and Nddff (00fff for strong wind starts with 0)
        if g[0] == "1":
            return _temp_group(g, "1")
    return None


def official_min(text_or_rows, morning: date) -> float | None:
    """Minimum from the 03 UTC (08:30 IST) SYNOP on the morning date, or None if missing."""
    rows = parse_synop_lines(text_or_rows) if isinstance(text_or_rows, str) else text_or_rows
    for r in rows:
        t = r["time"]
        if t.date() == morning and t.hour == 3 and t.minute == 0:
            v = synop_min_temp(r["report"])
            if v is not None:
                return v
    return None


# ---------------------------------------------------------------- METAR parsing
def metar_night_min(metars: list[dict], night_date: str, min_reports: int = 8) -> float | None:
    """Lowest METAR temperature from 18:00 IST on night_date to 08:30 IST next morning
    (12:30 UTC D .. 03:00 UTC D+1). Whole degrees. None if fewer than `min_reports`."""
    d = date.fromisoformat(night_date)
    start = datetime(d.year, d.month, d.day, 12, 30, tzinfo=UTC)
    end = start + timedelta(hours=14, minutes=30)
    temps, last = [], None
    for m in metars:
        if m.get("temp") is None or m.get("obsTime") is None:
            continue
        t = datetime.fromtimestamp(int(m["obsTime"]), tz=UTC)
        if start <= t <= end:
            temps.append(float(m["temp"]))
            last = t if last is None or t > last else last
    # the night must be complete: a report within the last hour of the window
    if last is None or last < end - timedelta(hours=1):
        return None
    return min(temps) if len(temps) >= min_reports else None


# ---------------------------------------------------------------- one night
def night_truth(wmo: str, night_date: str, synop_text: str | None = None,
                metars: list[dict] | None = None) -> dict | None:
    """-> {station, nightDate, morningDate, tminC, source, precisionC} or None.
    SYNOP Tn first; METAR only if SYNOP has no minimum for that morning."""
    morning = date.fromisoformat(night_date) + timedelta(days=1)
    base = {"station": wmo, "nightDate": night_date, "morningDate": morning.isoformat()}
    if synop_text:
        v = official_min(synop_text, morning)
        if v is not None:
            return {**base, "tminC": v, "source": "synop-03UTC-Tn (OGIMET)", "precisionC": 0.1}
    if metars:
        v = metar_night_min(metars, night_date)
        if v is not None:
            return {**base, "tminC": v, "source": f"metar-lowest-report ({BY_WMO.get(wmo, {}).get('icao')})",
                    "precisionC": 1.0}
    return None
