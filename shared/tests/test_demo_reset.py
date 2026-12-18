"""scripts/demo_reset.py: the e2e sweep takes only the check's own data; the date sweep keeps the live nights."""

import sys
from pathlib import Path

from farmers import store as farmer_store
from frostkit import db, runs

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import demo_reset  # noqa: E402

CELL, LIVE, HERO = "31.50_74.75", "2026-12-18", "2026-01-10"
E2E, OLD_E2E, PERSON, DEMO = "f_e2e_aaaaaaaaaaaa", "f_q9rkp4v2vtx7", "f_realperson01", "f_demo_0001"


def _farmer(farmer_id: str, name: str) -> None:
    farmer_store.insert({"farmerId": farmer_id, "name": name, "village": "Amritsar", "cellId": CELL})


def _report(farmer_id: str, date: str) -> None:
    item = {"cellDate": f"{CELL}#{date}", "farmerId": farmer_id, "cellFarmer": f"{CELL}#{farmer_id}"}
    db.put("reports", {**item, "date": date, "kind": "report", "reportedAt": f"{date}T07:00:00+05:30"})


def _stored(table: str) -> set[str]:
    return {item["farmerId"] for item in db.table(table).scan()["Items"] if "farmerId" in item}


def _world() -> None:
    for farmer_id, name in ((E2E, "E2E check"), (OLD_E2E, "E2E check"), (PERSON, "Gurpreet"), (DEMO, "Demo")):
        _farmer(farmer_id, name)
        _report(farmer_id, HERO)
        db.put("alerts", {"farmerId": farmer_id, "date": LIVE})
    _report(E2E, LIVE)
    db.put("push_subs", {"farmerId": E2E})
    runs.create(LIVE, "r_20261218_020738_e8db", "live", "manual", cells_total=63)
    runs.create(HERO, "r_20260110_023000_abcd", "replay", "button", cells_total=19)


def _area_count() -> int:
    return int(farmer_store.get(farmer_store.counter_id(CELL))["farmers"])


def test_the_check_removes_only_its_own_farmer(aws):
    _world()
    removed = demo_reset.remove_e2e(only=[E2E])
    assert removed == {"farmers": 1, "reports": 2, "alerts": 1, "push_subs": 1}
    assert farmer_store.get(E2E) is None and farmer_store.get(OLD_E2E) is not None
    assert E2E not in _stored("reports") | _stored("alerts") | _stored("push_subs")
    assert _area_count() == 3


def test_the_sweep_takes_every_e2e_farmer_and_nothing_else(aws):
    _world()
    assert demo_reset.remove_e2e(dry_run=True) == {"farmers": 2, "reports": 3, "alerts": 2, "push_subs": 1}
    assert _area_count() == 4, "a dry run deletes nothing"
    demo_reset.remove_e2e()
    assert _stored("reports") == _stored("alerts") == {PERSON, DEMO}
    assert farmer_store.get(PERSON) and farmer_store.get(DEMO) and _area_count() == 2


def test_the_date_sweep_keeps_the_live_night_and_its_pointer(aws):
    _world()
    doomed = demo_reset.archived_keys("runs", LIVE)
    assert doomed == [{"date": HERO, "runId": "r_20260110_023000_abcd"}]
    db.batch_delete("runs", doomed)
    assert runs.latest(mode="live")["runId"] == "r_20261218_020738_e8db"
