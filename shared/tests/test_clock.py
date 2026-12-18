from datetime import datetime

import pytest

from frostkit import clock


@pytest.mark.parametrize(
    ("timestamp", "expected"),
    [
        ("2026-12-18T11:59:59+05:30", "2026-12-17"),
        ("2026-12-18T12:00:00+05:30", "2026-12-18"),
        ("2026-12-18T23:30:00+05:30", "2026-12-18"),
        ("2026-12-18T00:10:00+05:30", "2026-12-17"),
        ("2026-12-18T06:45:00+00:00", "2026-12-18"),  # 12:15 IST
    ],
)
def test_night_date_rolls_over_at_noon_ist(timestamp, expected):
    assert clock.night_date(datetime.fromisoformat(timestamp)) == expected


def test_now_can_be_pinned(at):
    at("2026-12-18T16:30:00+05:30")
    assert clock.iso() == "2026-12-18T16:30:00+05:30"
    assert clock.today() == "2026-12-18"
    assert clock.night_date() == "2026-12-18"


def test_iso_is_ist_whole_seconds():
    assert clock.iso(datetime.fromisoformat("2026-12-18T10:45:02.913+00:00")) == "2026-12-18T16:15:02+05:30"


@pytest.mark.parametrize("bad", ["2026-1-5", "2026-02-30", "20261218", "", None])
def test_parse_date_is_strict(bad):
    with pytest.raises(ValueError):
        clock.parse_date(bad)


def test_add_days_crosses_months_and_years():
    assert clock.add_days("2023-01-01", -1) == "2022-12-31"
    assert clock.add_days("2024-02-28", 1) == "2024-02-29"
