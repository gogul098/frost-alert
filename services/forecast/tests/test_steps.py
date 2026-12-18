"""Pipeline steps through steps.handler: plan, scoreCell (replay and live), closeNight."""
import json
from pathlib import Path

import pytest

import emos
from forecast import api, sources, steps, store
from frostkit import runs

LUDHIANA = "30.75_75.75"  # the one area of the farmers fake (contracts/cells.response.json) with archives
RECORDED = json.loads((Path(__file__).resolve().parent / "data" / "open-meteo-amritsar.json").read_text())


def test_unknown_op():
    with pytest.raises(ValueError):
        steps.handler({"op": "nope"})


def test_plan_replay_keeps_areas_with_archived_data(aws, at, contract):
    at("2026-12-18T18:15:02+05:30")
    out = steps.handler({"op": "plan", "mode": "replay", "date": "2023-01-16", "trigger": "button"})
    assert set(out) == set(contract("step.loadareas.output.json"))
    assert out["mode"] == "replay" and out["date"] == "2023-01-16" and out["trigger"] == "button"
    assert [c["cellId"] for c in out["cells"]] == [LUDHIANA] and out["cellsTotal"] == 1
    assert set(out["cells"][0]) == set(contract("step.loadareas.output.json")["cells"][0])
    assert out["runId"].startswith("r_20230116_181502_")
    run = runs.get("2023-01-16", out["runId"])
    assert run["status"] == "RUNNING" and run["cellsTotal"] == 1 and run["mode"] == "replay"


def test_plan_uses_the_run_the_api_created(aws):
    runs.create("2023-01-16", "r_20230116_181502_abcd", "replay", "button")
    out = steps.handler({"op": "plan", "mode": "replay", "date": "2023-01-16", "runId": "r_20230116_181502_abcd",
                         "trigger": "button"})
    assert out["runId"] == "r_20230116_181502_abcd"
    assert runs.get("2023-01-16", out["runId"])["cellsTotal"] == 1


@pytest.mark.parametrize("date", ["2026-12-18", "16-01-2023", None])
def test_plan_refuses_dates_that_are_not_archived(aws, date):
    with pytest.raises(ValueError):
        steps.handler({"op": "plan", "mode": "replay", "date": date, "trigger": "button"})


def test_plan_live_scores_tonight_for_every_farmer_area_and_every_station_area(aws, at):
    at("2026-12-18T16:30:00+05:30")
    out = steps.handler({"op": "plan", "mode": "live", "trigger": "schedule"})
    cells = {c["cellId"]: c for c in out["cells"]}
    stations = {a["cellId"] for a in sources.station_areas()}
    assert out["date"] == "2026-12-18" and out["runId"].startswith("r_20261218_163000_")
    assert {"31.00_75.50", LUDHIANA} | stations == set(cells) and out["cellsTotal"] == len(cells)
    assert cells[LUDHIANA]["farmers"] > 0 and cells["31.50_74.75"]["farmers"] == 0
    assert cells["28.50_77.00"]["towns"] == ["New Delhi Palam", "New Delhi Safdarjung"]


def test_plan_live_with_no_farmers_still_scores_every_station_area(aws, monkeypatch):
    from frostkit import deps

    monkeypatch.setattr(deps, "farmers", lambda: type("NoFarmers", (), {"list_cells": lambda self: {"cells": []}})())
    out = steps.handler({"op": "plan", "mode": "live", "trigger": "schedule"})
    assert out["cellsTotal"] == len(sources.station_areas()) >= 19
    assert all(c["farmers"] == 0 and c["towns"] for c in out["cells"])


def test_score_cell_replay_returns_the_sample_shape(aws, contract):
    run = steps.handler({"op": "plan", "mode": "replay", "date": "2023-01-16", "trigger": "button"})
    out = steps.handler({"op": "scoreCell", "runId": run["runId"], "date": run["date"], "mode": "replay",
                         "cellId": LUDHIANA, "cell": run["cells"][0]})
    sample = contract("step.scorearea.output.json")
    assert set(out) == set(sample)
    assert set(sample["risk"]) <= set(out["risk"])
    risk = out["risk"]
    assert risk["runId"] == run["runId"] and risk["towns"] == ["Ludhiana"]
    strip = next(n for n in api.season("ludhiana", "2022-23")["nights"] if n["date"] == "2023-01-16")
    assert risk["frostProb"] == pytest.approx(strip["frostProb"], abs=1e-6) and risk["band"] == strip["band"]
    assert api.get_risk(LUDHIANA, "2023-01-16") == risk
    assert runs.get("2023-01-16", run["runId"])["cellsScored"] == 1


def test_score_cell_replay_area_without_archive(aws):
    with pytest.raises(ValueError):
        steps.handler({"op": "scoreCell", "runId": None, "date": "2023-01-16", "mode": "replay",
                       "cellId": "31.00_75.50", "cell": {"cellId": "31.00_75.50"}})


def test_score_cell_live_on_a_recorded_forecast(aws, monkeypatch):
    monkeypatch.setattr(sources, "fetch_live", lambda lat, lon: RECORDED)
    out = steps.handler({"op": "scoreCell", "runId": "r_20261217_163000_abcd", "date": "2026-12-17",
                         "mode": "live", "cellId": "31.50_74.75", "cell": {"cellId": "31.50_74.75"}})
    risk = out["risk"]
    assert risk["source"] == "live" and risk["modelVersion"] == "emos-v1"
    assert risk["towns"] == ["Amritsar"] and len(risk["next3Nights"]) == 3
    assert api.get_risk("31.50_74.75", "2026-12-17")["frostProb"] == risk["frostProb"]


def test_close_night_counts_last_night_and_is_idempotent(aws, report):
    for farmer, cell, seen in [("f_a", LUDHIANA, "yes"), ("f_b", LUDHIANA, "no"), ("f_c", "31.25_75.50", "yes"),
                               ("f_d", LUDHIANA, "unsure")]:
        api.save_report(report(farmer, cell, "2023-01-15", seen))
    api.save_report(report("f_e", LUDHIANA, "2023-01-16", "yes"))  # tonight: not closed yet
    event = {"op": "closeNight", "date": "2023-01-16", "mode": "replay", "runId": "r"}
    first = steps.handler(event)
    assert first["closedDate"] == "2023-01-15" and first["areaAdjust"] == "off"
    assert first["reports"] == {"yes": 2, "no": 1, "unsure": 1}
    assert first["reportsBySource"] == {"volunteer": 0, "relayed": 0, "visitor": 4, "demo": 0}
    assert "truth" not in first  # replay runs never fetch station readings
    assert steps.handler(event) == first


def test_close_night_from_the_morning_schedule(aws, at):
    at("2026-12-19T07:30:00+05:30")
    assert steps.handler({"op": "closeNight"})["closedDate"] == "2026-12-18"


def test_plan_replay_of_the_hero_night_keeps_every_station_area_with_farmers(aws, monkeypatch):
    from frostkit import contracts, deps

    areas = sources.station_areas()
    listed = [{"cellId": a["cellId"], "lat": 0.0, "lon": 0.0, "towns": a["towns"], "farmers": 1} for a in areas]
    listed.append({"cellId": "10.00_70.00", "lat": 10.1, "lon": 70.1, "towns": ["Elsewhere"], "farmers": 3})
    monkeypatch.setattr(deps, "farmers", lambda: type("Farmers", (), {"list_cells": lambda self: {"cells": listed}})())
    out = steps.handler({"op": "plan", "mode": "replay", "date": contracts.demo()["heroDate"], "trigger": "button"})
    assert [c["cellId"] for c in out["cells"]] == [a["cellId"] for a in areas]


def test_plan_stays_bounded_however_many_areas_strangers_sign_up_in(aws, at, monkeypatch):
    """Thousands of one-farmer areas with long typed village names: every station area is still scored, the
    plan keeps the areas with most farmers up to MAX_AREAS, and the plan fits a Step Functions payload."""
    from frostkit import deps

    at("2026-12-18T16:30:00+05:30")
    stations = {a["cellId"] for a in sources.station_areas()}
    spam = [{"cellId": f"{6 + i // 120 * 0.25:.2f}_{68 + i % 120 * 0.25:.2f}", "lat": 0.0, "lon": 0.0,
             "towns": [f"{n:02d}" + "x" * 78 for n in range(40)], "farmers": 1} for i in range(3000)]
    spam[-1]["farmers"] = 9  # a real volunteer area with several farmers, listed last
    monkeypatch.setattr(deps, "farmers", lambda: type("Farmers", (), {"list_cells": lambda self: {"cells": spam}})())
    out = steps.handler({"op": "plan", "mode": "live", "trigger": "schedule"})
    kept = {c["cellId"] for c in out["cells"]}
    assert len(out["cells"]) == out["cellsTotal"] == steps.MAX_AREAS
    assert stations <= kept and spam[-1]["cellId"] in kept
    assert all(len(c["towns"]) <= steps.MAX_TOWNS_PER_AREA for c in out["cells"])
    assert len(json.dumps(out).encode()) < 256 * 1024
    assert runs.get(out["date"], out["runId"])["cellsTotal"] == steps.MAX_AREAS


@pytest.mark.parametrize("hour", ["01:54", "11:00", "16:30", "23:30"])
def test_a_live_run_at_any_hour_calls_the_coming_evening(aws, at, monkeypatch, hour):
    """The recorded forecast was fetched on 17 Dec: every run that day calls the night of 17 Dec
    (18:00 IST on the 17th to 08:00 on the 18th), and its closeNight closes the 16th."""
    at(f"2026-12-17T{hour}:00+05:30")
    monkeypatch.setattr(sources, "fetch_live", lambda lat, lon: RECORDED)
    run = steps.handler({"op": "plan", "mode": "live", "trigger": "manual"})
    assert run["date"] == "2026-12-17" and run["runId"].startswith("r_20261217_")
    cell = next(c for c in run["cells"] if c["cellId"] == "31.50_74.75")
    out = steps.handler({"op": "scoreCell", "runId": run["runId"], "date": run["date"], "mode": "live",
                         "cellId": cell["cellId"], "cell": cell})
    features = emos.features_from_forecast(RECORDED, "2026-12-17", lat=31.625, lon=74.875)
    assert out["risk"]["inputs"]["tmin_fc"] == round(features["tmin_fc"], 2)
    closed = steps.handler({"op": "closeNight", "date": run["date"], "mode": "live", "runId": run["runId"]})
    assert closed["closedDate"] == "2026-12-16"


def test_a_rescore_keeps_the_reading_and_counts_each_area_once_per_run(aws, at, monkeypatch):
    at("2026-12-17T01:54:00+05:30")
    monkeypatch.setattr(sources, "fetch_live", lambda lat, lon: RECORDED)
    early = steps.handler({"op": "plan", "mode": "live", "trigger": "manual"})
    item = {"op": "scoreCell", "date": "2026-12-17", "mode": "live", "cellId": "31.50_74.75",
            "cell": {"cellId": "31.50_74.75"}}
    steps.handler({**item, "runId": early["runId"]})
    store.put_truth("31.50_74.75", "2026-12-17", {"observedTminC": 3.0, "observedSource": "typed"})
    steps.handler({**item, "runId": early["runId"]})  # a retried step
    assert runs.get("2026-12-17", early["runId"])["cellsScored"] == 1
    at("2026-12-17T16:30:00+05:30")
    evening = steps.handler({"op": "plan", "mode": "live", "trigger": "schedule"})
    risk = steps.handler({**item, "runId": evening["runId"]})["risk"]
    assert risk["runId"] == evening["runId"] and risk["observedTminC"] == 3.0 and risk["observedSource"] == "typed"
    assert runs.get("2026-12-17", evening["runId"])["cellsScored"] == 1
