"""The two tables advisory owns: `frost-alerts` (farmerId, date) and `frost-messages` (messageKey).

An Alert is stored with `audioKey`; the link to the clip is signed when it is read, never stored.
"""

from __future__ import annotations

from collections.abc import Iterable

from frostkit import db

ALERTS = "alerts"
MESSAGES = "messages"


def put_alerts(alerts: Iterable[dict]) -> int:
    """Batch write (one per farmer and night; a rerun replaces). Returns the count."""
    return db.batch_put(ALERTS, alerts)


def put_alert(alert: dict) -> None:
    db.put(ALERTS, alert)


def get_alert(farmer_id: str, date: str) -> dict | None:
    return db.get(ALERTS, {"farmerId": farmer_id, "date": date})


def get_message(message_key: str) -> dict | None:
    return db.get(MESSAGES, {"messageKey": message_key})


def put_message(item: dict) -> None:
    db.put(MESSAGES, item)
