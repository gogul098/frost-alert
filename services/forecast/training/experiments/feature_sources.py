"""When is each model input known? Standard library only, so the leakage test runs anywhere.

The protocol (services/forecast/RESEARCH.md, "Data and inputs") allows only inputs known by
16:30 IST on evening D (the target is the official minimum reported on the morning of D+1).
Every input a benchmark candidate uses is declared here with the latest time its source could be
dated, as a function of D. `check_inputs` raises if any of them is later than the cut-off, and
the benchmark runner calls it before fitting anything.

Times are naive datetimes in IST (Asia/Kolkata).
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta

CUTOFF_H, CUTOFF_M = 16, 30          # 16:30 IST on evening D
PREVIOUS_DAY1_LEAD = timedelta(hours=24)   # Open-Meteo *_previous_day1: issued >= 24 h before valid time


def cutoff(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, CUTOFF_H, CUTOFF_M)


def _at(d: date, h: int, m: int = 0, days: int = 0) -> datetime:
    return datetime(d.year, d.month, d.day, h, m) + timedelta(days=days)


@dataclass(frozen=True)
class Source:
    kind: str                         # "forecast", "observation", "static" or "derived"
    latest: Callable[[date], datetime]  # latest issue time (forecast) or observation time, IST
    note: str
    existing: bool = False            # an emos-v1 input the protocol allows as-is


# emos-v1 inputs (protocol: "the existing previous-day forecast variables", coordinates,
# day-of-year terms, src_gfs). Forecast times are the previous_day1 bound: the latest valid
# hour minus 24 h. Before 1 Mar 2024 dew point, humidity, cloud and wind come from the
# historical-forecast archive (model card, limit 3); that is the existing emos-v1 data, unchanged.
EXISTING = {
    "tmin_fc": Source("forecast", lambda d: _at(d, 8, days=1) - PREVIOUS_DAY1_LEAD,
                      "lowest forecast 2 m temperature 18:00 D - 08:00 D+1, previous_day1 run", True),
    "dew20": Source("forecast", lambda d: _at(d, 20) - PREVIOUS_DAY1_LEAD, "dew point at 20:00 D", True),
    "rh20": Source("forecast", lambda d: _at(d, 20) - PREVIOUS_DAY1_LEAD, "humidity at 20:00 D", True),
    "cloud_night": Source("forecast", lambda d: _at(d, 8, days=1) - PREVIOUS_DAY1_LEAD,
                          "mean cloud 18:00 D - 08:00 D+1", True),
    "wind_night": Source("forecast", lambda d: _at(d, 8, days=1) - PREVIOUS_DAY1_LEAD,
                         "mean wind 18:00 D - 08:00 D+1", True),
    "tmax_day": Source("forecast", lambda d: _at(d, 17) - PREVIOUS_DAY1_LEAD, "max 08:00-17:00 D", True),
    "doy_sin": Source("static", lambda d: _at(d, 0), "calendar", True),
    "doy_cos": Source("static", lambda d: _at(d, 0), "calendar", True),
    "lat": Source("static", lambda d: _at(d, 0), "station position", True),
    "lon": Source("static", lambda d: _at(d, 0), "station position", True),
    "elev": Source("static", lambda d: _at(d, 0), "station position", True),
    "src_gfs": Source("static", lambda d: _at(d, 0), "archive era flag", True),
}

# Inputs added by the benchmark (C1, C3, C5).
NEW = {
    "t20": Source("forecast", lambda d: _at(d, 20) - PREVIOUS_DAY1_LEAD,
                  "temperature_2m_previous_day1 at 20:00 IST on D (previous_day1 in every winter)"),
    "dpd20": Source("derived", lambda d: max(NEW["t20"].latest(d), EXISTING["dew20"].latest(d)),
                    "t20 - dew20"),
    "prev_obs": Source("observation", lambda d: _at(d, 8, 30),
                       "official minimum in the 03 UTC (08:30 IST) SYNOP of the morning of D"),
    "prev_err": Source("derived", lambda d: max(_at(d, 8, 30), EXISTING["tmin_fc"].latest(d - timedelta(days=1))),
                       "forecast minimum for night D-1 minus the official minimum of the morning of D"),
    "prev_missing": Source("derived", lambda d: _at(d, 8, 30), "1 if prev_obs or prev_err is unavailable"),
}

# Declared but never built: C6 as written (12 UTC GEFS run on D = 17:30 IST, after the cut-off).
# Kept so the test can show the check rejects it.
NOT_BUILT = {
    "gefs_sd_12utc": Source("forecast", lambda d: _at(d, 17, 30),
                            "GEFS 12 UTC run on D, initialised 17:30 IST (published hours later)"),
}

SOURCES = {**EXISTING, **NEW}


class LeakageError(AssertionError):
    pass


def check_inputs(names: list[str], days: list[date], sources: dict | None = None) -> None:
    """Raise LeakageError if any input is undeclared or its source time is after 16:30 IST on D."""
    sources = SOURCES if sources is None else sources
    for n in names:
        if n not in sources:
            raise LeakageError(f"input {n!r} has no declared source time")
        for d in days:
            t = sources[n].latest(d)
            if t > cutoff(d):
                raise LeakageError(f"input {n!r} on evening {d}: source time {t} is after {cutoff(d)}")


def check_row_provenance(evening: str, prev_obs_time: str | None, prev_fc_night: str | None) -> None:
    """Row-level check on the built table: the previous-morning reading and the forecast used for
    the error must both predate the cut-off of evening D."""
    d = date.fromisoformat(evening)
    if prev_obs_time:
        t = datetime.fromisoformat(prev_obs_time)
        if t > cutoff(d):
            raise LeakageError(f"{evening}: previous-morning reading dated {t}")
    if prev_fc_night:
        n = date.fromisoformat(prev_fc_night)
        if n >= d or EXISTING["tmin_fc"].latest(n) > cutoff(d):
            raise LeakageError(f"{evening}: error uses the forecast for night {n}")
