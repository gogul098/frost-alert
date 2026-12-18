import re
from datetime import datetime

from frostkit import ids


def test_farmer_id_shape():
    assert re.fullmatch(r"f_[a-z0-9]{12}", ids.farmer_id())


def test_e2e_farmer_ids_are_marked():
    made = ids.e2e_farmer_id()
    assert re.fullmatch(r"f_e2e_[a-z0-9]{12}", made) and ids.is_e2e_farmer(made)
    assert not ids.is_e2e_farmer(ids.farmer_id()) and not ids.is_e2e_farmer("f_demo_0001")
    assert not ids.is_e2e_farmer(None)


def test_run_id_carries_the_night_and_the_ist_start_time():
    run = ids.run_id("2023-01-16", datetime.fromisoformat("2026-12-18T12:45:02+00:00"))
    assert re.fullmatch(r"r_20230116_181502_[0-9a-f]{4}", run)


def test_report_keys():
    assert ids.cell_date("29.00_75.50", "2023-01-16") == "29.00_75.50#2023-01-16"
    assert ids.report_id("29.00_75.50", "2023-01-16", "f_x") == "29.00_75.50#2023-01-16#f_x"
