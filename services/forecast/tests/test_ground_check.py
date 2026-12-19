"""The ground check (GROUND_CHECK.md): its tables equal the counts in the committed per-night result.
Skipped when the result file or the groundcheck virtualenv is absent."""
import csv
import json
from collections import Counter
from pathlib import Path

import pytest

FORECAST = Path(__file__).resolve().parents[1]
GROUNDCHECK = FORECAST / "training" / "groundcheck"
NIGHTS = GROUNDCHECK / "ground_check_nights.csv"
SUMMARY = GROUNDCHECK / "ground_check_summary.json"
DOC = FORECAST / "GROUND_CHECK.md"

pytestmark = pytest.mark.skipif(not NIGHTS.exists() or not (GROUNDCHECK / ".venv").exists(),
                                reason="ground check result or its virtualenv not present")

LABEL = {"green": "Called green", "amber": "Called amber", "red": "Called red",
         1: "Air minimum 4.0 °C or below", 0: "Air minimum above 4.0 °C"}


@pytest.fixture(scope="module")
def rows():
    with NIGHTS.open() as f:
        return list(csv.DictReader(f))


def _counts(rows, key, col="groundLe0"):
    n, clear, hit = Counter(), Counter(), Counter()
    for r in rows:
        k = key(r)
        n[k] += 1
        if r[col] != "":
            clear[k] += 1
            hit[k] += int(r[col])
    return n, clear, hit


def test_the_result_covers_every_scored_station_night(rows):
    assert len(rows) == 6780
    assert sum(int(r["cold"]) for r in rows) == 248
    assert len({(r["station"], r["date"]) for r in rows}) == 6780


@pytest.mark.parametrize(("key", "labels"), [(lambda r: r["band"], ["green", "amber", "red"]),
                                             (lambda r: int(r["cold"]), [1, 0])], ids=["byCall", "byAirMin"])
def test_the_headline_tables_equal_the_result_file(rows, key, labels):
    doc = DOC.read_text()
    n, clear, hit = _counts(rows, key)
    for k in labels:
        assert f"| {LABEL[k]} | {n[k]} | {clear[k]} | {hit[k]} |" in doc, LABEL[k]


def test_the_winter_tables_and_summary_equal_the_result_file(rows):
    doc = DOC.read_text()
    summary = json.loads(SUMMARY.read_text())
    for winter, t in summary["T4_byWinter"].items():
        part = [r for r in rows if r["winter"] == winter]
        n, clear, hit = _counts(part, lambda r: r["band"])
        for band in ("green", "amber", "red"):
            assert t["byBand"][band]["nights"] == n[band]
            assert t["byBand"][band]["clearView"] == clear[band]
            assert t["byBand"][band]["groundLe0"] == hit[band]
            assert f"| {winter} | {LABEL[band]} | {n[band]} | {clear[band]} | {hit[band]} |" in doc
    clear_all = sum(r["clearView"] == "1" for r in rows)
    assert summary["T3_clearView"]["all"]["clearView"] == clear_all
