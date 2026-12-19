"""Every route answers with its contract sample's shape and the right Cache-Control."""

import re

import pytest

import forecast.api
from frostkit import contracts, ids, runs
from frostkit.fakes import FAKES

HERO = "2023-01-16"
THIRTY_SECONDS = "public, max-age=30"
PRIVATE_THIRTY_SECONDS = "private, max-age=30"
PRIVATE_FIVE_MINUTES = "private, max-age=300"  # a reply that holds a farmer's profile never sits in a shared cache


def test_ping(api):
    response = api.get("/v1/ping")
    assert (response.status, response.body["ok"], response.cache) == (200, True, "no-store")
    assert response.body["version"]


def test_signup_returns_the_farmer(api, shape):
    response = api.post("/v1/signup", contracts.load("farmers.create.request"))
    assert response.status == 201
    shape(response.body, contracts.load("farmers.create.response"))
    assert response.body["farmerId"].startswith("f_") and response.cache == "no-store"


def test_signup_never_lets_the_caller_choose_the_id(api):
    response = api.post("/v1/signup", {**contracts.load("farmers.create.request"), "farmerId": "f_demo_0001"})
    assert response.status == 201 and response.body["farmerId"] != "f_demo_0001"
    assert api.get("/v1/farmers/f_demo_0001").status == 404


@pytest.mark.parametrize("asked", ["f_e2e_0123456789ab", "f_e2e_", "f_e2e_x"])
def test_signup_never_lets_the_caller_choose_an_end_to_end_check_id(api, asked):
    response = api.post("/v1/signup", {**contracts.load("farmers.create.request"), "farmerId": asked})
    made = response.body["farmerId"]
    assert response.status == 201 and made != asked and not ids.is_e2e_farmer(made)
    assert api.get(f"/v1/farmers/{asked}").status in (400, 404)


def test_signup_makes_an_end_to_end_check_id_when_asked(api):
    body = {**contracts.load("farmers.create.request"), "e2e": True, "farmerId": "f_e2e_0123456789ab"}
    first, second = api.post("/v1/signup", body), api.post("/v1/signup", body)
    made = first.body["farmerId"]
    assert first.status == second.status == 201 and made != "f_e2e_0123456789ab" and made != second.body["farmerId"]
    assert re.fullmatch(r"f_e2e_[a-z0-9]{12}", made)


@pytest.mark.parametrize("flag", ["true", 1, "yes"])
def test_signup_takes_only_a_json_true_as_the_end_to_end_flag(api, flag):
    response = api.post("/v1/signup", {**contracts.load("farmers.create.request"), "e2e": flag})
    assert response.status == 201 and not ids.is_e2e_farmer(response.body["farmerId"])


def test_signup_problems_are_a_400(api):
    response = api.post("/v1/signup", {**contracts.load("farmers.create.request"), "crop": "wheat", "lat": 99})
    assert response.status == 400 and response.body["error"]["code"] == "BAD_REQUEST"
    assert "crop" in response.body["error"]["message"] and "lat" in response.body["error"]["message"]


def test_get_farmer(api, farmer, shape):
    response = api.get(f"/v1/farmers/{farmer['farmerId']}")
    assert response.status == 200 and response.body["farmerId"] == farmer["farmerId"]
    shape(response.body, contracts.load("farmers.create.response"))
    assert response.cache == PRIVATE_FIVE_MINUTES


@pytest.mark.parametrize(("farmer_id", "status"), [("f_nobody_here", 404), ("not-an-id", 400)])
def test_get_farmer_unknown_or_malformed(api, farmer_id, status):
    assert api.get(f"/v1/farmers/{farmer_id}").status == status


def test_tonight_archived_card(api, farmer, shape):
    response = api.get("/v1/tonight", farmerId=farmer["farmerId"], date=HERO)
    assert response.status == 200
    shape({**response.body, "truth": None}, contracts.load("tonight.response"))
    assert response.body["truth"] == forecast.api.truth(farmer["cellId"], HERO), "truth passes through unchanged"
    assert (response.body["status"], response.body["date"], response.body["mode"]) == ("ready", HERO, "replay")
    assert response.body["farmer"]["farmerId"] == farmer["farmerId"]
    assert response.cache == PRIVATE_FIVE_MINUTES


def test_tonight_shows_the_stage_of_that_night(api, farmer):
    """Sown 5 Nov: 43 days on 18 Dec 2026 ("mid"); the replayed 1 Dec 2022 is 26 days after the shifted date."""
    early = api.get("/v1/tonight", farmerId=farmer["farmerId"], date="2022-12-01").body
    assert early["farmer"]["stage"] == "early" and farmer["stage"] == "mid"


def test_tonight_without_a_date_is_tonight_live(api, farmer):
    response = api.get("/v1/tonight", farmerId=farmer["farmerId"])
    assert (response.body["date"], response.body["mode"], response.body["status"]) == ("2026-12-18", "live", "ready")
    assert response.cache == PRIVATE_THIRTY_SECONDS


@pytest.mark.parametrize(
    "query",
    [
        {},
        {"farmerId": "bad id"},
        {"farmerId": "f_abc", "date": "2023-1-16"},
        {"farmerId": "f_abc", "date": "2026-12-25"},
        {"farmerId": "f_abc", "runId": "r_bad"},
        {"farmerId": "f_abc", "date": "2023-01-15", "runId": "r_20230116_181502_9f3a"},
    ],
    ids=["no farmer", "bad farmer", "bad date", "future night", "bad run", "run of another night"],
)
def test_tonight_refuses_bad_queries(api, query):
    response = api.get("/v1/tonight", **query)
    assert response.status == 400 and response.body["error"]["code"] == "BAD_REQUEST"


def test_tonight_unknown_farmer(api):
    assert api.get("/v1/tonight", farmerId="f_nobody_here", date=HERO).status == 404


def test_frost_report(api, farmer, shape, monkeypatch):
    saved = []
    monkeypatch.setattr(forecast.api, "save_report", _recorder(forecast.api.save_report, saved))
    response = api.post("/v1/frost-report", {"farmerId": farmer["farmerId"], "date": HERO, "frostSeen": "yes"})
    assert response.status == 201
    shape(response.body, contracts.load("frost-report.response"))
    assert response.body["weSaid"] == {"frostProb": 0.71, "chancePct": 71, "band": "red"}  # the fake alert's
    (report,) = saved
    assert report == {
        "farmerId": farmer["farmerId"], "cellId": farmer["cellId"], "date": HERO, "frostSeen": "yes",
        "reportedAt": "2026-12-19T09:00:00+05:30", "simulated": False, "lat": 29.15, "lon": 75.72,
        "lowLying": True, "mode": "replay", "source": "visitor",
    }  # fmt: skip
    assert response.body["source"] == "visitor"


def test_frost_report_on_a_live_night_and_without_a_card(api, farmer, monkeypatch):
    monkeypatch.setattr(FAKES["advisory"], "get_alert", lambda farmer_id, date: None)
    response = api.post("/v1/frost-report", {"farmerId": farmer["farmerId"], "date": "2026-12-18", "frostSeen": "no"})
    assert response.status == 201 and response.body["weSaid"] is None


@pytest.mark.parametrize(
    ("body", "status"),
    [
        ({"farmerId": "f_abc", "date": HERO, "frostSeen": "maybe"}, 400),
        ({"farmerId": "f_abc", "date": "2026-12-19", "frostSeen": "yes"}, 400),  # tonight is not over yet
        ({"farmerId": "f_abc", "date": "16-01-2023", "frostSeen": "yes"}, 400),
        ({"date": HERO, "frostSeen": "yes"}, 400),
        ({"farmerId": "f_nobody_here", "date": HERO, "frostSeen": "yes"}, 404),
    ],
)
def test_frost_report_refusals(api, body, status):
    assert api.post("/v1/frost-report", body).status == status


def test_live(api, shape):
    runs.create("2026-12-18", "r_20261218_163000_ab12", "live", "schedule", cells_total=3)
    runs.finish("2026-12-18", "r_20261218_163000_ab12")
    response = api.get("/v1/live")
    assert response.status == 200 and response.cache == THIRTY_SECONDS
    shape({**response.body, "liveNights": []}, contracts.load("live.response"))
    nights = forecast.api.live_nights(since="2026-12-18")
    assert response.body["liveNights"] == (nights["liveNights"] if isinstance(nights, dict) else nights)
    assert response.body["lastRun"] == {
        "date": "2026-12-18", "mode": "live", "status": "DONE", "finishedAt": "2026-12-19T09:00:00+05:30",
    }  # fmt: skip


def test_live_passes_the_totals_through(api, monkeypatch):
    sample = contracts.load("live.response")
    record = {"liveNights": sample["liveNights"], "totals": sample["totals"]}
    monkeypatch.setattr(forecast.api, "live_nights", lambda since: record)
    body = api.get("/v1/live").body
    assert (body["liveNights"], body["totals"]) == (sample["liveNights"], sample["totals"])


def test_live_before_any_run(api):
    assert api.get("/v1/live").body["lastRun"] is None


@pytest.mark.parametrize(
    ("code", "source"),
    [("RIVER-7", "volunteer"), (" RIVER-7 ", "volunteer"), ("river-7", "visitor"), ("", "visitor"), (42, "visitor"),
     (None, "visitor")],
)  # fmt: skip
def test_frost_report_source_from_the_volunteer_code(api, farmer, monkeypatch, code, source):
    monkeypatch.setenv("VOLUNTEER_CODES", "LAKE-3, RIVER-7")
    body = {"farmerId": farmer["farmerId"], "date": HERO, "frostSeen": "yes", "volunteerCode": code}
    response = api.post("/v1/frost-report", body)
    assert response.status == 201 and response.body["source"] == source


def test_demo_farmers_report_as_demo_even_with_a_code(api, monkeypatch):
    from frostkit import deps

    monkeypatch.setenv("VOLUNTEER_CODES", "RIVER-7")
    signup = {**contracts.load("farmers.create.request"), "farmerId": "f_demo_0001"}
    deps.farmers().create_farmer(signup)  # as seeding does
    saved = []
    monkeypatch.setattr(forecast.api, "save_report", _recorder(forecast.api.save_report, saved))
    body = {"farmerId": "f_demo_0001", "date": HERO, "frostSeen": "yes", "volunteerCode": "RIVER-7"}
    assert api.post("/v1/frost-report", body).body["source"] == "demo"
    assert (saved[0]["source"], saved[0]["simulated"]) == ("demo", True)


def test_no_volunteer_codes_configured_means_visitor(api, farmer, monkeypatch):
    monkeypatch.delenv("VOLUNTEER_CODES", raising=False)
    body = {"farmerId": farmer["farmerId"], "date": HERO, "frostSeen": "no", "volunteerCode": "RIVER-7"}
    assert api.post("/v1/frost-report", body).body["source"] == "visitor"


def _recorder(real, calls):
    def record(report):
        calls.append(report)
        return real(report)

    return record
