"""live_nights (C5): one row per station area plus volunteer areas, outcomes from the reading,
answers apart by source, totals equal to the rows."""
from forecast import api, sources, store
from frostkit import runs

AMRITSAR, HISAR, LUDHIANA, JALANDHAR = "31.50_74.75", "29.00_75.50", "30.75_75.75", "31.25_75.50"


def _risk(cell, date, band, prob, reading=None, source="synop"):
    store.put_risk({"cellId": cell, "date": date, "band": band, "bandLowLying": band, "frostProb": prob,
                    "frostProbModel": prob, "areaCorrectionC": 0.0, "towns": []})
    if reading is not None:
        store.put_truth(cell, date, {"observedTminC": reading, "observedSource": source, "observedAt": "t"})


def _live_run(date, run_id, status="DONE"):
    runs.create(date, run_id, "live", "schedule", cells_total=20)
    if status != "RUNNING":
        runs.finish(date, run_id, status)


def _row(night, cell):
    return next(r for r in night["rows"] if r["cellId"] == cell)


def test_live_nights_rows_outcomes_and_totals(aws, at, report):
    at("2026-12-20T09:00:00+05:30")  # morning: the latest night is the 19th
    _live_run("2026-12-18", "r_20261218_163000_aaaa")
    _live_run("2026-12-19", "r_20261219_163000_bbbb")
    _risk(AMRITSAR, "2026-12-18", "red", 0.62, reading=3.1)  # hit
    _risk(HISAR, "2026-12-18", "amber", 0.31, reading=4.0, source="metar")  # whole degrees at the line
    _risk(LUDHIANA, "2026-12-18", "green", 0.02)  # no reading yet
    _risk(JALANDHAR, "2026-12-18", "green", 0.03, reading=6.0, source="typed")
    _risk(AMRITSAR, "2026-12-19", "green", 0.04, reading=5.5)  # quiet
    api.save_report(report("f_v1", JALANDHAR, "2026-12-18", "no", mode="live", source="volunteer"))
    api.save_report(report("f_r1", JALANDHAR, "2026-12-18", "unsure", mode="live", source="relayed"))
    api.save_report(report("f_x1", AMRITSAR, "2026-12-18", "yes", mode="live", source="visitor"))
    api.save_report(report("f_x2", "24.00_70.00", "2026-12-18", "yes", mode="live", source="visitor"))

    out = api.live_nights("2026-12-17")
    nights, totals = out["liveNights"], out["totals"]
    assert [n["date"] for n in nights] == ["2026-12-17", "2026-12-18", "2026-12-19"]
    missed, first, second = nights
    assert missed["runStatus"] is None and missed["areas"] == {"green": 0, "amber": 0, "red": 0}
    assert all(r["outcome"] is None and r["band"] is None for r in missed["rows"])

    station_areas = [a["cellId"] for a in sources.station_areas()]
    assert [r["cellId"] for r in first["rows"]] == [*station_areas, JALANDHAR]  # plus the volunteer area
    assert first["runStatus"] == "DONE" and first["runId"] == "r_20261218_163000_aaaa"
    assert first["areas"] == {"green": 2, "amber": 1, "red": 1}
    amritsar = _row(first, AMRITSAR)
    assert (amritsar["town"], amritsar["station"], amritsar["chancePct"], amritsar["outcome"]) == (
        "Amritsar", "42071", 62, "hit")
    assert amritsar["observedSource"] == "synop" and amritsar["frostProbModel"] == 0.62
    assert amritsar["reportsBySource"]["visitor"] == {"yes": 1, "no": 0, "unsure": 0}
    assert _row(first, HISAR)["outcome"] == "unscored"
    assert _row(first, LUDHIANA)["outcome"] is None and _row(first, LUDHIANA)["observedTminC"] is None
    jalandhar = _row(first, JALANDHAR)
    assert jalandhar["town"] == "Jalandhar" and jalandhar["station"] is None and jalandhar["outcome"] == "quiet"
    by_source = jalandhar["reportsBySource"]
    assert by_source["volunteer"]["no"] == 1 and by_source["relayed"]["unsure"] == 1
    assert _row(first, "28.50_77.00")["towns"] == ["New Delhi Palam", "New Delhi Safdarjung"]
    assert _row(second, AMRITSAR)["outcome"] == "quiet"

    rows = [r for n in nights for r in n["rows"]]
    assert totals["nights"] == 3
    assert totals["calls"] == sum(1 for r in rows if r["band"]) == 5
    assert totals["checked"] == sum(1 for r in rows if r["outcome"] in ("hit", "miss", "falseAlarm", "quiet")) == 3
    assert (totals["hits"], totals["misses"], totals["falseAlarms"], totals["quiet"]) == (1, 0, 0, 2)
    assert (totals["volunteerAnswers"], totals["relayedAnswers"], totals["visitorAnswers"]) == (1, 1, 1)


def test_tonight_appears_once_its_run_has_started(aws, at):
    at("2026-12-18T15:00:00+05:30")
    assert api.live_nights("2026-12-18") == {"liveNights": [], "totals": {
        "nights": 0, "calls": 0, "checked": 0, "hits": 0, "misses": 0, "falseAlarms": 0, "quiet": 0,
        "volunteerAnswers": 0, "relayedAnswers": 0, "visitorAnswers": 0}}
    _live_run("2026-12-18", "r_20261218_163000_cccc", status="RUNNING")
    (night,) = api.live_nights("2026-12-18")["liveNights"]
    assert night["runStatus"] == "RUNNING" and night["rows"][0]["chancePct"] is None


def test_a_night_is_listed_as_soon_as_its_run_exists_even_before_noon(aws, at):
    at("2026-12-18T02:00:00+05:30")  # night_date() is still the 17th
    assert api.live_nights("2026-12-18")["liveNights"] == []
    runs.create("2026-12-18", "r_20261218_020738_e8db", "live", "manual", cells_total=63)
    (night,) = api.live_nights("2026-12-18")["liveNights"]
    assert (night["date"], night["runState"], night["issuedAt"], night["trigger"]) == (
        "2026-12-18", "running", None, "manual")
    at("2026-12-18T02:08:22+05:30")
    runs.finish("2026-12-18", "r_20261218_020738_e8db")
    (night,) = api.live_nights("2026-12-18")["liveNights"]
    assert night["runState"] == "done" and night["issuedAt"] == "2026-12-18T02:08:22+05:30"


def test_the_end_to_end_checks_answers_are_not_counted(aws, at, report):
    at("2026-12-19T09:00:00+05:30")
    _live_run("2026-12-18", "r_20261218_163000_abab")
    api.save_report(report("f_e2e_0123456789ab", AMRITSAR, "2026-12-18", "yes", mode="live", source="visitor"))
    out = api.live_nights("2026-12-18")
    assert out["totals"]["visitorAnswers"] == 0
    assert _row(out["liveNights"][0], AMRITSAR)["reports"] == {"yes": 0, "no": 0, "unsure": 0}


def test_live_rows_have_the_sample_fields(aws, at, contract):
    at("2026-12-19T09:00:00+05:30")
    _live_run("2026-12-18", "r_20261218_163000_dddd")
    out = api.live_nights("2026-12-18")
    sample = contract("live.response.json")
    assert set(sample.get("totals", {})) <= set(out["totals"])
    night = out["liveNights"][0]
    assert set(sample["liveNights"][0]) <= set(night)
    assert set(sample["liveNights"][0]["rows"][0]) <= set(night["rows"][0])


def test_a_failed_or_missing_run_after_17_30_is_failed(aws, at):
    at("2026-12-18T17:29:00+05:30")
    assert api.run_check("2026-12-18") == {"date": "2026-12-18", "runState": "notYet", "failed": False, "run": None}
    assert api.live_nights("2026-12-18")["liveNights"] == []
    at("2026-12-18T17:30:00+05:30")
    assert api.run_check("2026-12-18")["runState"] == "missing" and api.run_check("2026-12-18")["failed"]
    (night,) = api.live_nights("2026-12-18")["liveNights"]
    assert night["runState"] == "missing" and night["failed"] is True and night["runStatus"] is None
    assert all(r["band"] is None for r in night["rows"])  # no call is never shown as green
    _live_run("2026-12-18", "r_20261218_163000_eeee", status="FAILED")
    check = api.run_check("2026-12-18")
    assert check["runState"] == "failed" and check["failed"] and check["run"]["runId"] == "r_20261218_163000_eeee"
    (night,) = api.live_nights("2026-12-18")["liveNights"]
    assert night["runState"] == "failed" and night["failed"] is True


def test_a_finished_or_running_run_is_not_failed(aws, at):
    at("2026-12-18T18:00:00+05:30")
    _live_run("2026-12-18", "r_20261218_163000_ffff", status="RUNNING")
    assert api.run_check("2026-12-18")["runState"] == "running"
    runs.finish("2026-12-18", "r_20261218_163000_ffff")
    assert api.run_check("2026-12-18") | {"run": None} == {
        "date": "2026-12-18", "runState": "done", "failed": False, "run": None}
