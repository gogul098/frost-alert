"""Training rows for the field-frost model: one row per area-night with a clear answer from people.

Reads the reports and Risk tables; writes nothing. The same rules as `learn`: only volunteer and
relayed answers count, "unsure" is ignored, a night needs at least `learn.MIN_REPORTS` yes/no
answers and a majority. Demo, simulated and visitor answers never become a label.
"""
from __future__ import annotations

from forecast import learn, reports, score, sources, store
from frostkit import clock


def label(yes: int, no: int) -> int | None:
    """1 frost, 0 no frost, None when the night does not count (too few answers, or a tie)."""
    if yes + no < learn.MIN_REPORTS or yes == no:
        return None
    return int(yes > no)


def _risk(cell_id: str, date: str, stored: dict) -> dict | None:
    """The night's stored Risk, else (archived nights) the Risk re-made from the archive."""
    risk = stored.get((cell_id, date))
    if risk is None:
        found = sources.archive(cell_id, date)
        if found is None:
            return None
        risk = score.risk_from(found, computed_at=clock.iso())
    return risk


def rows_for_date(date: str) -> list[dict]:
    by_cell: dict[str, list[dict]] = {}
    for item in store.reports_for_date(date):
        if (reports.source_of(item) in learn.LEARNING_SOURCES and not item.get("simulated")
                and item["frostSeen"] in ("yes", "no")):
            by_cell.setdefault(item["cellId"], []).append(item)
    labels = {}
    for cell_id, items in by_cell.items():
        yes = sum(1 for i in items if i["frostSeen"] == "yes")
        labels[cell_id] = (yes, label(yes, len(items) - yes))
    counted = sorted(c for c, (_, frost) in labels.items() if frost is not None)
    stored = store.get_risks((c, date) for c in counted) if counted else {}
    rows = []
    for cell_id in counted:
        items, (yes, frost) = by_cell[cell_id], labels[cell_id]
        risk = _risk(cell_id, date, stored)
        if risk is None:
            continue
        inputs = risk.get("inputs", {})
        rows.append({
            "cellId": cell_id, "date": date, "frost": frost, "yes": yes, "no": len(items) - yes,
            "lowShare": round(sum(1 for i in items if i.get("lowLying")) / len(items), 4),
            "tminModelC": float(risk["tminModelC"]), "sdC": float(risk["sdC"]),
            "frostProbModel": float(risk["frostProbModel"]),
            "cloud": inputs.get("cloud_night"), "wind": inputs.get("wind_night"),
            "observedTminC": risk.get("observedTminC"),
        })
    return rows


def training_rows(start: str, end: str) -> list[dict]:
    """Every countable area-night from `start` to `end` (evening dates, inclusive), oldest first."""
    rows, date = [], start
    while date <= end:
        rows += rows_for_date(date)
        date = clock.add_days(date, 1)
    return rows
