"""Morning reports: replace not duplicate, area counts, by-date shape, recent order and what we said."""
import pytest

from forecast import api, store
from frostkit.errors import ApiError

LUDHIANA = "30.75_75.75"
JALANDHAR = "31.25_75.50"


def test_second_report_for_the_same_night_replaces_the_first(aws, report):
    first = api.save_report(report("f_a", LUDHIANA, "2023-01-16", "yes"))
    second = api.save_report(report("f_a", LUDHIANA, "2023-01-16", "no"))
    assert first["reportId"] == second["reportId"] == f"{LUDHIANA}#2023-01-16#f_a"
    assert {k: second["area"][k] for k in ("yes", "no", "unsure", "simulated")} == {
        "yes": 0, "no": 1, "unsure": 0, "simulated": False}
    assert second["source"] == "visitor"
    assert len(store.reports_for_area(LUDHIANA, "2023-01-16")) == 1


def test_area_counts_cover_every_farmer_and_keep_the_simulated_label(aws, report):
    api.save_report(report("f_a", LUDHIANA, "2023-01-16", "yes"))
    api.save_report(report("f_b", LUDHIANA, "2023-01-16", "yes", simulated=True))
    out = api.save_report(report("f_c", LUDHIANA, "2023-01-16", "unsure"))
    area = out["area"]
    assert (area["cellId"], area["yes"], area["no"], area["unsure"], area["simulated"]) == (LUDHIANA, 2, 0, 1, True)


@pytest.mark.parametrize("change", [{"frostSeen": "maybe"}, {"date": "16-01-2023"}, {"farmerId": ""},
                                    {"mode": "test"}, {"source": "farmer"}])
def test_bad_reports_are_refused(aws, report, change):
    with pytest.raises(ApiError) as err:
        api.save_report({**report("f_a", LUDHIANA, "2023-01-16", "yes"), **change})
    assert err.value.status == 400


def test_report_status(aws, report):
    api.save_report(report("f_a", LUDHIANA, "2023-01-16", "yes"))
    api.save_report(report("f_b", LUDHIANA, "2023-01-16", "no"))
    assert api.report_status(LUDHIANA, "2023-01-16", "f_a")["frostSeen"] == "yes"
    other = api.report_status(LUDHIANA, "2023-01-16", "f_z")
    assert other["frostSeen"] is None
    assert (other["area"]["yes"], other["area"]["no"]) == (1, 1)


def test_reports_for_date_has_the_contract_shape(aws, report, contract):
    api.save_report(report("f_a", LUDHIANA, "2023-01-16", "yes"))
    api.save_report(report("f_b", LUDHIANA, "2023-01-16", "unsure", simulated=True))
    api.save_report(report("f_c", JALANDHAR, "2023-01-16", "no", lat=31.33, lon=75.58))
    api.save_report(report("f_d", JALANDHAR, "2023-01-17", "no"))  # another night
    out = api.reports_for_date("2023-01-16")
    sample = contract("reports.by-date.response.json")
    assert set(out) == set(sample) - {"_note"}
    assert out["totals"] == {"reports": 3, "yes": 1, "no": 1, "unsure": 1}
    assert [c["cellId"] for c in out["cells"]] == [LUDHIANA, JALANDHAR]
    assert set(sample["cells"][0]) <= set(out["cells"][0])
    assert (out["cells"][1]["lat"], out["cells"][1]["lon"]) == (31.375, 75.625)  # the area centre
    assert out["cells"][0]["simulated"] is True and out["cells"][1]["simulated"] is False
    assert {"lat": 31.33, "lon": 75.58, "frostSeen": "no", "simulated": False} in out["points"]


def test_recent_reports_newest_first_with_what_we_said(aws, report):
    api.score_now(LUDHIANA, "2023-01-16")
    api.save_report(report("f_a", LUDHIANA, "2023-01-16", "yes", reportedAt="2023-01-17T07:05:00+05:30"))
    api.save_report(report("f_b", LUDHIANA, "2023-01-16", "no", reportedAt="2023-01-17T07:20:00+05:30",
                           lowLying=True))
    api.save_report(report("f_c", JALANDHAR, "2023-01-15", "yes", reportedAt="2023-01-17T07:10:00+05:30"))
    rows = api.recent_reports()
    assert [r["reportedAt"] for r in rows] == [
        "2023-01-17T07:20:00+05:30", "2023-01-17T07:10:00+05:30", "2023-01-17T07:05:00+05:30"]
    risk = api.get_risk(LUDHIANA, "2023-01-16")
    low, jal, plain = rows
    assert plain["weSaid"] == {"chancePct": round(risk["frostProb"] * 100), "band": risk["band"]}
    assert low["weSaid"] == {"chancePct": round(risk["frostProbLowLying"] * 100), "band": risk["bandLowLying"]}
    assert plain["town"] == "Ludhiana" and plain["mode"] == "replay"
    # no stored Risk for Jalandhar on the 15th: re-scored from the archive, nothing written
    assert jal["weSaid"]["band"] in ("green", "amber", "red") and jal["town"] == "Jalandhar"
    assert api.get_risk(JALANDHAR, "2023-01-15") is None
    assert len(api.recent_reports(limit=2)) == 2


def test_recent_report_on_a_live_night_with_no_risk(aws, report):
    api.save_report(report("f_a", LUDHIANA, "2026-12-18", "no", mode="live",
                           reportedAt="2026-12-19T07:00:00+05:30"))
    (row,) = api.recent_reports()
    assert row["weSaid"] is None and row["mode"] == "live" and row["town"] == "Ludhiana"


def test_sources_are_counted_apart(aws, report):
    api.save_report(report("f_v", LUDHIANA, "2023-01-16", "yes", source="volunteer"))
    api.save_report(report("f_r", LUDHIANA, "2023-01-16", "yes", source="relayed"))
    api.save_report(report("f_x", LUDHIANA, "2023-01-16", "no", source="visitor"))
    demo = api.save_report(report("f_demo_0001", LUDHIANA, "2023-01-16", "no", source="demo", simulated=False))
    assert demo["source"] == "demo"
    by_source = demo["area"]["bySource"]
    assert by_source["volunteer"] == {"yes": 1, "no": 0, "unsure": 0}
    assert by_source["relayed"]["yes"] == 1 and by_source["visitor"]["no"] == 1 and by_source["demo"]["no"] == 1
    assert demo["area"]["simulated"] is True  # a demo report is always simulated
    assert store.get_report(LUDHIANA, "2023-01-16", "f_demo_0001")["simulated"] is True
    assert {r["source"] for r in api.recent_reports()} == {"volunteer", "relayed", "visitor", "demo"}


def test_the_end_to_end_checks_reports_are_never_shown_or_counted(aws, report):
    api.save_report(report("f_x", LUDHIANA, "2023-01-16", "no"))
    mine = api.save_report(report("f_e2e_0123456789ab", LUDHIANA, "2023-01-16", "yes",
                                  reportedAt="2023-01-17T07:30:00+05:30"))
    assert mine["area"]["yes"] == 1  # stored: the check still sees its own answer on its card
    assert [r["frostSeen"] for r in api.recent_reports()] == ["no"]
    totals = api.reports_for_date("2023-01-16")["totals"]
    assert (totals["reports"], totals["yes"], totals["no"]) == (1, 0, 1)
