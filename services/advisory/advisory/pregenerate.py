"""SHOULD 2: Amazon Bedrock rewords each Hindi action sentence once, ahead of time; code checks every word.

    python -m advisory.pregenerate          (scripts/pregenerate_messages.py calls api.pregenerate(True))

For each of the 24 table rows, Claude Haiku 4.5 (Converse, `MODEL_ID`, temperature 0.2) is asked to reword
the action into simpler spoken Hindi: reword only, same action, no numbers, no chemicals. The answer is
composed into the full message at every chance its band allows and run through `check.check_message`; only
a sentence that passes every time is stored in `frost-messages` (`wording: "bedrock"`, model ID, template
version). Errors and failed checks are counted and logged, never raised, and leave the template in place.
The nightly pipeline never calls Bedrock: with `BEDROCK_WORDING=on` it reads this table, else the templates.
"""

from __future__ import annotations

import os
import re
import sys
import time

from advisory import check, decide, store, wording
from frostkit import aws, clock, log

DEFAULT_MODEL_ID = "au.anthropic.claude-haiku-4-5-20251001-v1:0"
CROP_HI = {"potato": "आलू", "mustard": "सरसों"}
SYSTEM = (
    "You reword one line of farm advice into simple spoken Hindi for a 15-second voice note to a farmer in "
    "Punjab or Haryana. Rules: reword only and keep exactly the same action; add no advice; write no numbers "
    "and no times; name no chemical, fertiliser, medicine or brand and give no amount or dose; never suggest "
    "fire or smoke; name the crop; one or two short sentences in Devanagari script. Reply with the Hindi "
    "sentences only."
)


def _chances(action_code: str) -> list[int | None]:
    """Every chance the sentence could be spoken with: all of 1-100, because the band lines may move."""
    return [None] if action_code == decide.NO_ACTION else list(range(1, 101))


def check_candidate(crop: str, stage: str, action_code: str, hindi: str, do_by: str | None) -> tuple[bool, list]:
    """A Bedrock sentence passes only if every full message it can appear in passes the strict check."""
    if re.search(r"\d", hindi):
        return False, ["unknown_number: the action sentence itself must carry no number"]
    for pct in _chances(action_code):
        text = wording.compose(crop, stage, action_code, pct, do_by, hindi_action=hindi)["hi"]
        ok, reasons = check.check_message(text, wording.facts_for(crop, action_code, pct, do_by), lang="hi")
        if not ok:
            return False, reasons
    return True, []


def _prompt(crop: str, template: dict) -> str:
    return (
        f"Crop: {crop} ({CROP_HI[crop]}).\n"
        f"Advice in English: {template['en']}\n"
        f"Current Hindi: {template['hi']}\n"
        "Write the same advice in simpler spoken Hindi."
    )


def _clean(text: str) -> str:
    lines = [ln.strip().strip("\"'“”") for ln in text.strip().splitlines() if ln.strip()]
    return re.sub(r"\s+", " ", " ".join(lines[:2])).strip()


def ask(client: object, model_id: str, crop: str, template: dict) -> str:
    resp = client.converse(
        modelId=model_id,
        system=[{"text": SYSTEM}],
        messages=[{"role": "user", "content": [{"text": _prompt(crop, template)}]}],
        inferenceConfig={"maxTokens": 300, "temperature": 0.2},
    )
    parts = resp["output"]["message"]["content"]
    return _clean(" ".join(p["text"] for p in parts if "text" in p))


def run(use_bedrock: bool = True, *, client: object | None = None) -> dict:
    """-> {"rows", "stored", "failedCheck", "errors", "skipped"}."""
    rows = decide.advice_table()
    counts = {"rows": len(rows), "stored": 0, "failedCheck": 0, "errors": 0, "skipped": 0}
    if not use_bedrock:
        counts["skipped"] = len(rows)
        return counts
    model_id = os.environ.get("MODEL_ID") or DEFAULT_MODEL_ID
    client = client or aws.client("bedrock-runtime")
    for (crop, stage, action), row in sorted(rows.items()):
        template = wording.action_sentence(crop, stage, action)
        started = time.monotonic()
        try:
            hindi = ask(client, model_id, crop, template)
        except Exception as exc:  # any failure leaves the template in place; counted, never raised
            counts["errors"] += 1
            log.error("bedrock_wording_error", exc, crop=crop, stage=stage, action=action, modelId=model_id)
            continue
        ok, reasons = check_candidate(crop, stage, action, hindi, row["doBy"])
        log.event(
            "bedrock_wording",
            crop=crop,
            stage=stage,
            action=action,
            modelId=model_id,
            passed=ok,
            reasons=reasons[:3],
            ms=round((time.monotonic() - started) * 1000),
        )
        if not ok:
            counts["failedCheck"] += 1
            continue
        store.put_message(
            {
                "messageKey": wording.message_key(crop, stage, action),
                "crop": crop,
                "stage": stage,
                "actionCode": action,
                "language": "hi",
                "text": hindi,
                "wording": "bedrock",
                "modelId": model_id,
                "templateVersion": wording.version(),
                "numbersChecked": True,
                "createdAt": clock.iso(),
            }
        )
        counts["stored"] += 1
    wording.clear_cache()
    return counts


def main() -> int:
    counts = run(use_bedrock=True)
    print(counts)
    return 0 if counts["errors"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
