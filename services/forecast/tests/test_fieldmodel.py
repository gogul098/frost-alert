"""The field-frost model in operation: the monthly record, the pointer, roll back, and tonight's number.

Every answer here is SIMULATED (conftest `simulate`); nothing is a result about real farmers.
"""
import json

import pytest

from forecast import api, fieldmodel, fieldtrain, steps, store
from frostkit import aws as frost_aws

LUDHIANA = "30.75_75.75"
MARCH = "2027-03-03T13:00:00+05:30"


@pytest.fixture
def rows(monkeypatch, simulate):
    """The monthly cycle reads these simulated rows instead of the tables; `rows.calls` are its reads."""
    calls = []

    def fake(start, end):
        calls.append((start, end))
        return [r for r in simulate() if start <= r["date"] <= end]
    monkeypatch.setattr(fieldtrain, "training_rows", fake)
    fake.calls = calls
    return fake


@pytest.fixture
def flag_on(monkeypatch):
    monkeypatch.setenv("FIELD_MODEL", "on")


def _object(key):
    return json.loads(frost_aws.client("s3").get_object(Bucket=frost_aws.bucket(), Key=key)["Body"].read())


def test_months_and_windows():
    assert fieldmodel.previous_month("2027-01-03") == "2026-12"
    assert fieldmodel.previous_month("2027-03-03") == "2027-02"
    assert fieldmodel.window("2027-01") == ("2025-11-01", "2027-01-31")
    assert fieldmodel.window("2026-12") == ("2025-11-01", "2026-12-31")
    assert fieldmodel.window("2028-02") == ("2026-11-01", "2028-02-29")


def test_a_month_that_passes_the_rule_is_stored_recorded_and_put_in_use(aws, at, rows):
    at(MARCH)
    assert fieldmodel.pointer() is None and fieldmodel.current() is None
    record = steps.handler({"op": "retrainField"})
    assert (record["testMonth"], record["decision"]) == ("2027-02", "promote")
    assert rows.calls == [("2025-11-01", "2027-02-28")]
    assert record["versionBefore"] is None and record["versionAfter"] == "2027-02"
    assert record["brier"]["candidate"] < record["brier"]["baseline"] and "candidate" not in record
    assert _object("field/history/2027-02.json") == record
    assert _object("field/models/2027-02.json")["version"] == "2027-02"
    pointer = fieldmodel.pointer()
    assert (pointer["version"], pointer["by"], pointer["previous"]) == ("2027-02", "monthly", None)
    assert fieldmodel.current()["version"] == "2027-02"


def test_a_month_already_judged_is_returned_as_recorded_and_never_run_twice(aws, at, rows):
    at(MARCH)
    first = fieldmodel.monthly()
    again = fieldmodel.monthly()
    assert again == {**first, "alreadyRun": True} and len(rows.calls) == 1
    forced = fieldmodel.monthly("2027-02", force=True)
    assert len(rows.calls) == 2 and "alreadyRun" not in forced
    assert forced["decision"] == "keep" and forced["versionBefore"] == "2027-02"  # it cannot beat itself by 2%
    assert fieldmodel.pointer()["version"] == "2027-02"


def test_a_month_that_fails_the_rule_is_recorded_and_nothing_is_put_in_use(aws, at, rows):
    at("2027-01-03T13:00:00+05:30")  # December only: nothing earlier to fit on
    record = fieldmodel.monthly()
    assert record["testMonth"] == "2026-12" and record["decision"] == "keep"
    assert "too few earlier nights" in record["reason"] and record["modelKey"] is None
    assert _object("field/history/2026-12.json") == record
    assert fieldmodel.pointer() is None and fieldmodel.stored_model("2026-12") is None


def test_real_reports_run_through_the_whole_step_and_a_thin_month_is_only_recorded(aws, at, report):
    at("2023-02-03T13:00:00+05:30")
    for i in range(3):
        api.save_report(report(f"f_v_{i}", LUDHIANA, "2023-01-16", "yes", source="volunteer"))
    record = steps.handler({"op": "retrainField"})
    assert (record["testMonth"], record["rows"], record["testNights"]) == ("2023-01", 1, 1)
    assert record["decision"] == "keep" and "too small" in record["reason"]


@pytest.mark.parametrize("month", ["2027-03", "2027-04", "2027-3", "27-02", "", "2027-13"])
def test_a_month_that_is_not_over_or_not_a_month_is_refused(aws, at, rows, month):
    at(MARCH)
    with pytest.raises(ValueError):
        fieldmodel.monthly(month or "x")
    assert rows.calls == []


def test_promote_roll_back_and_switch_off_by_hand(aws, at, rows):
    at(MARCH)
    fieldmodel.monthly()
    older = {**fieldmodel.stored_model("2027-02"), "version": "2027-01"}
    fieldmodel._put(fieldmodel.model_key("2027-01"), older)      # an earlier stored version
    assert fieldmodel.promote("2027-01", by="hand:test")["previous"] == "2027-02"
    assert fieldmodel.current()["version"] == "2027-01"
    back = fieldmodel.promote(fieldmodel.pointer()["previous"], by="hand:test")   # what `rollback` does
    assert (back["version"], back["previous"]) == ("2027-02", "2027-01")
    off = fieldmodel.switch_off(by="hand:test")
    assert off["version"] is None and off["previous"] == "2027-02" and fieldmodel.current() is None
    assert fieldmodel.stored_model("2027-02") is not None        # switching off deletes nothing
    with pytest.raises(ValueError, match="cannot be used"):
        fieldmodel.promote("2026-11", by="hand:test")            # never stored


def test_a_model_in_use_that_fails_a_month_is_taken_out_of_use_and_recorded(aws, at, rows):
    at(MARCH)
    fieldmodel.monthly()
    good = fieldmodel.stored_model("2027-02")
    fieldmodel._put(fieldmodel.model_key("2027-02"), {**good, "intercept": good["intercept"] + 4.0})
    record = fieldmodel.monthly("2027-02", force=True)   # the version in use now over-warns wildly
    assert record["decision"] == "promote" and record["brier"]["current"] > record["brier"]["baseline"]
    fieldmodel._put(fieldmodel.model_key("2027-02"), {**good, "intercept": good["intercept"] + 4.0})
    fieldmodel.clear_cache()
    at("2027-02-03T13:00:00+05:30")                      # January: only December before it, nothing to fit on
    record = fieldmodel.monthly("2027-01")
    assert record["decision"] == "retire" and record["versionBefore"] == "2027-02" and record["versionAfter"] is None
    pointer = fieldmodel.pointer()
    assert (pointer["version"], pointer["previous"], pointer["by"]) == (None, "2027-02", "monthly")
    assert fieldmodel.current() is None and fieldmodel.stored_model("2027-02") is not None


def test_an_unsound_stored_model_is_never_used(aws, at, rows):
    at(MARCH)
    fieldmodel.monthly()
    good = fieldmodel.stored_model("2027-02")
    assert fieldmodel.problems(good) == []
    for bad in ({**good, "weights": {**good["weights"], "margin": -1.0}}, {**good, "modelVersion": "field-v9"},
                {**good, "intercept": float("nan")}, {**good, "features": ["margin"]}, {**good, "areas": None},
                {**good, "areas": {LUDHIANA: {"offset": "big"}}}, [1, 2]):
        assert fieldmodel.problems(bad)
    fieldmodel._put(fieldmodel.model_key("2027-02"), {**good, "weights": {**good["weights"], "margin": -1.0}})
    assert fieldmodel.current(fresh=True) is None
    with pytest.raises(ValueError, match="less frost"):
        fieldmodel.promote("2027-02", by="hand:test")


def test_with_the_flag_off_the_nightly_call_is_untouched_and_the_bucket_is_never_read(aws, at, rows, monkeypatch):
    at(MARCH)
    fieldmodel.monthly()
    monkeypatch.setattr(fieldmodel, "current", lambda **_: pytest.fail("the model was read with the flag off"))
    risk = steps.score_area({"cellId": LUDHIANA}, "2023-01-16", "replay")
    assert "fieldFrost" not in risk and "fieldFrost" not in store.get_risk(LUDHIANA, "2023-01-16")


def test_with_the_flag_on_the_field_chance_is_stored_beside_the_call_and_changes_nothing_else(
        aws, at, rows, monkeypatch):
    at(MARCH)
    plain = steps.score_area({"cellId": LUDHIANA}, "2023-01-16", "replay")
    monkeypatch.setenv("FIELD_MODEL", "on")
    assert "fieldFrost" not in steps.score_area({"cellId": LUDHIANA}, "2023-01-16", "replay")  # nothing promoted yet
    fieldmodel.monthly()
    risk = steps.score_area({"cellId": LUDHIANA}, "2023-01-16", "replay")
    field = risk["fieldFrost"]
    assert field["version"] == "2027-02" and field["areaNights"] == 62 and 0 < field["prob"] < 1
    assert field["chancePct"] == round(field["prob"] * 100) and 0 < field["probLowLying"] < 1
    same = {k: v for k, v in risk.items() if k not in ("fieldFrost", "computedAt")}
    assert same == {k: v for k, v in plain.items() if k != "computedAt"}
    assert store.get_risk(LUDHIANA, "2023-01-16")["fieldFrost"] == field


def test_a_failing_field_model_never_fails_the_night(aws, flag_on, monkeypatch, capsys):
    def boom(**_):
        raise RuntimeError("bucket unreachable")
    monkeypatch.setattr(fieldmodel, "current", boom)
    risk = steps.score_area({"cellId": LUDHIANA}, "2023-01-16", "replay")
    assert "fieldFrost" not in risk and risk["band"]
    assert "field_model_failed" in capsys.readouterr().out
