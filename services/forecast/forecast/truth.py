"""Automatic morning truth: each station's overnight minimum from its 08:30 IST (03 UTC) SYNOP
report on OGIMET, written onto that area's Risk for the night.

Parsing and the URL come from `truth_sources` (model/, the training agent's); only the fetch
loop lives here: one GET per station, one after another, 8 s timeout, a pause between calls,
stop at the time budget or at the first HTTP 429 and hand back what is left in `remaining`.

Airport cross-check: one METAR request for every station area that has an airport gives
`metarMinC`, the lowest whole-degree report over the night. It becomes the reading
(`observedSource: "metar"`) only when there is still no SYNOP minimum after 11:00 IST that
morning, and it can never overwrite a SYNOP reading.
"""
from __future__ import annotations

import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from datetime import date as _date

import truth_sources

from forecast import learn, sources, store
from frostkit import clock, log
from frostkit.errors import RetryableError

SOURCE = "synop"
METAR = "metar"
METAR_FALLBACK_AT = "11:00"  # IST on the morning after the night
TIMEOUT_S = 8.0
BUDGET_S = 100.0
PAUSE_S = 2.0
USER_AGENT = "frost-alert/1.0"

_sleep = time.sleep
_monotonic = time.monotonic


class Throttled(RetryableError):
    """OGIMET answered 429: stop asking for the rest of this pass."""


def parse_synop_min(text: str, morning: str | None = None) -> float | None:
    """The night minimum from an OGIMET getsynop reply: group 2snTTT after `333` of the 03 UTC
    report (of `morning`, YYYY-MM-DD, if given). The 2-group before `333` is the dew point."""
    for row in truth_sources.parse_synop_lines(text):
        at = row["time"]
        if at.hour == 3 and at.minute == 0 and (morning is None or at.date().isoformat() == morning):
            value = truth_sources.synop_min_temp(row["report"])
            if value is not None:
                return value
    return None


def _get(url: str) -> str:
    if not url.startswith("https://"):
        raise ValueError(f"only https addresses are fetched, not {url[:40]}")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    # Only https, to a fixed host, so bandit B310 (file:// or custom schemes) does not apply.
    with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:  # noqa: S310  # nosec B310
        return response.read().decode("utf-8", "replace")


def fetch_station(wmo: str, morning_date: str) -> float | None:
    """One GET for the station's 03 UTC report on `morning_date`; None if it has no minimum (yet).
    429 raises Throttled; 5xx, timeouts and error pages raise RetryableError."""
    morning = _date.fromisoformat(morning_date)
    at = datetime(morning.year, morning.month, morning.day, 3, tzinfo=UTC)
    try:
        text = _get(truth_sources.ogimet_url(wmo, at, at))
    except urllib.error.HTTPError as err:
        if err.code == 429:
            raise Throttled("ogimet answered 429") from err
        raise RetryableError(f"ogimet answered {err.code}") from err
    except (urllib.error.URLError, TimeoutError, OSError) as err:
        raise RetryableError(f"ogimet unreachable: {err}") from err
    if text.lstrip().startswith("<"):
        raise RetryableError("ogimet sent a page, not SYNOP lines")
    return parse_synop_min(text, morning_date)


def _metar_hours(night: str) -> int:
    """Hours of METAR history that reach back to 18:00 IST on the night's evening."""
    start = datetime.fromisoformat(f"{night}T18:00:00+05:30")
    return max(18, min(48, math.ceil((clock.now() - start).total_seconds() / 3600) + 1))


def fetch_metar_mins(icaos: list[str], night: str) -> dict[str, float]:
    """One GET for all `icaos` -> {icao: lowest reported temperature 18:00-08:30 IST}, whole
    degrees, only where the airport reported often enough (`truth_sources.metar_night_min`)."""
    query = urllib.parse.urlencode({"ids": ",".join(icaos), "format": "json", "hours": _metar_hours(night)})
    try:
        text = _get(f"{truth_sources.METAR_URL}?{query}")
    except urllib.error.HTTPError as err:
        raise (Throttled if err.code == 429 else RetryableError)(f"aviationweather answered {err.code}") from err
    except (urllib.error.URLError, TimeoutError, OSError) as err:
        raise RetryableError(f"aviationweather unreachable: {err}") from err
    reports = json.loads(text) if text.strip() else []
    by_icao: dict[str, list[dict]] = {}
    for report in reports:
        by_icao.setdefault(report.get("icaoId"), []).append(report)
    found = {icao: truth_sources.metar_night_min(by_icao.get(icao, []), night) for icao in icaos}
    return {icao: value for icao, value in found.items() if value is not None}


def _icao(area: dict) -> str | None:
    return (truth_sources.BY_WMO.get(area["station"]) or {}).get("icao")


def cross_check(night: str, called: list[tuple[dict, dict]], synop_written: set[str]) -> dict:
    """Airport readings for the called station areas that have an airport. Stores `metarMinC`
    (fetched once per night); after METAR_FALLBACK_AT it becomes the reading where no SYNOP came."""
    out = {"written": 0, "promoted": 0}
    with_airport = [(area, risk) for area, risk in called if _icao(area)]
    wanted = [_icao(area) for area, risk in with_airport if risk["metarMinC"] is None]
    fetched = fetch_metar_mins(wanted, night) if wanted else {}
    fallback_due = clock.iso() >= f"{clock.add_days(night, 1)}T{METAR_FALLBACK_AT}:00+05:30"
    for area, risk in with_airport:
        value = risk["metarMinC"] if risk["metarMinC"] is not None else fetched.get(_icao(area))
        if value is None:
            continue
        fields = {} if risk["metarMinC"] is not None else {"metarMinC": value}
        has_synop = risk["observedSource"] == SOURCE or area["station"] in synop_written
        if fallback_due and not has_synop and risk["observedSource"] in (None, METAR):
            fields |= {"observedTminC": value, "observedSource": METAR, "observedStation": area["station"],
                       "observedAt": clock.iso()}
        if fields and store.put_truth(area["cellId"], night, fields, keep_synop="observedSource" in fields):
            out["written"] += "metarMinC" in fields
            out["promoted"] += "observedSource" in fields
    return out


def fetch_truth(night: str, budget_s: float = BUDGET_S) -> dict:
    """Write the SYNOP minimum onto every station area's Risk for `night`. Areas with no call that
    night, or already holding a SYNOP reading, are not fetched. Idempotent; never raises for a
    station. -> {night, written, already, noCall, missing, remaining} (station ids in the lists)."""
    out = {"night": night, "written": 0, "already": 0, "noCall": 0, "missing": [], "remaining": []}
    if sources.is_archived(night):
        out["skipped"] = "archived night: its reading is in the model files"
        return out
    morning = clock.add_days(night, 1)
    todo, called, synop_written = [], [], set()
    for area in sources.station_areas():
        risk = store.get_risk(area["cellId"], night)
        if risk is None or risk.get("band") is None:
            out["noCall"] += 1
            continue
        called.append((area, risk))
        if risk["observedSource"] == SOURCE:
            out["already"] += 1
        else:
            todo.append(area)
    started = _monotonic()
    for k, area in enumerate(todo):
        if _monotonic() - started + TIMEOUT_S + (PAUSE_S if k else 0) > budget_s:
            out["remaining"] += [a["station"] for a in todo[k:]]
            break
        if k:
            _sleep(PAUSE_S)
        try:
            value = fetch_station(area["station"], morning)
        except Throttled:
            out["remaining"] += [a["station"] for a in todo[k:]]
            break
        except RetryableError as err:
            log.error("truth_fetch_failed", err, station=area["station"], night=night)
            out["remaining"].append(area["station"])
            continue
        if value is None:
            out["missing"].append(area["station"])
            continue
        store.put_truth(area["cellId"], night, {"observedTminC": value, "observedSource": SOURCE,
                                                "observedStation": area["station"], "observedAt": clock.iso()})
        synop_written.add(area["station"])
        out["written"] += 1
    if _monotonic() - started + TIMEOUT_S <= budget_s:
        try:
            out["metar"] = cross_check(night, called, synop_written)
        except RetryableError as err:
            log.error("metar_fetch_failed", err, night=night)
            out["metar"] = {"failed": str(err)}
    if learn.enabled():
        out["areasCorrected"] = learn.apply_truth(night)["areasUpdated"]
    log.event("truth_fetched", **{k: v for k, v in out.items() if k != "night"}, night=night)
    return out
