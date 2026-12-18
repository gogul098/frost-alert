import pytest

from advisory import api
from frostkit import contracts

SOWN = {"early": "2025-12-20", "mid": "2025-11-10", "late": "2025-10-01"}  # 21, 61 and 101 days before 10 Jan


@pytest.fixture
def hero_risk(aws_voice, monkeypatch):
    """The hero evening scored by the real forecast package (skipped if it cannot score it)."""
    monkeypatch.setenv("FROST_FAKES", "")
    forecast = pytest.importorskip("forecast.api")
    demo = contracts.demo()
    town = next((t for t in forecast.towns() if t["name"].lower() == demo["seasonTown"]), None)
    risk = forecast.score_now(town["cellId"], demo["heroDate"]) if town else None
    if not risk:
        pytest.skip("the forecast package cannot score the hero evening yet")
    return risk


@pytest.mark.parametrize("crop", ["potato", "mustard"])
@pytest.mark.parametrize("stage", ["early", "mid", "late"])
@pytest.mark.parametrize("low_lying", [True, False])
def test_hero_evening_composes_passes_the_check_and_voices(hero_risk, fake_polly, crop, stage, low_lying):
    farmer = {
        **contracts.load("farmers.create.response"),
        "farmerId": f"f_hero_{crop}_{stage}_{low_lying}",
        "crop": crop,
        "sowingDate": SOWN[stage],
        "lowLying": low_lying,
        "cellId": hero_risk["cellId"],
    }
    alert = api.make_alert(hero_risk, farmer)
    assert alert["stage"] == stage
    assert alert["band"] == hero_risk["bandLowLying" if low_lying else "band"]
    assert alert["numbersChecked"] is True and alert["audioUrl"], alert
    assert f"{alert['chancePct']} प्रतिशत" in alert["text"]["hi"] or alert["actionCode"] == "NO_ACTION"
