import re

import pytest

from advisory import check, decide, wording


def band_range(action):
    # every chance, not the current band lines: the amber line may move to 10% or 15%
    return [None] if action == "NO_ACTION" else range(1, 101)


ROWS = sorted(decide.advice_table().items())


@pytest.mark.parametrize(("key", "row"), ROWS, ids=["/".join(k) for k, _ in ROWS])
def test_all_24_rows_compose_in_both_languages_and_pass_the_check_at_every_chance(key, row):
    crop, stage, action = key
    for pct in band_range(action):
        texts = wording.compose(crop, stage, action, pct, row["doBy"])
        assert texts["wording"] == "template"
        for lang in ("en", "hi"):
            assert "{" not in texts[lang] and "}" not in texts[lang], texts[lang]
            assert texts[lang].strip()
        ok, reasons = check.check_texts(texts, wording.facts_for(crop, action, pct, row["doBy"]))
        assert ok, (key, pct, reasons, texts)


@pytest.mark.parametrize(("key", "row"), ROWS, ids=["/".join(k) for k, _ in ROWS])
def test_any_other_chance_or_hour_fails_the_check(key, row):
    crop, stage, action = key
    if action == "NO_ACTION":
        return
    pct = 50 if action in ("WATER_TONIGHT", "SKIP_RAIN") else 20
    texts = wording.compose(crop, stage, action, pct, row["doBy"])
    for wrong in range(0, 101):
        if wrong == pct:
            continue
        facts = wording.facts_for(crop, action, wrong, row["doBy"])
        for lang in ("en", "hi"):
            ok, reasons = check.check_message(texts[lang], facts, lang=lang)
            assert not ok and any(r.startswith("wrong_chance") for r in reasons), (lang, wrong)
    if row["doBy"]:
        for hour in range(24):
            if hour in (8, 20):
                continue
            facts = wording.facts_for(crop, action, pct, f"{hour:02d}:00")
            for lang in ("en", "hi"):
                ok, reasons = check.check_message(texts[lang], facts, lang=lang)
                assert not ok and any(r.startswith("wrong_time") for r in reasons), (lang, hour)


def test_quiet_night_text_has_no_number_and_no_chance_sentence():
    for crop in decide.CROPS:
        for stage in decide.STAGES:
            texts = wording.compose(crop, stage, "NO_ACTION", None, None)
            assert not re.search(r"\d", texts["en"] + texts["hi"])
            assert "Frost risk tonight is" not in texts["en"]
            assert "Nothing to do tonight" in texts["en"]
            # nothing that reads as a guarantee: green nights have gone cold
            assert not any(w in texts["en"].lower() for w in ("sleep", "safe", "no frost", "relax"))
            assert not any(w in texts["hi"] for w in ("सोएं", "सोयें", "आराम", "सुरक्षित", "चिंता"))


def test_hindi_is_devanagari_short_and_uses_digits():
    t = wording.compose("potato", "mid", "WATER_TONIGHT", 71, "20:00")
    assert "71 प्रतिशत" in t["hi"] and "रात 8 बजे" in t["hi"]
    assert t["en"].startswith("Frost risk tonight is 71%.") and "8 PM" in t["en"]
    assert len(t["hi"]) <= check.MAX_CHARS["hi"]


@pytest.mark.parametrize(
    ("do_by", "en", "hi"),
    [
        ("20:00", "8 PM", "रात 8 बजे"),
        ("19:00", "7 PM", "शाम 7 बजे"),
        ("06:30", "6:30 AM", "सुबह 6:30 बजे"),
        ("12:00", "12 PM", "दोपहर 12 बजे"),
    ],
)
def test_spoken_time(do_by, en, hi):
    assert wording.spoken_time(do_by, "en") == en
    assert wording.spoken_time(do_by, "hi") == hi


def test_spoken_times_pass_the_check_for_their_own_fact():
    for do_by in ("06:30", "12:00", "17:00", "20:00", "21:00", "23:00"):
        for lang in ("en", "hi"):
            text = wording.compose("mustard", "mid", "WATER_TONIGHT", 64, do_by)[lang]
            ok, reasons = check.check_message(text, wording.facts_for("mustard", "WATER_TONIGHT", 64, do_by), lang=lang)
            assert ok, (do_by, lang, reasons, text)


def test_compose_refuses_an_action_without_a_chance_and_unknown_rows():
    with pytest.raises(ValueError):
        wording.compose("potato", "mid", "WATER_TONIGHT", None, "20:00")
    with pytest.raises(ValueError):
        wording.compose("wheat", "mid", "WATER_TONIGHT", 70, "20:00")


def test_compose_checked_uses_templates_when_bedrock_wording_is_off(monkeypatch):
    monkeypatch.delenv("BEDROCK_WORDING", raising=False)
    out = wording.compose_checked("potato", "early", "COVER_AND_CHECK", 35, "20:00")
    assert out["wording"] == "template" and out["numbersChecked"] is True and out["checkReasons"] == {}


def test_bedrock_wording_switched_on_without_access_falls_back_to_the_template(monkeypatch):
    from botocore.exceptions import ClientError

    from advisory import store

    def denied(key):
        raise ClientError({"Error": {"Code": "AccessDeniedException", "Message": "no"}}, "GetItem")

    monkeypatch.setenv("BEDROCK_WORDING", "on")
    monkeypatch.setattr(store, "get_message", denied)
    wording.clear_cache()
    try:
        out = wording.compose_checked("potato", "early", "COVER_AND_CHECK", 35, "20:00")
    finally:
        wording.clear_cache()
    assert out["wording"] == "template" and out["numbersChecked"] is True


def test_templates_carry_the_proofreading_note():
    t = wording.templates()
    assert t["version"] == "v1"
    assert t["proofread"]["hi"] is False
    assert "native Hindi speaker" in t["_note"]


def test_every_template_message_fits_about_15_seconds_of_kajal():
    # measured 18 Dec 2026 with Polly Kajal neural at 90%: 174 characters took 15.1 s (about 11.5 a second)
    for (crop, stage, action), row in decide.advice_table().items():
        pct = None if action == "NO_ACTION" else 100
        assert len(wording.compose(crop, stage, action, pct, row["doBy"])["hi"]) <= 175, (crop, stage, action)
