import re

from advisory import api, check, decide, wording
from frostkit import contracts

TEST_LINE = wording.templates()["share"]["testLine"]["hi"]
RISK = contracts.load("risk.response")
FARMER = contracts.load("farmers.create.response")


def live(**extra):
    return {**RISK, "mode": "live", "date": "2026-12-18", **extra}


def test_live_alert_carries_a_checked_share_text_with_the_test_line_first(aws, monkeypatch):
    monkeypatch.setenv("APP_URL", "https://main.example.amplifyapp.com")
    alert = api.make_alert(live(), FARMER)
    lines = alert["text"]["share"].split("\n")
    assert lines == [TEST_LINE, alert["text"]["hi"], "https://main.example.amplifyapp.com"]
    assert "छात्रों का परीक्षण" in TEST_LINE and "सरकारी सलाह नहीं" in TEST_LINE
    assert alert["shareAudioName"] == "frost-alert-TEST-2026-12-18-nurmahal.mp3"
    assert api.get_alert(FARMER["farmerId"], "2026-12-18")["text"]["share"] == alert["text"]["share"]


def test_replayed_alert_is_never_shareable(aws):
    alert = api.make_alert(RISK, FARMER)
    assert alert["mode"] == "replay"
    assert alert["text"]["share"] is None and alert["shareAudioName"] is None
    assert list(alert["text"]) == ["en", "hi", "share"]


def test_every_live_message_type_shares_and_passes_the_check():
    for (crop, stage, action), row in decide.advice_table().items():
        for pct in [None] if action == "NO_ACTION" else (1, 10, 15, 49, 50, 100):
            hi = wording.compose(crop, stage, action, pct, row["doBy"])["hi"]
            share = wording.share_text(hi, "https://example.org")
            ok, reasons = check.check_share(share, wording.facts_for(crop, action, pct, row["doBy"]), TEST_LINE)
            assert ok, (crop, stage, action, pct, reasons)


def test_share_check_refuses_a_missing_test_line_a_wrong_number_and_a_link_in_the_middle():
    facts = wording.facts_for("potato", "WATER_TONIGHT", 71, "20:00")
    hi = wording.compose("potato", "mid", "WATER_TONIGHT", 71, "20:00")["hi"]
    assert not check.check_share(hi, facts, TEST_LINE)[0]
    assert not check.check_share(wording.share_text(hi.replace("71", "81"), None), facts, TEST_LINE)[0]
    assert not check.check_share("\n".join([TEST_LINE, "https://x.org", hi]), facts, TEST_LINE)[0]
    assert check.check_share(wording.share_text(hi, None), facts, TEST_LINE)[0]


def test_audio_name_is_a_safe_file_name():
    name = wording.share_audio_name("2026-01-10", "Sri Ganganagar")
    assert name == "frost-alert-TEST-2026-01-10-sri-ganganagar.mp3"
    assert re.fullmatch(r"[A-Za-z0-9.-]+", name)
