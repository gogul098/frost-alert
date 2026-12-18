"""One Alert (contracts/alerts.response.json) from a Risk, a Farmer and the decision for them.

Shared by the pipeline step (`steps.pickAction`, many farmers) and the API (`api.make_alert`, one farmer).
"""

from __future__ import annotations

import os

from advisory import check, decide, voice, wording
from frostkit import log

ALERT_FIELDS = (
    "farmerId",
    "date",
    "runId",
    "mode",
    "cellId",
    "crop",
    "stage",
    "lowLying",
    "band",
    "frostProb",
    "chancePct",
    "actionCode",
    "doBy",
    "text",
    "audioUrl",
    "wording",
    "numbersChecked",
    "source",
    "why",
    "next3Nights",
)
EXTRA_FIELDS = ("audioKey", "shareAudioName")


def share_for(risk: dict, farmer: dict, decision: dict, message: dict, mode: str) -> tuple[str | None, str | None]:
    """(text.share, audio file name) for a live, checked note; (None, None) for a replayed one, so a replayed
    red night can never be forwarded as if it were tonight. `APP_URL` (the public link) ends the note."""
    if mode != "live" or not message["numbersChecked"]:
        return None, None
    share = wording.share_text(message["hi"], os.environ.get("APP_URL"))
    facts = wording.facts_for(decision["crop"], decision["actionCode"], decision["chancePct"], decision["doBy"])
    ok, reasons = check.check_share(share, facts, wording.templates()["share"]["testLine"]["hi"])
    if not ok:
        log.event("share_check_failed", level="error", farmerId=farmer.get("farmerId"), reasons=reasons)
        return None, None
    town = (risk.get("towns") or [farmer.get("village") or risk["cellId"]])[0]
    return share, wording.share_audio_name(risk["date"], town)


def message_for(decision: dict) -> dict:
    """Checked wording for one decision, and the clip it plays (None when the text failed the check)."""
    msg = wording.compose_checked(
        decision["crop"], decision["stage"], decision["actionCode"], decision["chancePct"], decision["doBy"]
    )
    key = None
    if msg["numbersChecked"]:
        key = voice.audio_key(
            decision["crop"],
            decision["stage"],
            decision["actionCode"],
            decision["chancePct"],
            wording_kind=msg["wording"],
            text_hi=msg["hi"],
        )
    return {**msg, "audioKey": key}


def _next_nights(risk: dict, low_lying: bool) -> list[dict]:
    nights = []
    for night in risk.get("next3Nights") or []:
        prob = night.get("frostProbLowLying") if low_lying else None
        band = night.get("bandLowLying") if low_lying else None
        prob = night["frostProb"] if prob is None else prob
        nights.append(
            {
                "date": night["date"],
                "frostProb": prob,
                "chancePct": decide.chance_pct(prob),
                "band": band or night.get("band"),
            }
        )
    return nights


def build(risk: dict, farmer: dict, decision: dict, message: dict, *, run_id: str | None, mode: str) -> dict:
    """The stored Alert: the contract fields except `audioUrl`, plus `audioKey` and `shareAudioName`."""
    share, share_audio = share_for(risk, farmer, decision, message, mode)
    item = {
        "farmerId": farmer["farmerId"],
        "date": risk["date"],
        "runId": run_id,
        "mode": mode,
        "cellId": risk["cellId"],
        "crop": decision["crop"],
        "stage": decision["stage"],
        "lowLying": decision["lowLying"],
        "band": decision["band"],
        "frostProb": decision["frostProb"],
        "chancePct": decision["chancePct"],
        "actionCode": decision["actionCode"],
        "doBy": decision["doBy"],
        "text": {"en": message["en"], "hi": message["hi"], "share": share},
        "audioKey": message["audioKey"],
        "shareAudioName": share_audio,
        "wording": message["wording"],
        "numbersChecked": message["numbersChecked"],
        "source": decision["source"],
        "why": {
            "tminC": risk.get("tminC"),
            "sdC": risk.get("sdC"),
            "thresholdC": decision["thresholdC"],
            "lowLyingApplied": decision["lowLyingApplied"],
            "frostProbModel": decision["frostProbModel"],
            "areaCorrectionC": risk.get("areaCorrectionC", 0.0),
            "reportsUsed": risk.get("reportsUsed", 0),
            "rainOrCloudyNight": decision["rainOrCloudyNight"],
            "inputs": risk.get("inputs") or {},
            "modelVersion": risk.get("modelVersion"),
            "source": risk.get("source"),
            "correctionFrom": risk.get("correctionFrom"),  # station | reports | None (contract C10)
            "truthNightsUsed": risk.get("truthNightsUsed", 0),
        },
        "next3Nights": _next_nights(risk, decision["lowLying"]),
    }
    if message.get("checkReasons"):
        item["checkReasons"] = message["checkReasons"]
    return item


def public(item: dict, audio_url: str | None) -> dict:
    """The Alert as the API returns it: contract field order, `audioUrl` filled in, the extra fields kept."""
    out = {k: item.get(k) for k in ALERT_FIELDS}
    out["audioUrl"] = audio_url
    for k in EXTRA_FIELDS:
        out[k] = item.get(k)
    text = dict(item.get("text") or {})
    text.setdefault("share", None)
    out["text"] = text
    if item.get("checkReasons"):
        out["checkReasons"] = item["checkReasons"]
    return out
