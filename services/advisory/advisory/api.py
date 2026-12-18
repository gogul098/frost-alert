"""Advisory, as the other packages use it (BUILD_PLAN 3.5). An Alert is contracts/alerts.response.json.

get_alert(farmer_id, date) -> Alert | None        the stored Alert, with a one-hour link to its clip
make_alert(risk, farmer, run_id=None) -> Alert    decide + word + check + voice + save, for one farmer
get_advice(crop, stage, band, rain_or_cloudy)     the table row: actionCode, doBy, text, source
pregenerate(use_bedrock) -> counts                Bedrock wording ahead of time (SHOULD 2)
"""

from __future__ import annotations

from advisory import alerts, decide, store, voice, wording
from frostkit import deps

__all__ = ["get_advice", "get_alert", "make_alert", "pregenerate"]


def _audio_url(audio_key: str | None) -> str | None:
    return voice.sign(audio_key) if audio_key and voice.stored(audio_key) else None


def get_alert(farmer_id: str, date: str) -> dict | None:
    """The Alert for one farmer and night; `audioUrl` is signed only if the clip is really in S3, else null."""
    item = store.get_alert(farmer_id, date)
    return alerts.public(item, _audio_url(item.get("audioKey"))) if item else None


def _mode(risk: dict) -> str:
    if risk.get("mode") in ("live", "replay"):
        return risk["mode"]
    return "live" if str(risk.get("source", "")).startswith("live") else "replay"


def make_alert(risk: dict, farmer: dict, run_id: str | None = None) -> dict:
    """Build, voice and save the Alert for one farmer (a card asked for with no pipeline run behind it).

    The stage is worked out for the Risk's night from the sowing date, so an archived winter reads right.
    """
    stage = farmer.get("stage")
    if farmer.get("sowingDate"):
        stage = deps.farmers().stage_for(farmer["crop"], farmer["sowingDate"], risk["date"])
    decision = decide.decide(risk, {"crop": farmer.get("crop"), "stage": stage, "lowLying": farmer.get("lowLying")})
    message = alerts.message_for(decision)
    if message["audioKey"] and not voice.exists(message["audioKey"]):
        voice.create(message["hi"], message["audioKey"])
    item = alerts.build(risk, farmer, decision, message, run_id=run_id, mode=_mode(risk))
    store.put_alert(item)
    return alerts.public(item, _audio_url(item["audioKey"]))


def get_advice(crop: str, stage: str, band: str, rain_or_cloudy: bool) -> dict:
    """What the table says for a crop, stage and band (no chance in the text; the caller has the number)."""
    action = decide.action_for(band, bool(rain_or_cloudy))
    row = decide.advice(crop, stage, action)
    return {
        "actionCode": action,
        "doBy": row["doBy"],
        "text": dict(wording.action_sentence(crop, stage, action)),
        "source": {"name": row["source_name"], "url": row["source_url"]},
        "sourceQuote": row["source_quote"],
    }


def pregenerate(use_bedrock: bool = True) -> dict:
    from advisory import pregenerate as job

    return job.run(use_bedrock)
