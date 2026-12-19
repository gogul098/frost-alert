import pytest

from advisory import api, steps, voice
from frostkit import aws, contracts, deps, runs

SAMPLE_KEY = "audio/v1/hi/potato/mid/WATER_TONIGHT/n71.mp3"


def score_event():
    event = contracts.load("step.scorearea.output")
    event["op"] = "pickAction"
    runs.create(event["date"], event["runId"], "replay", "button")
    return event


def run_counts(event):
    return runs.get(event["date"], event["runId"])


def test_pick_action_writes_the_sample_alert_field_for_field(aws_voice, fake_polly):
    event = score_event()
    out = steps.handler(event)
    sample_out = contracts.load("step.pickaction.output")
    assert set(out) == set(sample_out)
    assert (out["cellId"], out["band"], out["frostProb"], out["farmers"]) == ("31.00_75.50", "red", 0.66, 1)
    assert out["alerts"] == {"green": 0, "amber": 0, "red": 1}
    assert [m["audioKey"] for m in out["messagesToSpeak"]] == [SAMPLE_KEY]
    assert out["voice"] == {"cached": 0, "toCreate": 1}

    note = steps.handler({**out, "op": "voiceNote"})
    assert set(note) == set(contracts.load("step.voicenote.output"))
    assert note["voice"] == {"cached": 0, "created": 1, "failed": 0}
    counts = run_counts(event)
    assert (counts["alertsWritten"], counts["cellsDone"]) == (1, 1)

    sample = contracts.load("alerts.response")
    got = api.get_alert(sample["farmerId"], sample["date"])
    for field, expected in sample.items():
        if field in ("text", "audioUrl", "source"):
            continue
        assert got[field] == expected, field
    assert got["source"]["url"] == sample["source"]["url"]
    assert got["source"]["name"].startswith("PAU advisory")
    assert got["text"]["en"].startswith("Frost risk tonight is 71%. Move your next potato watering")
    assert got["text"]["share"] is None and got["shareAudioName"] is None  # replayed: never shareable
    assert "71 प्रतिशत" in got["text"]["hi"] and "रात 8 बजे" in got["text"]["hi"]
    assert SAMPLE_KEY in got["audioUrl"] and got["audioKey"] == SAMPLE_KEY
    assert list(got)[: len(sample)] == list(sample)  # contract field order


class FourFarmers:
    """Two pages: two low-lying potato farmers (one group), one potato on the 4 C line, one mustard, one wheat."""

    def __init__(self):
        base = contracts.load("farmers.create.response")
        self.pages = [
            [{**base, "farmerId": "f_a"}, {**base, "farmerId": "f_b"}],
            [
                {**base, "farmerId": "f_c", "lowLying": False},
                {**base, "farmerId": "f_d", "lowLying": False, "crop": "mustard", "stage": "early"},
                {**base, "farmerId": "f_e", "crop": "wheat"},
            ],
        ]

    def list_by_cell(self, cell_id, on_date=None, limit=500, start=None):
        i = int(start or 0)
        return {"cellId": cell_id, "farmers": self.pages[i], "next": str(i + 1) if i + 1 < len(self.pages) else None}

    def stage_for(self, crop, sowing_date, on_date):
        return "mid"


def test_pick_action_groups_farmers_and_lists_only_missing_clips(aws_voice, fake_polly, monkeypatch):
    monkeypatch.setattr(deps, "farmers", lambda: FourFarmers())
    cached = "audio/v1/hi/potato/mid/WATER_TONIGHT/n66.mp3"
    aws.client("s3").put_object(Bucket=aws.bucket(), Key=cached, Body=b"ID3" + bytes(6000))
    event = score_event()
    out = steps.handler(event)
    assert out["farmers"] == 4 and out["alerts"] == {"green": 0, "amber": 0, "red": 4}
    assert [m["audioKey"] for m in out["messagesToSpeak"]] == [
        "audio/v1/hi/mustard/early/WATER_TONIGHT/n66.mp3",
        SAMPLE_KEY,
    ]
    assert out["voice"] == {"cached": 1, "toCreate": 2}
    assert all(m["textHi"] for m in out["messagesToSpeak"])
    assert run_counts(event)["cellsDone"] == 0
    assert api.get_alert("f_c", event["date"])["chancePct"] == 66
    assert api.get_alert("f_a", event["date"])["chancePct"] == 71
    assert api.get_alert("f_e", event["date"]) is None  # not a crop we advise on
    steps.handler({**out, "op": "voiceNote"})
    assert len(fake_polly.calls) == 2 and run_counts(event)["cellsDone"] == 1


def test_all_clips_cached_marks_the_area_done_in_pick_action(aws):
    event = score_event()
    out = steps.handler(event)
    assert out["messagesToSpeak"] == [] and out["voice"] == {"cached": 1, "toCreate": 0}
    assert run_counts(event)["cellsDone"] == 1


def test_green_and_rainy_nights_get_alerts_too(aws):
    event = score_event()
    event["risk"].update(frostProb=0.05, band="green", frostProbLowLying=0.12, bandLowLying="green")
    steps.handler(event)
    alert = api.get_alert("f_01JFROST0001", event["date"])
    assert (alert["band"], alert["actionCode"], alert["doBy"]) == ("green", "NO_ACTION", None)
    assert not any(ch.isdigit() for ch in alert["text"]["hi"])
    assert alert["audioKey"] == "audio/v1/hi/potato/mid/NO_ACTION/all.mp3"
    event["risk"].update(frostProbLowLying=0.8, bandLowLying="red", rainOrCloudyNight=True)
    steps.handler(event)
    assert api.get_alert("f_01JFROST0001", event["date"])["actionCode"] == "SKIP_RAIN"


def test_unknown_op_is_refused():
    with pytest.raises(ValueError):
        steps.handler({"op": "dance"})


def test_voice_note_counts_a_clip_made_meanwhile_as_cached(aws_voice, fake_polly):
    event = score_event()
    out = steps.handler(event)
    voice.create("x", SAMPLE_KEY)
    note = steps.handler({**out, "op": "voiceNote"})
    assert note["voice"] == {"cached": 1, "created": 0, "failed": 0}


# ---------------------------------------------------------------- the dusk push
@pytest.fixture
def pushes(monkeypatch):
    from frostkit import push

    calls = []
    monkeypatch.setattr(push, "notify", lambda ids, date: calls.append((sorted(ids), date)) or {"sent": len(calls)})
    return calls


def test_a_live_amber_or_red_night_pushes_its_farmers_and_a_replay_never_does(aws_voice, fake_polly, pushes):
    event = score_event()
    steps.handler(event)                                   # the sample run is a replay
    assert pushes == []
    out = steps.handler({**event, "mode": "live"})
    sample = contracts.load("alerts.response")
    assert pushes == [([sample["farmerId"]], event["date"])]
    assert set(out) == set(contracts.load("step.pickaction.output"))  # the step's output is unchanged


def test_a_green_night_pushes_nobody(aws_voice, fake_polly, pushes):
    event = score_event()
    risk = {**event["risk"], "band": "green", "bandLowLying": "green", "frostProb": 0.02, "frostProbLowLying": 0.03}
    steps.handler({**event, "mode": "live", "risk": risk})
    assert pushes == [([], event["date"])]
