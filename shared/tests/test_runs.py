from frostkit import runs


def test_create_is_idempotent_and_fills_the_total_later(aws, at):
    at("2026-12-18T18:15:02+05:30")
    first = runs.create("2023-01-16", "r_1", "replay", "button")
    assert first["status"] == runs.RUNNING
    assert first["cellsTotal"] == 0 and first["finishedAt"] is None
    at("2026-12-18T18:15:09+05:30")
    second = runs.create("2023-01-16", "r_1", "replay", "button", cells_total=48, execution_arn="arn:x")
    assert second["startedAt"] == "2026-12-18T18:15:02+05:30"
    assert (second["cellsTotal"], second["executionArn"]) == (48, "arn:x")


def test_progress_and_finish(aws):
    runs.create("2023-01-16", "r_1", "replay", "button", cells_total=2)
    runs.add_progress("2023-01-16", "r_1", cellsScored=1)
    runs.add_progress("2023-01-16", "r_1", cellsScored=1, alertsWritten=6, cellsDone=1)
    done = runs.finish("2023-01-16", "r_1", cells_failed=1)
    assert (done["cellsScored"], done["alertsWritten"], done["cellsDone"], done["status"]) == (2, 6, 1, "DONE")
    assert done["cellsFailed"] == 1


def test_progress_on_a_missing_run_does_nothing(aws):
    assert runs.add_progress("2023-01-16", "r_gone", cellsDone=1) is None
    assert runs.finish("2023-01-16", "r_gone") is None
    assert runs.get("2023-01-16", "r_gone") is None


def test_unknown_counter_is_refused(aws):
    import pytest

    with pytest.raises(ValueError):
        runs.add_progress("2023-01-16", "r_1", cellsEaten=1)


def test_latest_by_date_and_by_mode(aws, at):
    at("2026-12-18T16:30:00+05:30")
    runs.create("2026-12-18", "r_live", "live", "schedule")
    at("2026-12-18T18:00:00+05:30")
    runs.create("2023-01-16", "r_a", "replay", "button")
    at("2026-12-19T09:00:00+05:30")
    runs.create("2023-01-16", "r_b", "replay", "button")
    assert runs.latest("2023-01-16")["runId"] == "r_b"
    assert runs.latest(mode="live")["runId"] == "r_live"
    assert runs.latest(mode="replay")["runId"] == "r_b"
    assert runs.latest("2023-01-17") is None


def test_active_ignores_finished_and_stuck_runs(aws, at):
    at("2026-12-18T18:00:00+05:30")
    runs.create("2023-01-16", "r_1", "replay", "button")
    at("2026-12-18T18:04:00+05:30")
    assert runs.active("2023-01-16")["runId"] == "r_1"
    at("2026-12-18T18:06:00+05:30")
    assert runs.active("2023-01-16") is None
    at("2026-12-18T18:07:00+05:30")
    runs.create("2023-01-16", "r_2", "replay", "button")
    runs.finish("2023-01-16", "r_2")
    assert runs.active("2023-01-16") is None
