from datetime import date

import pytest

from farmers.stage import stage_for


@pytest.mark.parametrize(
    ("crop", "days", "stage"),
    [
        ("potato", 0, "early"),
        ("potato", 29, "early"),
        ("potato", 30, "mid"),
        ("potato", 75, "mid"),
        ("potato", 76, "late"),
        ("mustard", 34, "early"),
        ("mustard", 35, "mid"),
        ("mustard", 90, "mid"),
        ("mustard", 91, "late"),
    ],
)
def test_stage_boundaries(crop, days, stage):
    sown = date(2026, 10, 1)
    night = date.fromordinal(sown.toordinal() + days)
    assert stage_for(crop, sown, night) == stage


def test_accepts_iso_strings():
    assert stage_for("potato", "2026-11-05", "2026-12-18") == "mid"


def test_sowing_after_the_night_moves_back_whole_years():
    # sown 5 Nov 2026, replaying 16 Jan 2023: read as sown 5 Nov 2022, 72 days earlier
    assert stage_for("potato", "2026-11-05", "2023-01-16") == "mid"
    # sown 20 Dec 2026 -> 20 Dec 2022, 27 days before the night
    assert stage_for("mustard", "2026-12-20", "2023-01-16") == "early"


def test_year_shift_stops_at_the_first_year_not_after_the_night():
    # 10 Jan 2026 -> 10 Jan 2023, six days before the night (not 10 Jan 2022)
    assert stage_for("potato", "2026-01-10", "2023-01-16") == "early"


def test_sowing_later_in_the_same_year_goes_back_one_year():
    # 20 Jan 2023 is after 16 Jan 2023, so it is read as 20 Jan 2022: 361 days
    assert stage_for("mustard", "2023-01-20", "2023-01-16") == "late"


def test_leap_day_sowing_shifts_to_28_february():
    # 29 Feb 2024 -> 28 Feb 2023, 30 days before 30 Mar 2023
    assert stage_for("potato", "2024-02-29", "2023-03-30") == "mid"


def test_unknown_crop_is_rejected():
    with pytest.raises(ValueError, match="unknown crop"):
        stage_for("wheat", "2026-11-05", "2026-12-18")
