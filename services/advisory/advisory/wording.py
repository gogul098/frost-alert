"""Words follow: the message for one decision, in English and Hindi, from hand-written templates.

    compose(crop, stage, actionCode, chancePct, doBy) -> {"en", "hi", "wording"}

A message is the chance sentence (left out on a quiet night, which carries no number), the action sentence
for (crop, stage, action), and the "do it by" sentence where the row has a time. The action sentences hold
no numbers, so the only numbers in a message are the two facts, filled in here by code.

`compose_checked` adds the code check (`check.check_texts`). With `BEDROCK_WORDING=on` it first tries the
Hindi action sentence Amazon Bedrock wrote ahead of time (`frost-messages`, SHOULD 2); a Bedrock text that
fails the check is logged and replaced by the template, which is checked again. A text that fails is never
spoken: the caller gets `numbersChecked: false` and makes no audio for it.
"""

from __future__ import annotations

import json
import os
import re
import time
from functools import cache
from pathlib import Path

from advisory import check
from advisory.decide import NO_ACTION

TEMPLATES_PATH = Path(__file__).with_name("templates.json")
_MESSAGE_TTL_SEC = 300
_message_cache: dict[str, tuple[float, dict | None]] = {}


@cache
def templates() -> dict:
    return json.loads(TEMPLATES_PATH.read_text(encoding="utf-8"))


def version() -> str:
    """Template version; part of every audio key, so changed Hindi lines get new clips."""
    return templates()["version"]


def action_sentence(crop: str, stage: str, action_code: str) -> dict:
    """{"en", "hi"} action sentence for one row (no numbers)."""
    try:
        return templates()["actions"][crop][stage][action_code]
    except KeyError:
        raise ValueError(f"no template for {crop}/{stage}/{action_code}") from None


def spoken_time(do_by: str, lang: str) -> str:
    """ "20:00" -> "8 PM" (en) or the Hindi "night 8 o'clock" (hi). Minutes are kept when not zero ("8:30 PM")."""
    hour, _, minute = do_by.partition(":")
    h24, mins = int(hour), int(minute or 0)
    h12 = h24 % 12 or 12
    shown = f"{h12}:{mins:02d}" if mins else str(h12)
    if lang == "en":
        return templates()["time"]["en"].format(hour=shown, ampm="AM" if h24 < 12 else "PM")
    period = "सुबह" if 4 <= h24 < 12 else "दोपहर" if 12 <= h24 < 16 else "शाम" if 16 <= h24 < 20 else "रात"
    return templates()["time"]["hi"].format(hour=shown, period=period)


def compose(
    crop: str,
    stage: str,
    action_code: str,
    chance_pct: int | None,
    do_by: str | None,
    *,
    hindi_action: str | None = None,
) -> dict:
    """{"en", "hi", "wording"}. `hindi_action` replaces the template's Hindi action sentence (Bedrock wording)."""
    t = templates()
    action = action_sentence(crop, stage, action_code)
    parts: dict[str, list[str]] = {"en": [], "hi": []}
    if action_code != NO_ACTION:
        if chance_pct is None:
            raise ValueError(f"{action_code} needs the chance")
        for lang in parts:
            parts[lang].append(t["chance"][lang].format(pct=int(chance_pct)))
    parts["en"].append(action["en"])
    parts["hi"].append(hindi_action.strip() if hindi_action else action["hi"])
    by = t["doBy"].get(action_code)
    if do_by and by:
        for lang in parts:
            parts[lang].append(by[lang].format(time=spoken_time(do_by, lang)))
    return {
        "en": " ".join(parts["en"]),
        "hi": " ".join(parts["hi"]),
        "wording": "bedrock" if hindi_action else "template",
    }


def facts_for(crop: str, action_code: str, chance_pct: int | None, do_by: str | None) -> dict:
    return {
        "chancePct": None if action_code == NO_ACTION else chance_pct,
        "doBy": do_by,
        "actionCode": action_code,
        "crop": crop,
    }


def compose_checked(crop: str, stage: str, action_code: str, chance_pct: int | None, do_by: str | None) -> dict:
    """compose + check, Bedrock wording first when switched on, template as the fallback.

    Returns {"en", "hi", "wording", "numbersChecked", "checkReasons", "bedrockRejected"}.
    """
    from frostkit import log  # imported here so the pure functions above need nothing but the standard library

    facts = facts_for(crop, action_code, chance_pct, do_by)
    bedrock_rejected: dict | None = None
    message = bedrock_message(crop, stage, action_code) if bedrock_wording_on() else None
    if message:
        texts = compose(crop, stage, action_code, chance_pct, do_by, hindi_action=message["text"])
        ok, reasons = check.check_texts(texts, facts)
        if ok:
            return {**texts, "numbersChecked": True, "checkReasons": {}, "bedrockRejected": None}
        bedrock_rejected = reasons
        log.event(
            "wording_check_failed",
            wording="bedrock",
            crop=crop,
            stage=stage,
            action=action_code,
            chancePct=chance_pct,
            reasons=reasons,
        )
    texts = compose(crop, stage, action_code, chance_pct, do_by)
    ok, reasons = check.check_texts(texts, facts)
    if not ok:
        log.event(
            "wording_check_failed",
            level="error",
            wording="template",
            crop=crop,
            stage=stage,
            action=action_code,
            chancePct=chance_pct,
            reasons=reasons,
        )
    return {
        **texts,
        "numbersChecked": ok,
        "checkReasons": {k: v for k, v in reasons.items() if v},
        "bedrockRejected": bedrock_rejected,
    }


# ---------------------------------------------------------------- sharing a live note (config feature `share`)


def share_text(hindi_note: str, app_url: str | None) -> str:
    """What a farmer forwards: the Hindi test line, the note, then the app link (when known)."""
    lines = [templates()["share"]["testLine"]["hi"], hindi_note]
    if app_url:
        lines.append(app_url)
    return "\n".join(lines)


def share_audio_name(date: str, town: str) -> str:
    """`frost-alert-TEST-2026-12-18-amritsar.mp3`: the warning travels with the file too."""
    slug = re.sub(r"[^a-z0-9]+", "-", town.lower()).strip("-") or "area"
    return templates()["share"]["audioName"].format(date=date, town=slug)


# ---------------------------------------------------------------- Bedrock wording (SHOULD 2), read only here


def bedrock_wording_on() -> bool:
    return os.environ.get("BEDROCK_WORDING", "off").lower() == "on"


def message_key(crop: str, stage: str, action_code: str, lang: str = "hi") -> str:
    return f"{crop}#{stage}#{action_code}#{lang}"


def bedrock_message(crop: str, stage: str, action_code: str) -> dict | None:
    """The stored Bedrock sentence for a row, cached for five minutes per process; None if there is none.

    The Lambdas never call Bedrock (their role has no Bedrock permission): sentences are made ahead of time
    by scripts/pregenerate_messages.py and only read here. Any failure to read one fails closed: None, so
    the checked template text is used."""
    key = message_key(crop, stage, action_code)
    now = time.monotonic()
    hit = _message_cache.get(key)
    if hit and now - hit[0] < _MESSAGE_TTL_SEC:
        return hit[1]
    from advisory import store
    from frostkit import log

    try:
        item = store.get_message(key)
    except Exception as exc:  # AccessDenied, throttling, a missing table: the template text it is
        log.error("bedrock_message_unreadable", exc, messageKey=key)
        item = None
    if item and (item.get("wording") != "bedrock" or item.get("templateVersion") != version() or not item.get("text")):
        item = None
    _message_cache[key] = (now, item)
    return item


def clear_cache() -> None:
    _message_cache.clear()
