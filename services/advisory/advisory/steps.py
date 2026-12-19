"""Pipeline steps run by Step Functions (function `frost-advisory-steps`, handler `advisory.steps.handler`).

    pickAction  (per area): decide, word and check once per (crop, stage, low-lying) group, write one Alert per
                farmer, and list only the voice clips not yet in S3.
    voiceNote   (per area, skipped when nothing is missing): make those clips.

Each step adds its progress to the run (`alertsWritten`, `cellsDone`). Never calls another Lambda.
"""

from __future__ import annotations

from advisory import alerts, decide, store, voice
from frostkit import deps, log, push, runs


def handler(event: dict, context: object = None) -> dict:
    op = event.get("op")
    if op == "pickAction":
        return pick_action(event)
    if op == "voiceNote":
        return voice_note(event)
    raise ValueError(f"unknown op {op!r}; advisory steps are pickAction and voiceNote")


def _farmers(cell_id: str, date: str) -> list[dict]:
    farmers_api, out, start = deps.farmers(), [], None
    while True:
        page = farmers_api.list_by_cell(cell_id, on_date=date, start=start)
        out.extend(page.get("farmers") or [])
        start = page.get("next")
        if not start:
            return out


def _stage(farmer: dict, date: str) -> str | None:
    if farmer.get("sowingDate") and not farmer.get("stage"):
        return deps.farmers().stage_for(farmer["crop"], farmer["sowingDate"], date)
    return farmer.get("stage")


def pick_action(event: dict) -> dict:
    """`step.scorearea.output.json` + op -> `step.pickaction.output.json`."""
    risk, date, run_id = event["risk"], event["date"], event["runId"]
    mode = event.get("mode", "replay")
    cell_id = risk["cellId"]
    groups: dict[tuple, tuple[dict, dict]] = {}
    items: list[dict] = []
    skipped = 0
    for farmer in _farmers(cell_id, date):
        crop, stage = farmer.get("crop"), _stage(farmer, date)
        if crop not in decide.CROPS or stage not in decide.STAGES:
            skipped += 1
            log.event("farmer_skipped", farmerId=farmer.get("farmerId"), crop=crop, stage=stage, cell=cell_id)
            continue
        group = (crop, stage, bool(farmer.get("lowLying")))
        if group not in groups:
            decision = decide.decide(risk, {"crop": crop, "stage": stage, "lowLying": group[2]})
            groups[group] = (decision, alerts.message_for(decision))
        decision, message = groups[group]
        items.append(alerts.build(risk, farmer, decision, message, run_id=run_id, mode=mode))

    written = store.put_alerts(items) if items else 0
    if written:
        runs.add_progress(date, run_id, alertsWritten=written)
    by_band = {"green": 0, "amber": 0, "red": 0}
    for item in items:
        by_band[item["band"]] += 1
    # The dusk push: live nights only, and only where there is something to do (amber or red).
    pushed = None
    if mode == "live" and written:
        pushed = push.notify((i["farmerId"] for i in items if i["band"] != "green"), date)

    clips = {m["audioKey"]: m["hi"] for _, m in groups.values() if m["audioKey"]}
    missing = sorted(k for k in clips if not voice.exists(k))
    if not missing:
        runs.add_progress(date, run_id, cellsDone=1)
    log.event(
        "alerts_written",
        runId=run_id,
        date=date,
        cell=cell_id,
        n=written,
        groups=len(groups),
        skipped=skipped,
        clipsMissing=len(missing),
        **({"pushed": pushed} if pushed and any(pushed.values()) else {}),
    )
    return {
        "runId": run_id,
        "date": date,
        "mode": mode,
        "cellId": cell_id,
        "band": risk.get("band"),
        "frostProb": risk.get("frostProb"),
        "farmers": written,
        "alerts": by_band,
        "messagesToSpeak": [{"audioKey": k, "textHi": clips[k]} for k in missing],
        "voice": {"cached": len(clips) - len(missing), "toCreate": len(missing)},
    }


def voice_note(event: dict) -> dict:
    """`step.pickaction.output.json` + op -> `step.voicenote.output.json`."""
    counts = {"cached": int((event.get("voice") or {}).get("cached", 0)), "created": 0, "failed": 0}
    for msg in event.get("messagesToSpeak") or []:
        if voice.exists(msg["audioKey"]):  # another area may have made it meanwhile
            counts["cached"] += 1
            continue
        result = voice.create(msg["textHi"], msg["audioKey"])
        counts["cached" if result == "skipped" else result] += 1
    runs.add_progress(event["date"], event["runId"], cellsDone=1)
    log.event("voice_notes", runId=event["runId"], cell=event.get("cellId"), **counts)
    return {
        "cellId": event.get("cellId"),
        "band": event.get("band"),
        "frostProb": event.get("frostProb"),
        "farmers": event.get("farmers"),
        "alerts": event.get("alerts"),
        "voice": counts,
    }
