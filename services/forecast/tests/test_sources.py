"""Model files and archives: replay parity, the lookup order, towns, station readings, live input."""
import io
import json
import urllib.error
from pathlib import Path

import pytest

import emos
from forecast import sources
from forecast.score import make_risk
from frostkit.errors import RetryableError

MODEL = Path(__file__).resolve().parents[1] / "model"
DATA = Path(__file__).resolve().parent / "data"
REPLAY = json.loads((MODEL / "replay" / "2023-01-16.json").read_text())
INDEX = json.loads((MODEL / "season_index.json").read_text())
SEASON_CELLS = {t["cellId"] for t in INDEX["towns"]}
META = {"date": "2023-01-16", "lat": 0.0, "lon": 0.0, "source": "replay", "computedAt": "t"}


def _replay_nights():
    for cell in REPLAY["cells"]:
        for night in cell["nights"]:
            yield cell["cellId"], night


@pytest.mark.parametrize(("coeffs_file", "stored"), [
    (REPLAY["coefficients"], lambda n: n),
    (REPLAY["mainModelCoefficients"], lambda n: n["mainModel"]),
])
def test_replay_parity(coeffs_file, stored):
    """Every replay night's features through make_risk reproduce the file's stored numbers."""
    coeffs = sources.coefficients(coeffs_file)
    checked = 0
    for cell_id, night in _replay_nights():
        risk = make_risk(night["features"], coeffs, 0.0, {**META, "cellId": cell_id})
        want = stored(night)
        assert risk["tminC"] == pytest.approx(want["tminC"], abs=0.01)
        assert risk["sdC"] == pytest.approx(want["sdC"], abs=0.01)
        assert risk["frostProb"] == pytest.approx(want["frostProb"], abs=0.01)
        assert risk["band"] == want["band"]
        assert risk["rainOrCloudyNight"] == night["rainOrCloudyNight"]
        checked += 1
    assert checked == 200


def test_replay_area_uses_the_coefficients_the_file_names():
    cell = next(c for c in REPLAY["cells"] if c["cellId"] not in SEASON_CELLS)
    found = sources.archive(cell["cellId"], "2023-01-16")
    assert found["archive"] == {"kind": "replay", "file": "replay/2023-01-16.json"}
    assert found["coefficientsFile"] == REPLAY["coefficients"]
    assert found["source"] == "replay"
    assert found["towns"] == cell["towns"]
    assert (found["lat"], found["lon"]) == emos.cell_centre(cell["cellId"])
    assert [f["date"] for f in found["following"]] == ["2023-01-17", "2023-01-18"]
    assert found["features"] == cell["nights"][1]["features"]


def test_every_station_is_first_class():
    """All 20 stations from season_index.json; the two New Delhi stations share one area, scored once."""
    assert len(sources.season_towns()) == len(INDEX["towns"]) == 20
    areas = sources.station_areas()
    assert len(areas) == len(SEASON_CELLS) == 19
    delhi = next(a for a in areas if a["cellId"] == "28.50_77.00")
    assert delhi["towns"] == ["New Delhi Palam", "New Delhi Safdarjung"] and delhi["station"] == "42181"
    found = sources.archive("28.50_77.00", "2026-01-10")
    assert found["towns"] == delhi["towns"] and found["archive"]["town"] == "new-delhi-palam"
    assert sources.station_name("42182") == "New Delhi Safdarjung" and sources.station_name("x") is None


def test_station_area_reads_the_season_strip_first():
    """Hisar's area on the hero night is scored as on Hisar's strip (station and winter held out)."""
    hisar = json.loads((MODEL / "season" / "hisar.json").read_text())
    winter = next(w for w in hisar["winters"] if w["winter"] == "2022-23")
    row = next(r for r in winter["nightsDetail"] if r["date"] == "2023-01-16")
    found = sources.archive("29.00_75.50", "2023-01-16")
    assert found["archive"] == {"kind": "season", "town": "hisar", "winter": "2022-23"}
    assert found["coefficientsFile"] == winter["coefficients"]
    risk = make_risk(found["features"], found["coefficients"], 0.0, {**found, "computedAt": "t"})
    assert risk["frostProb"] == pytest.approx(row["frostProb"], abs=1e-6)
    assert risk["band"] == row["band"]
    assert risk["modelVersion"] == "emos-v1-holdout-hisar-2022-23"


def test_last_nights_of_a_series_have_fewer_following():
    assert [f["date"] for f in sources.archive("31.25_75.50", "2023-01-17")["following"]] == ["2023-01-18"]
    assert sources.archive("31.25_75.50", "2023-01-18")["following"] == []


def test_following_stops_at_a_gap(monkeypatch):
    rows = [{"date": d, "features": {"tmin_fc": float(i)}} for i, d in enumerate(("2024-01-01", "2024-01-02",
                                                                                  "2024-01-05"))]
    monkeypatch.setitem(sources._cache, "index", {("29.00_75.50", "2024-01-01"): {
        "archive": {"kind": "season", "town": "t", "winter": "w"}, "cellId": "29.00_75.50", "towns": ["T"],
        "coefficients": "coefficients.json", "rows": rows, "i": 0}})
    found = sources.archive("29.00_75.50", "2024-01-01")
    assert [f["date"] for f in found["following"]] == ["2024-01-02"]


def test_unknown_area_or_date_is_not_archived():
    assert sources.archive("10.00_10.00", "2023-01-16") is None
    assert sources.archive("29.00_75.50", "2026-12-18") is None
    assert not sources.is_archived("2026-12-18")
    assert sources.is_archived("2023-01-16") and sources.is_archived("2026-01-10")


def test_archived_cells_on_the_hero_night_cover_the_replay_and_every_season_town():
    cells = sources.archived_cells("2023-01-16")
    assert {c["cellId"] for c in REPLAY["cells"]} | SEASON_CELLS == cells
    assert sources.archived_cells("2026-01-10") == SEASON_CELLS


def test_replay_dates():
    assert sources.replay_dates() == REPLAY["nights"]


def test_towns_have_unique_names_and_the_right_area():
    towns = sources.towns()
    names = [t["name"] for t in towns]
    expected = {town for cell in REPLAY["cells"] for town in cell["towns"]} | {t["town"] for t in INDEX["towns"]}
    assert len(names) == len(set(names)) and set(names) == expected
    for t in towns:
        assert t["cellId"] == emos.cell_id(t["lat"], t["lon"])
    hisar = next(t for t in towns if t["name"] == "Hisar")
    assert hisar["cellId"] == "29.00_75.50" and hisar["lat"] == 29.1667  # the station, not the area centre


def _strip_row(town, date):
    entry = next(t for t in INDEX["towns"] if t["town"] == town)
    return next(r for w in json.loads((MODEL / entry["file"]).read_text())["winters"]
                for r in w["nightsDetail"] if r["date"] == date)


def test_station_reading_from_strip_and_from_replay_truth():
    for town, cell, station in (("Hisar", "29.00_75.50", "42131"), ("Ambala", "30.25_76.75", "42103")):
        row = _strip_row(town, "2023-01-16")
        assert sources.station_reading(cell, "2023-01-16") == {
            "observedTminC": row["observedTminC"], "station": town, "stationId": station,
            "truthSource": row["truthSource"], "quotable": row["truthQuotable"]}
    assert sources.station_reading("31.25_75.50", "2023-01-16") is None  # no station in Jalandhar's area


def test_s3_source(monkeypatch):
    boto3 = pytest.importorskip("boto3")
    moto = pytest.importorskip("moto")
    from frostkit import aws

    with moto.mock_aws():
        monkeypatch.setenv("MODEL_SOURCE", "s3")
        monkeypatch.setenv("BUCKET", "test-bucket")
        monkeypatch.setenv("AWS_REGION", "ap-southeast-2")
        monkeypatch.setattr(aws, "client", lambda service: boto3.client(service, region_name="ap-southeast-2"))
        s3 = boto3.client("s3", region_name="ap-southeast-2")
        s3.create_bucket(Bucket="test-bucket", CreateBucketConfiguration={"LocationConstraint": "ap-southeast-2"})
        for path in MODEL.rglob("*.json"):
            s3.put_object(Bucket="test-bucket", Key=f"model/{path.relative_to(MODEL)}", Body=path.read_bytes())
        sources.clear_cache()
        assert sources.season_towns() == [t["file"].rsplit("/", 1)[1][:-5] for t in INDEX["towns"]]
        found = sources.archive("29.00_75.50", "2023-01-16")
        assert found["coefficients"]["modelVersion"] == "emos-v1-holdout-hisar-2022-23"


# ---------------------------------------------------------------- live input
RECORDED = json.loads((DATA / "open-meteo-amritsar.json").read_text())  # recorded 2026-12-17, 23:19 IST


def test_live_path_on_a_recorded_open_meteo_response():
    cell = emos.cell_id(31.625, 74.875)
    found = sources.live(cell, "2026-12-17", response=RECORDED)
    assert found["source"] == "live" and found["coefficientsFile"] == "coefficients.json"
    assert [f["date"] for f in found["following"]] == ["2026-12-18", "2026-12-19"]
    features = found["features"]
    assert features == emos.features_from_forecast(RECORDED, "2026-12-17", lat=31.625, lon=74.875)
    assert features["src_gfs"] == 0 and features["elev"] == RECORDED["elevation"]
    risk = make_risk(features, found["coefficients"], 0.0, {**found, "computedAt": "t"})
    assert risk["frostProb"] == pytest.approx(emos.predict(features, found["coefficients"])["frostProb"], abs=1e-6)
    assert len(risk["next3Nights"]) == 3


def test_live_night_not_in_the_forecast_is_an_error():
    with pytest.raises(ValueError):
        sources.live("31.50_74.75", "2026-12-25", response=RECORDED)


def test_fetch_live_builds_one_request(monkeypatch):
    seen = {}

    def fake_get(url, timeout):
        seen["url"], seen["timeout"] = url, timeout
        return json.dumps(RECORDED).encode()

    monkeypatch.setattr(sources, "_http_get", fake_get)
    assert sources.fetch_live(31.625, 74.875) == RECORDED
    assert seen["url"].startswith("https://api.open-meteo.com/v1/forecast?latitude=31.6250&longitude=74.8750")
    assert "hourly=" + "%2C".join(emos.HOURLY_VARS) in seen["url"]
    assert "timezone=Asia%2FKolkata" in seen["url"] and "forecast_days=4" in seen["url"]
    assert seen["timeout"] == 10.0


@pytest.mark.parametrize(("code", "retryable"), [(429, True), (500, True), (503, True), (400, False)])
def test_fetch_live_errors(monkeypatch, code, retryable):
    def failing(url, timeout):
        raise urllib.error.HTTPError(url, code, "x", {}, io.BytesIO(b""))

    monkeypatch.setattr(sources, "_http_get", failing)
    with pytest.raises(RetryableError if retryable else urllib.error.HTTPError):
        sources.fetch_live(31.625, 74.875)


def test_fetch_live_network_failure_is_retryable(monkeypatch):
    def failing(url, timeout):
        raise urllib.error.URLError("timed out")

    monkeypatch.setattr(sources, "_http_get", failing)
    with pytest.raises(RetryableError):
        sources.fetch_live(31.625, 74.875)


@pytest.mark.network
def test_open_meteo_answers_today():
    from frostkit import clock

    found = sources.live("31.50_74.75", clock.today())
    assert found["features"]["tmin_fc"] is not None
