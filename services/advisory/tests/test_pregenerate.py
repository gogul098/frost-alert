import re

from advisory import pregenerate, store, wording


class FakeBedrock:
    """Converse stand-in: by row, a good rewording, a wrong number, a chemical name, or an exception."""

    def __init__(self):
        self.calls = 0

    def converse(self, **kwargs):
        i = self.calls
        self.calls += 1
        assert kwargs["inferenceConfig"]["temperature"] == 0.2 and "reword only" in kwargs["system"][0]["text"]
        prompt = kwargs["messages"][0]["content"][0]["text"]
        hindi = re.search(r"Current Hindi: (.*)", prompt).group(1)
        kind = i % 4
        if kind == 3:
            raise RuntimeError("Operation not allowed")
        if kind == 0:
            answer = hindi.replace(" ही ", " ")
        elif kind == 1:
            answer = hindi + " 2 बार देखें।"
        else:
            answer = hindi + " खेत में यूरिया डालें।"
        return {"output": {"message": {"role": "assistant", "content": [{"text": f'"{answer}"'}]}}}


def test_pregenerate_stores_only_checked_sentences_and_counts_the_rest(aws, monkeypatch):
    monkeypatch.setenv("MODEL_ID", "test-model")
    fake = FakeBedrock()
    counts = pregenerate.run(True, client=fake)
    assert fake.calls == 24
    assert counts == {"rows": 24, "stored": 6, "failedCheck": 12, "errors": 6, "skipped": 0}
    stored = store.get_message(wording.message_key("mustard", "early", "COVER_AND_CHECK"))  # first row, kind 0
    assert stored["wording"] == "bedrock" and stored["modelId"] == "test-model" and stored["templateVersion"] == "v1"
    assert not re.search(r"\d", stored["text"]) and not stored["text"].startswith('"')

    monkeypatch.setenv("BEDROCK_WORDING", "on")
    wording.clear_cache()
    out = wording.compose_checked("mustard", "early", "COVER_AND_CHECK", 35, "20:00")
    assert out["wording"] == "bedrock" and out["numbersChecked"] is True
    assert stored["text"] in out["hi"]
    # a row whose Bedrock answer failed falls back to the template
    plain = wording.compose_checked("mustard", "early", "NO_ACTION", None, None)
    assert plain["wording"] == "template" and plain["numbersChecked"] is True


def test_a_bad_stored_message_falls_back_to_the_template_at_compose_time(aws, monkeypatch):
    store.put_message(
        {
            "messageKey": wording.message_key("potato", "mid", "WATER_TONIGHT"),
            "wording": "bedrock",
            "templateVersion": "v1",
            "text": "आलू में आज शाम 3 बार भरपूर पानी दें।",
        }
    )
    monkeypatch.setenv("BEDROCK_WORDING", "on")
    out = wording.compose_checked("potato", "mid", "WATER_TONIGHT", 71, "20:00")
    assert out["wording"] == "template" and out["numbersChecked"] is True
    assert out["bedrockRejected"]["hi"]


def test_check_candidate_refuses_digits_in_the_sentence():
    ok, reasons = pregenerate.check_candidate("potato", "mid", "WATER_TONIGHT", "आलू की अगली सिंचाई 8 बजे", "20:00")
    assert not ok and reasons
