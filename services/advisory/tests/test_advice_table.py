import itertools
from urllib.parse import urlparse

from advisory import check, decide, wording

ALLOWED_SOURCES = {"www.pau.edu", "www.tribuneindia.com", "mausam.imd.gov.in"}


def test_24_rows_one_per_crop_stage_action():
    table = decide.advice_table()
    assert len(table) == 24
    assert set(table) == set(itertools.product(decide.CROPS, decide.STAGES, decide.ACTIONS))


def test_do_by_only_where_there_is_something_to_do_before_dark():
    for (_, _, action), row in decide.advice_table().items():
        if action in ("WATER_TONIGHT", "COVER_AND_CHECK"):
            assert row["doBy"] == "20:00"
        else:
            assert row["doBy"] is None


def test_every_row_cites_a_pau_or_imd_source_with_a_quote():
    for row in decide.advice_table().values():
        url = urlparse(row["source_url"])
        assert url.scheme == "https" and url.netloc in ALLOWED_SOURCES, row["source_url"]
        assert row["source_name"].startswith(("PAU", "IMD")), row["source_name"]
        assert len(row["source_quote"]) > 30


def test_no_chemical_dose_depth_or_burning_anywhere_in_the_table():
    for row in decide.advice_table().values():
        for field in ("text_en", "source_quote"):
            t = check.normalize(row[field])
            assert not check.CHEMICALS.search(t), (field, row[field])
            assert not check.DOSE_PHRASE.search(t), (field, row[field])
            assert not check.BURNING.search(t), (field, row[field])
            assert not any(ch.isdigit() for ch in row["text_en"])


def test_table_text_is_the_english_template_and_passes_the_action_check():
    for (crop, stage, action), row in decide.advice_table().items():
        assert wording.action_sentence(crop, stage, action)["en"] == row["text_en"]
        ok, reasons = check.check_message(row["text_en"], {"actionCode": action, "crop": crop}, strict=False)
        assert ok, (crop, stage, action, reasons)


def test_red_rows_move_a_watering_never_add_one():
    for (_crop, _stage, action), row in decide.advice_table().items():
        if action == "WATER_TONIGHT":
            t = check.normalize(row["text_en"])
            assert check.PLANNED.search(t) and check.LIGHT.search(t), row["text_en"]
            assert not check.EXCESS.search(t), row["text_en"]
