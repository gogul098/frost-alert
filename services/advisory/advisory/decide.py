"""Code decides: one action per farmer from the night's Risk, by a fixed rule and the advice table.

Pure functions over contract-shaped dictionaries (`risk.response.json`, a Farmer). No AWS, no clock.

    green -> NO_ACTION          nothing to do tonight
    amber -> COVER_AND_CHECK    cover and check; never asks for water
    red   -> WATER_TONIGHT      move the next planned watering to this evening, keep it light (never an extra one)
    red and a rainy or cloudy night -> SKIP_RAIN

A low-lying field uses the 5 C frost line (`frostProbLowLying`, `bandLowLying`), every other field the 4 C line.
The band always comes from the Risk (forecast owns the band lines; they may move), never from a line here.
The table (`advice_table.csv`) holds the wording in English, the "do it by" time and the PAU or IMD source.
"""

from __future__ import annotations

import csv
from functools import cache
from pathlib import Path

CROPS = ("potato", "mustard")
STAGES = ("early", "mid", "late")
WATER_TONIGHT, COVER_AND_CHECK, SKIP_RAIN, NO_ACTION = "WATER_TONIGHT", "COVER_AND_CHECK", "SKIP_RAIN", "NO_ACTION"
ACTIONS = (WATER_TONIGHT, COVER_AND_CHECK, SKIP_RAIN, NO_ACTION)
FROST_LINE_C = 4.0
LOW_LYING_LINE_C = 5.0  # stated assumption: cold air pools in low spots (BUILD_PLAN 2)

TABLE_PATH = Path(__file__).with_name("advice_table.csv")
TABLE_COLUMNS = ("crop", "stage", "actionCode", "doBy", "text_en", "source_name", "source_url", "source_quote")


@cache
def advice_table() -> dict[tuple[str, str, str], dict]:
    """(crop, stage, actionCode) -> row. Read once per process; `doBy` is None where the row has none."""
    rows: dict[tuple[str, str, str], dict] = {}
    with TABLE_PATH.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != TABLE_COLUMNS:
            raise ValueError(f"advice_table.csv columns are {reader.fieldnames}, expected {TABLE_COLUMNS}")
        for row in reader:
            key = (row["crop"], row["stage"], row["actionCode"])
            if key in rows:
                raise ValueError(f"advice_table.csv repeats {key}")
            rows[key] = {**row, "doBy": row["doBy"] or None}
    return rows


def advice(crop: str, stage: str, action_code: str) -> dict:
    """The table row for one message type. Raises ValueError for an unknown crop, stage or action."""
    if crop not in CROPS:
        raise ValueError(f"unknown crop {crop!r}; known: {CROPS}")
    if stage not in STAGES:
        raise ValueError(f"unknown stage {stage!r}; known: {STAGES}")
    if action_code not in ACTIONS:
        raise ValueError(f"unknown action {action_code!r}; known: {ACTIONS}")
    return advice_table()[(crop, stage, action_code)]


def action_for(band: str, rain_or_cloudy: bool) -> str:
    """The one rule: green -> nothing, amber -> cover and check, red -> water (or skip on a rainy/cloudy night)."""
    if band == "green":
        return NO_ACTION
    if band == "amber":
        return COVER_AND_CHECK
    if band == "red":
        return SKIP_RAIN if rain_or_cloudy else WATER_TONIGHT
    raise ValueError(f"unknown band {band!r}")


def chance_pct(frost_prob: float) -> int:
    """`round(frostProb * 100)`, the one number on the card, in the text and in the voice note (BUILD_PLAN 3.1)."""
    return int(round(float(frost_prob) * 100))


def decide(risk: dict, farmer: dict) -> dict:
    """The decision for one farmer on one night.

    `farmer` needs `crop`, `stage` (for the night's date) and `lowLying`. Returns the facts every later step
    uses: band, chance, action, "do it by" time, source, and the "why" numbers for this farmer's frost line.
    """
    crop, stage = farmer.get("crop"), farmer.get("stage")
    low = bool(farmer.get("lowLying"))
    prob_field, band_field, model_field = (
        ("frostProbLowLying", "bandLowLying", "frostProbModelLowLying")
        if low
        else ("frostProb", "band", "frostProbModel")
    )
    if not risk.get(band_field):
        raise ValueError(f"the Risk for {risk.get('cellId')} {risk.get('date')} has no {band_field}")
    prob = float(risk[prob_field])
    band = risk[band_field]
    prob_model = float(risk.get(model_field, prob))
    rain_or_cloudy = bool(risk.get("rainOrCloudyNight"))
    action_code = action_for(band, rain_or_cloudy)
    row = advice(crop, stage, action_code)
    return {
        "crop": crop,
        "stage": stage,
        "lowLying": low,
        "band": band,
        "frostProb": prob,
        "chancePct": chance_pct(prob),
        "frostProbModel": prob_model,
        "thresholdC": LOW_LYING_LINE_C if low else FROST_LINE_C,
        "lowLyingApplied": low,
        "rainOrCloudyNight": rain_or_cloudy,
        "actionCode": action_code,
        "doBy": row["doBy"],
        "source": {"name": row["source_name"], "url": row["source_url"]},
    }


def facts(decision: dict) -> dict:
    """What the number check compares a text against (`check.check_message`)."""
    return {
        "chancePct": None if decision["actionCode"] == NO_ACTION else decision["chancePct"],
        "doBy": decision["doBy"],
        "actionCode": decision["actionCode"],
        "crop": decision["crop"],
    }
