import pytest

from advisory import check, wording

RED = {"chancePct": 71, "doBy": "20:00", "actionCode": "WATER_TONIGHT", "crop": "potato"}
AMBER = {"chancePct": 35, "doBy": "20:00", "actionCode": "COVER_AND_CHECK", "crop": "potato"}
RAIN = {"chancePct": 64, "doBy": None, "actionCode": "SKIP_RAIN", "crop": "mustard"}
QUIET = {"chancePct": None, "doBy": None, "actionCode": "NO_ACTION", "crop": "mustard"}

RED_EN = wording.compose("potato", "mid", "WATER_TONIGHT", 71, "20:00")["en"]
RED_HI = wording.compose("potato", "mid", "WATER_TONIGHT", 71, "20:00")["hi"]
AMBER_EN = wording.compose("potato", "early", "COVER_AND_CHECK", 35, "20:00")["en"]
AMBER_HI = wording.compose("potato", "early", "COVER_AND_CHECK", 35, "20:00")["hi"]
RAIN_EN = wording.compose("mustard", "mid", "SKIP_RAIN", 64, None)["en"]
RAIN_HI = wording.compose("mustard", "mid", "SKIP_RAIN", 64, None)["hi"]
QUIET_EN = wording.compose("mustard", "late", "NO_ACTION", None, None)["en"]
QUIET_HI = wording.compose("mustard", "late", "NO_ACTION", None, None)["hi"]


def codes(reasons):
    return {r.split(":", 1)[0] for r in reasons}


# ---------------------------------------------------------------- texts that must pass

GOOD = [
    (RED_EN, RED),
    (RED_HI, RED),
    (
        "Frost chance tonight is 71 %. Move your next potato watering to this evening and keep it light. "
        "Do it by 20:00.",
        RED,
    ),
    (
        "Frost chance tonight is 71 percent. Move your next potato watering to this evening, before 8. Keep it light.",
        RED,
    ),
    ("Frost chance tonight: 71%. Give your next planned potato watering at 8:00 p.m. today, lightly.", RED),
    ("आज रात पाला पड़ने की संभावना ७१ प्रतिशत है। आलू की अगली सिंचाई आज शाम ८ बजे से पहले कर दें, पानी हल्का रखें।", RED),
    ("आज रात पाला पड़ने की संभावना 71% है। आलू की अगली सिंचाई शाम 8 बजे तक कर दें, पानी हल्का रखें।", RED),
    ("आज रात पाले की संभावना ७१ फ़ीसदी है। आलू की अगली सिंचाई आज ही, 20:00 से पहले कर दें, हल्की रखें।", RED),
    (AMBER_EN, AMBER),
    (AMBER_HI, AMBER),
    (RAIN_EN, RAIN),
    (RAIN_HI, RAIN),
    ("Frost chance tonight is 64%. Rain is likely, so there is no need to water the mustard. Check it at dawn.", RAIN),
    ("आज रात पाले की संभावना 64 प्रतिशत है। बारिश के आसार हैं, सरसों में पानी देने की जरूरत नहीं।", RAIN),
    (QUIET_EN, QUIET),
    (QUIET_HI, QUIET),
    ("Frost risk is low tonight. Nothing to do for your mustard, and no need to water or cover it.", QUIET),
]


@pytest.mark.parametrize(("text", "facts"), GOOD)
def test_good_texts_pass(text, facts):
    ok, reasons = check.check_message(text, facts)
    assert ok, reasons


# ---------------------------------------------------------------- texts that must fail, and why

BAD = [
    # wrong or extra numbers
    (
        "Frost chance tonight is 72%. Move your next potato watering to this evening and keep it light. "
        "Do it before 8 PM.",
        RED,
        "wrong_chance",
    ),
    (RED_HI.replace("71 प्रतिशत", "72 प्रतिशत"), RED, "wrong_chance"),
    (RED_HI.replace("71 प्रतिशत", "७२ प्रतिशत"), RED, "wrong_chance"),  # Devanagari digits that do not match
    (RED_HI.replace("71 प्रतिशत", "੭੨ प्रतिशत"), RED, "wrong_chance"),  # Gurmukhi digits
    (RED_EN.replace("71%", "７２%"), RED, "wrong_chance"),  # full-width digits
    (RED_EN.replace("71%", "71.0%"), RED, "wrong_chance"),
    (RED_EN.replace("71%", "70-75%"), RED, "wrong_chance"),
    (RED_EN + " It takes about 2 hours.", RED, "unknown_number"),
    (RED_HI + " 3 दिन बाद देखें।", RED, "unknown_number"),
    (RED_EN.replace("Do it before 8 PM.", "Do it before 9 PM."), RED, "wrong_time"),
    (RED_HI.replace("रात 8 बजे", "रात 9 बजे"), RED, "wrong_time"),
    (RED_HI.replace("रात 8 बजे", "सुबह 8 बजे"), RED, "wrong_time"),  # morning, not evening
    (RED_EN.replace("8 PM", "8 AM"), RED, "wrong_time"),
    (RED_EN.replace("8 PM", "8:30 PM"), RED, "wrong_time"),
    (RED_EN.replace("71%", "seventy-one percent"), RED, "number_in_words"),
    (RED_HI.replace("71 प्रतिशत", "इकहत्तर प्रतिशत"), RED, "number_in_words"),
    (RED_HI + " दो बार पानी दें।", RED, "number_in_words"),
    ("Frost risk is low tonight (12%). Nothing to do in your mustard field; sleep well.", QUIET, "number_in_no_action"),
    (RAIN_EN + " Check again at 6 AM.", RAIN, "unknown_time"),
    # opposite action
    (
        "Frost chance tonight is 71%. Do not water the potato field this evening. Do it before 8 PM.",
        RED,
        "opposite_action",
    ),
    ("आज रात पाला पड़ने की संभावना 71 प्रतिशत है। आलू में आज सिंचाई न करें। यह काम रात 8 बजे से पहले कर लें।", RED, "opposite_action"),
    (
        "Frost chance tonight is 71%. Give the potato field an extra watering this evening, lightly, "
        "after the next one. "
        "Do it before 8 PM.",
        RED,
        "extra_watering",
    ),
    (
        "आज रात पाला पड़ने की संभावना 71 प्रतिशत है। आलू में अगली सिंचाई आज शाम दोबारा करें, खेत भर दें। यह काम रात 8 बजे से पहले कर लें।",
        RED,
        "extra_watering",
    ),
    (
        "Frost chance tonight is 35%. Water the potato field lightly this evening and check it tomorrow. "
        "Finish covering before 8 PM.",
        AMBER,
        "opposite_action",
    ),
    (
        "आज रात पाला पड़ने की संभावना 35 प्रतिशत है। आलू में हल्का पानी लगा दें और सुबह देखें। ढकने का काम रात 8 बजे से पहले कर लें।",
        AMBER,
        "opposite_action",
    ),
    (
        "Frost chance tonight is 64%. Cloud is expected, but water the mustard lightly this evening.",
        RAIN,
        "opposite_action",
    ),
    ("Frost chance tonight is 64%. Rain is likely. Don't forget to water the mustard.", RAIN, "opposite_action"),
    (
        "Frost risk is low tonight. Cover the mustard with a sheet and sleep well; nothing to do.",
        QUIET,
        "opposite_action",
    ),
    (
        "Frost chance tonight is 71%. Nothing to do tonight. Move your next potato watering to this evening, lightly. "
        "Do it before 8 PM.",
        RED,
        "opposite_action",
    ),
    # chemicals, doses, depth, burning
    (RED_EN + " Spray sulphur on the leaves.", RED, "chemical"),
    (RED_EN + " Use Indofil M-45 as well.", RED, "chemical"),
    (RED_HI + " थायोयूरिया का छिड़काव करें।", RED, "chemical"),
    (RED_HI + " खेत में यूरिया डालें।", RED, "chemical"),
    (RED_EN + " Mix it with 2 kg per acre.", RED, "dose"),
    (RED_HI + " 500 मिली दवा प्रति एकड़ डालें।", RED, "dose"),
    (RED_EN + " Keep 5 cm of water in the field.", RED, "water_depth"),
    (AMBER_EN + " Burn straw on the field edges to make smoke.", AMBER, "burning"),
    (AMBER_HI + " मेड़ पर आग जलाकर धुआं करें।", AMBER, "burning"),
    # crop, length, form
    (RED_EN.replace("potato", "wheat"), RED, "missing_crop"),
    (RED_EN + " Your wheat is safe.", RED, "other_crop"),
    (RED_HI.replace("आलू", "सरसों"), RED, "other_crop"),
    (RED_HI + " " + RED_HI.split("। ", 1)[1], RED, "too_long"),
    (RED_EN + " " + RED_EN.split(". ", 1)[1] + " " + RED_EN.split(". ", 1)[1], RED, "too_long"),
    (
        "Frost chance tonight is {pct}%. Move your next potato watering to this evening and keep it light.",
        RED,
        "placeholder",
    ),
    (
        "Frost chance tonight is 71%. Move your next potato watering to this evening and keep it light. "
        "Do it before None.",
        RED,
        "placeholder",
    ),
    (RED_HI.replace("आलू", "potato"), RED, "wrong_script"),
    ("Move your next potato watering to this evening and keep it light. Do it before 8 PM.", RED, "missing_chance"),
    (
        "Frost chance tonight is 71%. Move your next potato watering to this evening and keep it light.",
        RED,
        "missing_time",
    ),
    ("", RED, "empty"),
]


@pytest.mark.parametrize(("text", "facts", "expected"), BAD, ids=[f"bad{i:02d}" for i in range(len(BAD))])
def test_bad_texts_fail_for_the_right_reason(text, facts, expected):
    ok, reasons = check.check_message(text, facts)
    assert not ok
    assert expected in codes(reasons), reasons


def test_there_are_at_least_twenty_bad_texts():
    assert len(BAD) >= 20


def test_every_reason_names_its_rule():
    _, reasons = check.check_message(RED_EN + " Spray 2 kg urea per acre.", RED)
    assert codes(reasons) >= {"chemical", "dose"}
    assert all(":" in r for r in reasons)


def test_non_strict_allows_a_short_answer_but_still_refuses_wrong_numbers():
    answer = "Yes. The frost chance tonight is 71%."
    assert check.check_message(answer, RED, strict=False) == (True, [])
    ok, reasons = check.check_message("Yes. The frost chance tonight is 81%.", RED, strict=False)
    assert not ok and "wrong_chance" in codes(reasons)
    ok, reasons = check.check_message("No, do not water tonight.", RED, strict=False)
    assert not ok and "opposite_action" in codes(reasons)


def test_language_is_detected():
    assert check.detect_language(RED_HI) == "hi"
    assert check.detect_language(RED_EN) == "en"


def test_normalize_folds_spelling_variants():
    assert check.normalize("ज़रूर जाँच छोड़") == check.normalize("जरूर जांच छोड")
    assert check.normalize("Don’t  WATER") == "don't water"


def test_unknown_action_is_refused():
    ok, reasons = check.check_message(RED_EN, {**RED, "actionCode": "PANIC"})
    assert not ok and "unknown_action" in codes(reasons)


def test_check_texts_reports_per_language():
    ok, reasons = check.check_texts({"en": RED_EN, "hi": RED_HI.replace("71", "17")}, RED)
    assert not ok and reasons["en"] == [] and "wrong_chance" in codes(reasons["hi"])
