"""GET /v1/tonight in every state: an alert exists, is built on the spot, is pending on a run, or has no run."""

import pytest

import forecast.api
from frostkit import contracts, runs
from frostkit.fakes import FAKES

HERO, LIVE_NIGHT = "2023-01-16", "2026-12-18"
RUN = "r_20230116_181502_9f3a"
OLDER_RUN = "r_20230116_170000_0001"


@pytest.fixture
def alerts(monkeypatch):
    """The faked advisory's stored alerts, keyed by (farmerId, date); `made` records on-the-spot builds."""
    stored: dict[tuple[str, str], dict] = {}
    made: list[dict] = []

    def make_alert(risk, farmer, run_id=None):
        alert = {**contracts.load("alerts.response"), "farmerId": farmer["farmerId"], "date": risk["date"],
                 "runId": run_id, "band": risk["band"]}  # fmt: skip
        made.append(risk)
        stored[(farmer["farmerId"], risk["date"])] = alert
        return alert

    monkeypatch.setattr(FAKES["advisory"], "get_alert", lambda farmer_id, date: stored.get((farmer_id, date)))
    monkeypatch.setattr(FAKES["advisory"], "make_alert", make_alert)
    return stored, made


def card(api, farmer, **query):
    response = api.get("/v1/tonight", farmerId=farmer["farmerId"], **query)
    assert response.status == 200, response.body
    return response


def test_archived_night_without_an_alert_is_built_on_the_spot(api, farmer, alerts):
    stored, made = alerts
    response = card(api, farmer, date=HERO)
    assert response.body["status"] == "ready" and response.body["alert"]["runId"] is None
    assert [(risk["cellId"], risk["date"]) for risk in made] == [(farmer["cellId"], HERO)]
    card(api, farmer, date=HERO)
    assert len(made) == 1, "the second request reads the stored alert"


def test_archived_night_scores_the_area_when_no_risk_is_stored(api, farmer, alerts, monkeypatch):
    real_score_now, scored = forecast.api.score_now, []

    def score_now(cell_id, date):
        scored.append((cell_id, date))
        return real_score_now(cell_id, date)

    monkeypatch.setattr(forecast.api, "score_now", score_now)
    response = card(api, farmer, date=HERO)
    assert response.body["status"] == "ready" and scored == [(farmer["cellId"], HERO)]
    (risk,) = alerts[1]
    assert (risk["cellId"], risk["date"], risk["source"]) == (farmer["cellId"], HERO, "replay")


def test_archived_night_with_no_forecast_for_the_area(api, farmer, alerts, monkeypatch):
    monkeypatch.setattr(forecast.api, "score_now", lambda cell_id, date: None)
    response = card(api, farmer, date=HERO)
    assert (response.body["status"], response.body["alert"], response.cache) == ("no_run", None, "no-store")


def test_live_night_with_no_run_yet(api, farmer, alerts, at):
    at("2026-12-18T16:00:00+05:30")
    response = card(api, farmer)
    assert (response.body["status"], response.body["run"], response.cache) == ("no_run", None, "no-store")
    assert alerts[1] == [], "live cards are never built on request"


def test_live_night_while_the_run_is_going(api, farmer, alerts):
    runs.create(LIVE_NIGHT, "r_20261218_163000_ab12", "live", "schedule")
    response = card(api, farmer)
    assert (response.body["status"], response.cache) == ("pending", "no-store")
    assert response.body["run"] == {"runId": "r_20261218_163000_ab12", "status": "RUNNING", "mode": "live",
                                    "finishedAt": None}  # fmt: skip


def test_live_night_whose_run_failed(api, farmer, alerts):
    runs.create(LIVE_NIGHT, "r_20261218_163000_ab12", "live", "schedule")
    runs.finish(LIVE_NIGHT, "r_20261218_163000_ab12", runs.FAILED)
    response = card(api, farmer)
    assert (response.body["status"], response.body["alert"], response.cache) == ("failed", None, "no-store")
    assert response.body["run"]["status"] == "FAILED"


@pytest.mark.parametrize(
    ("now", "status"),
    [("2026-12-18T17:29:00+05:30", "no_run"), ("2026-12-18T17:30:00+05:30", "failed"),
     ("2026-12-19T09:00:00+05:30", "failed")],
    ids=["before 17:30", "at 17:30", "next morning"],
)  # fmt: skip
def test_live_night_with_no_run_by_half_past_five_failed(api, farmer, alerts, at, now, status):
    at(now)
    assert card(api, farmer, date=LIVE_NIGHT).body["status"] == status


def test_today_is_askable_before_noon_once_its_live_run_exists(api, farmer, alerts, at):
    at("2026-12-18T02:30:00+05:30")  # night_date() is still the 17th
    refused = api.get("/v1/tonight", farmerId=farmer["farmerId"], date=LIVE_NIGHT)
    assert refused.status == 400 and "after tonight" in refused.body["error"]["message"]
    runs.create(LIVE_NIGHT, "r_20261218_020738_e8db", "live", "manual")
    runs.finish(LIVE_NIGHT, "r_20261218_020738_e8db")
    body = card(api, farmer, date=LIVE_NIGHT).body
    assert body["date"] == LIVE_NIGHT and body["mode"] == "live" and body["run"]["runId"] == "r_20261218_020738_e8db"
    assert api.get("/v1/tonight", farmerId=farmer["farmerId"]).body["date"] == "2026-12-17"  # no date: night rule
    assert api.get("/v1/tonight", farmerId=farmer["farmerId"], date="2026-12-19").status == 400


def test_a_night_before_the_schedule_was_armed_never_failed(api, farmer, alerts):
    assert card(api, farmer, date="2026-12-17").body["status"] == "no_run"


def test_a_done_run_that_skipped_the_area_is_no_run(api, farmer, alerts):
    runs.create(LIVE_NIGHT, "r_20261218_163000_ab12", "live", "schedule")
    runs.finish(LIVE_NIGHT, "r_20261218_163000_ab12")
    assert card(api, farmer).body["status"] == "no_run"


def test_waiting_for_a_run_an_older_alert_is_pending(api, farmer, alerts):
    stored, _ = alerts
    stored[(farmer["farmerId"], HERO)] = {**contracts.load("alerts.response"), "runId": OLDER_RUN}
    runs.create(HERO, RUN, "replay", "button")
    assert card(api, farmer, date=HERO, runId=RUN).body["status"] == "pending"
    assert card(api, farmer, date=HERO).body["status"] == "ready", "without runId the older card still shows"


def test_waiting_for_a_run_its_own_alert_is_ready_before_the_run_ends(api, farmer, alerts):
    stored, _ = alerts
    stored[(farmer["farmerId"], HERO)] = {**contracts.load("alerts.response"), "runId": RUN}
    runs.create(HERO, RUN, "replay", "button")
    response = card(api, farmer, runId=RUN)  # the night comes from the run ID
    assert (response.body["status"], response.body["date"], response.body["alert"]["runId"]) == ("ready", HERO, RUN)


def test_a_finished_run_that_skipped_the_area_does_not_leave_the_card_pending(api, farmer, alerts):
    stored, _ = alerts
    stored[(farmer["farmerId"], HERO)] = {**contracts.load("alerts.response"), "runId": OLDER_RUN}
    runs.create(HERO, RUN, "replay", "button")
    runs.finish(HERO, RUN)
    response = card(api, farmer, date=HERO, runId=RUN)
    assert response.body["status"] == "ready" and response.body["run"]["status"] == "DONE"


def test_truth_and_report_come_with_the_card(api, farmer, alerts):
    body = card(api, farmer, date=HERO).body
    assert body["truth"]["observedTminC"] is not None, "the Hisar station's morning reading"
    assert body["report"]["frostSeen"] is None
    api.post("/v1/frost-report", {"farmerId": farmer["farmerId"], "date": HERO, "frostSeen": "yes"})
    assert card(api, farmer, date=HERO).body["report"]["frostSeen"] == "yes"
