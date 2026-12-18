"""Training rows from morning reports: which answers become a label, and what a row carries."""
from forecast import api, fieldtrain, steps

LUDHIANA = "30.75_75.75"
JALANDHAR = "31.25_75.50"


def _reports(report, date, answers, cell=LUDHIANA, source="volunteer", start=0, **extra):
    for i, seen in enumerate(answers, start):
        api.save_report(report(f"f_{source}_{i}", cell, date, seen, source=source, **extra))


def test_label_needs_three_answers_and_a_majority():
    assert fieldtrain.label(2, 0) is None and fieldtrain.label(2, 2) is None
    assert fieldtrain.label(3, 0) == 1 and fieldtrain.label(1, 3) == 0


def test_a_clear_night_becomes_one_row_with_the_nights_forecast(aws, report):
    risk = steps.score_area({"cellId": LUDHIANA}, "2023-01-16", "replay")
    _reports(report, "2023-01-16", ["yes", "yes", "unsure"])
    _reports(report, "2023-01-16", ["yes", "no"], source="relayed", lowLying=True)
    [row] = fieldtrain.rows_for_date("2023-01-16")
    assert (row["cellId"], row["date"], row["frost"], row["yes"], row["no"]) == (LUDHIANA, "2023-01-16", 1, 3, 1)
    assert row["lowShare"] == 0.5
    assert row["tminModelC"] == risk["tminModelC"] and row["sdC"] == risk["sdC"]
    assert row["frostProbModel"] == risk["frostProbModel"]
    assert row["cloud"] == risk["inputs"]["cloud_night"] and row["wind"] == risk["inputs"]["wind_night"]


def test_visitor_demo_and_simulated_answers_never_become_a_label(aws, report):
    _reports(report, "2023-01-16", ["yes"] * 4, source="visitor")
    _reports(report, "2023-01-16", ["yes"] * 4, source="demo")
    _reports(report, "2023-01-16", ["yes"] * 2)
    _reports(report, "2023-01-16", ["yes"] * 3, start=10, simulated=True)
    assert fieldtrain.rows_for_date("2023-01-16") == []


def test_ties_and_unsure_nights_are_left_out(aws, report):
    _reports(report, "2023-01-16", ["yes", "yes", "no", "no"])
    _reports(report, "2023-01-16", ["unsure"] * 5, cell=JALANDHAR)
    assert fieldtrain.rows_for_date("2023-01-16") == []


def test_rows_over_a_range_are_oldest_first_and_use_the_archive_when_no_risk_is_stored(aws, report):
    _reports(report, "2023-01-17", ["no", "no", "no"])
    _reports(report, "2023-01-16", ["yes", "yes", "yes"])
    rows = fieldtrain.training_rows("2023-01-15", "2023-01-18")
    assert [(r["date"], r["frost"]) for r in rows] == [("2023-01-16", 1), ("2023-01-17", 0)]
    assert all(r["sdC"] > 0 and 0 <= r["frostProbModel"] <= 1 for r in rows)
