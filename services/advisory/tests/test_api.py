from advisory import api
from frostkit import contracts

RISK = contracts.load("risk.response")
FARMER = contracts.load("farmers.create.response")


def test_make_alert_builds_voices_saves_and_get_alert_reads_it_back(aws_voice, fake_polly):
    alert = api.make_alert(RISK, FARMER)
    assert (alert["actionCode"], alert["chancePct"], alert["runId"], alert["mode"]) == (
        "WATER_TONIGHT",
        71,
        None,
        "replay",
    )
    assert alert["numbersChecked"] is True and alert["wording"] == "template"
    assert alert["audioUrl"] and len(fake_polly.calls) == 1
    again = api.get_alert(FARMER["farmerId"], RISK["date"])
    assert {k: v for k, v in again.items() if k != "audioUrl"} == {k: v for k, v in alert.items() if k != "audioUrl"}


def test_make_alert_without_voice_has_no_link(aws):
    alert = api.make_alert(RISK, FARMER, run_id="r_20230116_181502_9f3a")
    assert alert["audioUrl"] is None and alert["audioKey"].endswith("/n71.mp3")
    assert alert["runId"] == "r_20230116_181502_9f3a"


def test_get_alert_missing_is_none(aws):
    assert api.get_alert("f_nobody", "2023-01-16") is None


def test_get_advice_follows_the_one_rule():
    amber = api.get_advice("mustard", "late", "amber", False)
    assert amber["actionCode"] == "COVER_AND_CHECK" and amber["doBy"] == "20:00"
    assert set(amber["text"]) == {"en", "hi"} and amber["source"]["url"].startswith("https://")
    assert api.get_advice("potato", "early", "red", True)["actionCode"] == "SKIP_RAIN"
    assert api.get_advice("potato", "early", "green", False)["doBy"] is None


def test_pregenerate_without_bedrock_only_counts():
    assert api.pregenerate(False) == {"rows": 24, "stored": 0, "failedCheck": 0, "errors": 0, "skipped": 24}
