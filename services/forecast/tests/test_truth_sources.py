"""truth_sources: SYNOP/METAR parsing on recorded responses (no network)."""
import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "model"))
import truth_sources as ts  # noqa: E402

DATA = Path(__file__).parent / "data" / "truth"
AMRITSAR = (DATA / "ogimet_42071_2026-12-15_17.txt").read_text()
CHURU = (DATA / "ogimet_42170_2023-01.txt").read_text()
METAR = json.loads((DATA / "metar_VIAR_2026-12-16.json").read_text())


def test_stations_cover_the_training_set():
    assert len(ts.STATIONS) == 20 and len(ts.BY_WMO) == 20
    assert ts.BY_WMO["42071"]["icao"] == "VIAR"


def test_parse_lines():
    rows = ts.parse_synop_lines(AMRITSAR)
    assert rows[0]["wmo"] == "42071"
    assert rows[0]["time"] == datetime(2026, 12, 15, 0, 0, tzinfo=UTC)
    assert not rows[0]["report"].endswith("=")


def test_official_minimum_amritsar():
    # 17 Dec 2026 03 UTC: "333 10191 20042" -> 4.2 C (the value IMD published)
    assert ts.official_min(AMRITSAR, date(2026, 12, 17)) == pytest.approx(4.2)
    assert ts.official_min(AMRITSAR, date(2026, 12, 15)) == pytest.approx(2.0)
    assert ts.official_min(AMRITSAR, date(2026, 12, 16)) == pytest.approx(8.7)
    assert ts.official_min(AMRITSAR, date(2026, 12, 20)) is None


def test_negative_minimum_and_air_temperature_churu():
    # Meteostat shows 0.0 here; the SYNOP minimum group says -2.5 C, the 08:30 air temp 0.0 C
    rows = ts.parse_synop_lines(CHURU)
    assert ts.official_min(rows, date(2023, 1, 15)) == pytest.approx(-2.5)
    assert ts.official_min(rows, date(2023, 1, 17)) == pytest.approx(-2.7)
    assert ts.synop_air_temp(rows[0]["report"]) == pytest.approx(0.0)
    assert ts.synop_air_temp(rows[3]["report"]) == pytest.approx(1.6)


def test_min_group_only_from_section_3():
    # dew point group 2sTdTdTd in section 1 must not be read as the minimum
    assert ts.synop_min_temp("AAXX 15004 42071 31/90 90000 10028 20028 40179 74544 333 58007") is None
    assert ts.synop_min_temp("AAXX 15034 42071 31993 20000 10068 20068 333 10191 2//// 58013") is None


def test_night_truth_prefers_synop_then_metar():
    t = ts.night_truth("42071", "2026-12-16", synop_text=AMRITSAR, metars=METAR)
    assert t["tminC"] == pytest.approx(4.2) and t["precisionC"] == 0.1 and "synop" in t["source"]
    assert t["morningDate"] == "2026-12-17"
    m = ts.night_truth("42071", "2026-12-16", synop_text=None, metars=METAR)
    assert m["tminC"] == 4.0 and m["precisionC"] == 1.0 and "metar" in m["source"]
    assert ts.night_truth("42071", "2026-12-16") is None


def test_metar_window_and_minimum_count():
    assert ts.metar_night_min(METAR, "2026-12-16") == 4.0
    assert ts.metar_night_min(METAR[:3], "2026-12-16") is None


def test_fetch_uses_cache_and_injected_getter(tmp_path):
    calls = []

    def fake(url):
        calls.append(url)
        return AMRITSAR

    b, e = datetime(2026, 12, 15, tzinfo=UTC), datetime(2026, 12, 17, 6, tzinfo=UTC)
    t1 = ts.fetch_synop_text("42071", b, e, cache_dir=tmp_path, fetch=fake)
    t2 = ts.fetch_synop_text("42071", b, e, cache_dir=tmp_path, fetch=fake)
    assert t1 == t2 == AMRITSAR and len(calls) == 1
    assert "block=42071" in calls[0] and "begin=202612150000" in calls[0]


def test_fetch_rejects_html(tmp_path):
    with pytest.raises(ts.FetchError):
        ts.fetch_synop_text("42071", datetime(2026, 12, 15), datetime(2026, 12, 16),
                            fetch=lambda url: "<html>limit</html>")


def test_metar_incomplete_night_is_not_scored():
    early = [m for m in METAR if m["reportTime"] < "2026-12-16T22"]
    assert len(early) >= 8
    assert ts.metar_night_min(early, "2026-12-16") is None
