"""Write the files the web host serves by running the packages' own code from the laptop. Safe to re-run.

    source scripts/env.sh && python scripts/export_static.py     deployed tables and bucket; makes missing clips
    python scripts/export_static.py --local                       in-memory tables, no voice, API on localhost:8100

Writes under web/app/public/:
    data/config.json             API address, demo and season settings, towns, lines, feature flags
    data/accuracy.json           model/accuracy.json, unchanged
    data/season_index.json       model/season_index.json, unchanged (80 town-winters)
    data/season/<town>_<winter>.json   every town-winter strip (forecast.api.season)
    data/wall.json               all 80 strips as one character per evening (contracts/wall.response.json)
    data/december.json           model/retro/<latest>.json when the training agent has written it
    data/cards/<town>_<winter>/<crop>/<date>.json   the demo farmers' card for every night of the chosen winter
    audio/<audioKey>             the clips those cards play (keys come from the Alert, never rebuilt here)
"""

import argparse
import json
import os
import shutil
from datetime import date, timedelta

import _repo

from frostkit import aws, contracts, deps, paths

OUT = _repo.ROOT / "web" / "app" / "public"
BRAND = {"name": "Frost Alert", "promise": "One call at dusk. Scored every morning."}
CROPS = ["potato", "mustard"]
FEATURES = (
    "wall", "share", "learn", "hindiFirst", "assistant", "areaAdjust", "ruleComparison",
    "push", "map", "ask", "bedrockWording",
)  # fmt: skip
DEFAULT_FEATURES = "wall,share,hindiFirst"
TRUTH_SOURCE_LABEL = "Weather station 08:30 report (SYNOP)"
LOCAL_API = "http://localhost:8100"
WALL_MAX_BYTES = 60_000
# (band, cold that morning) -> wall character; "-" marks an evening with no data
CODES = {
    ("green", False): "g", ("green", True): "G",
    ("amber", False): "a", ("amber", True): "A",
    ("red", False): "r", ("red", True): "R",
}  # fmt: skip


def write_json(relpath: str, data: object) -> int:
    path = OUT / relpath
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    path.write_text(text, encoding="utf-8")
    return len(text.encode())


def model_json(relpath: str) -> dict:
    return json.loads((paths.model_dir() / relpath).read_text())


def strip_slug(town_entry: dict) -> str:
    """`season_extra/sri-ganganagar.json` -> `sri-ganganagar`: the name used in /data/season/ file names."""
    return town_entry["file"].rsplit("/", 1)[-1].removesuffix(".json")


def export_seasons(index: dict) -> dict[tuple[str, str], dict]:
    forecast = deps.forecast()
    strips = {}
    for town in index["towns"]:
        slug = strip_slug(town)
        for winter in town["winters"]:
            strip = forecast.season(slug, winter["winter"])
            write_json(f"data/season/{slug}_{winter['winter']}.json", strip)
            strips[slug, winter["winter"]] = strip
    return strips


def codes_for(nights: list[dict]) -> tuple[str, str]:
    """(first date, one character per evening from it to the last night, '-' where a night is missing)."""
    by_date = {n["date"]: CODES[n["band"], bool(n["frostObserved"])] for n in nights}
    first, last = date.fromisoformat(min(by_date)), date.fromisoformat(max(by_date))
    days = (last - first).days + 1
    return first.isoformat(), "".join(by_date.get((first + timedelta(d)).isoformat(), "-") for d in range(days))


def wall(index: dict, strips: dict[tuple[str, str], dict]) -> dict:
    rows = []
    for town in index["towns"]:
        slug = strip_slug(town)
        for counts in town["winters"]:
            strip = strips[slug, counts["winter"]]
            first, codes = codes_for(strip["nights"])
            check_codes(slug, counts, codes)
            rows.append({
                "town": slug, "name": town["town"], "state": town["state"], "winter": counts["winter"],
                "cellId": town["cellId"], "firstDate": first,
                **{k: counts[k] for k in ("coldNights", "caught", "missed", "alerts", "falseAlarms",
                                          "ruleCaught", "ruleAlerts", "forecastSource")},
                "codes": codes,
            })  # fmt: skip
    result = {
        "amberLine": index["amberLine"],
        "redLine": index["redLine"],
        "thresholdC": index["thresholdC"],
        "totals": index["totals"],
        "byWinter": index["byWinter"],
        "worstWinter": index["worstWinterOverall"],
        "strips": rows,
    }
    nights = sum(len(r["codes"]) - r["codes"].count("-") for r in rows)
    missed = sum(r["codes"].count("G") for r in rows)
    if (nights, missed) != (index["totals"]["nights"], index["totals"]["missed"]):
        raise SystemExit(f"wall disagrees with season_index totals: {nights} nights, {missed} missed")
    return result


def check_codes(slug: str, counts: dict, codes: str) -> None:
    """The characters must reproduce the index's counts for this town-winter, or the export stops."""
    found = {
        "nights": len(codes) - codes.count("-"),
        "coldNights": sum(codes.count(c) for c in "GAR"),
        "caught": codes.count("A") + codes.count("R"),
        "missed": codes.count("G"),
        "alerts": sum(codes.count(c) for c in "aArR"),
        "falseAlarms": codes.count("a") + codes.count("r"),
    }
    wrong = {k: (v, counts[k]) for k, v in found.items() if v != counts[k]}
    if wrong:
        raise SystemExit(f"{slug} {counts['winter']}: strip and season_index disagree (strip, index): {wrong}")


def config(api_url: str, strip: dict, index: dict, features_on: set[str]) -> dict:
    demo = contracts.demo()
    forecast = deps.forecast()
    features = {name: name in features_on for name in FEATURES}
    features["areaAdjust"] = os.environ.get("AREA_ADJUST", "off") == "on"
    return {
        "brand": BRAND,
        "demo": {
            "farmerId": demo["demoFarmers"]["potato"],
            "heroDate": demo["heroDate"],
            "replayDates": demo["replayDates"],
        },
        "season": {
            "town": strip["town"],
            "name": strip["name"],
            "winter": strip["winter"],
            "farmerIds": demo["demoFarmers"],
        },
        "towns": forecast.towns(),
        "crops": CROPS,
        "features": features,
        "vapidPublicKey": None,
        "map": None,
        "assistantUrl": None,
        "modelVersion": strip["modelVersion"],
        "amberLine": index["amberLine"],
        "redLine": index["redLine"],
        "truthSourceLabel": TRUTH_SOURCE_LABEL,
        "apiUrl": api_url,
        "liveSince": demo["liveSince"],
        "retroSince": demo["retroSince"],
    }


def latest_retro() -> dict | None:
    folder = paths.model_dir() / "retro"
    files = sorted(folder.glob("*.json")) if folder.is_dir() else []
    return json.loads(files[-1].read_text()) if files else None


def copy_clip(key: str) -> None:
    path = OUT / key
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        aws.client("s3").download_file(aws.bucket(), key, str(path))


def card(farmer_id: str, night: str, with_audio: bool) -> dict:
    farmers, forecast, advisory = deps.farmers(), deps.forecast(), deps.advisory()
    farmer = farmers.get_farmer(farmer_id, on_date=night)
    if farmer is None:
        raise SystemExit(f"demo farmer {farmer_id} not found: seed first (scripts/seed.sh)")
    cell = farmer["cellId"]
    risk = forecast.score_now(cell, night)  # always re-scored: a stored Risk may predate the current model
    if risk is None:
        raise SystemExit(f"no archived forecast for area {cell} on {night}")
    alert = advisory.make_alert(risk, farmer)
    key = alert.pop("audioKey", None) if with_audio else None
    if key:
        copy_clip(key)
    alert["audioUrl"] = f"/{key}" if key else None
    return {
        "status": "ready",
        "date": night,
        "mode": "replay",
        "farmer": farmer,
        "alert": alert,
        "truth": forecast.truth(cell, night),
        "report": None,
        "run": None,
    }


def export_cards(strip: dict, with_audio: bool) -> int:
    """Every demo card of the hero winter; with audio, also drops clips under audio/ that no card plays."""
    folder = f"data/cards/{strip['town']}_{strip['winter']}"
    played: set[str] = set()
    n = 0
    for crop, farmer_id in contracts.demo()["demoFarmers"].items():
        for night in strip["nights"]:
            made = card(farmer_id, night["date"], with_audio)
            write_json(f"{folder}/{crop}/{night['date']}.json", made)
            if made["alert"]["audioUrl"]:
                played.add(made["alert"]["audioUrl"].lstrip("/"))
            n += 1
    if with_audio:
        for clip in (OUT / "audio").rglob("*.mp3"):
            if str(clip.relative_to(OUT)) not in played:
                clip.unlink()
    return n


def export(api_url: str, features_on: set[str], with_cards: bool, with_audio: bool) -> str:
    shutil.rmtree(OUT / "data", ignore_errors=True)  # the export owns data/; clips in audio/ are kept
    demo = contracts.demo()
    index = model_json("season_index.json")
    strips = export_seasons(index)
    strip = strips[demo["seasonTown"], demo["seasonWinter"]]
    write_json("data/season_index.json", index)
    wall_bytes = write_json("data/wall.json", wall(index, strips))
    if wall_bytes > WALL_MAX_BYTES:
        raise SystemExit(f"wall.json is {wall_bytes} bytes; keep it under {WALL_MAX_BYTES}")
    retro = latest_retro()
    if retro:
        write_json("data/december.json", retro)
    write_json("data/config.json", config(api_url, strip, index, features_on))
    write_json("data/accuracy.json", deps.forecast().accuracy())
    cards = export_cards(strip, with_audio) if with_cards else 0
    clips = sum(1 for _ in (OUT / "audio").rglob("*.mp3")) if (OUT / "audio").exists() else 0
    return (
        f"{len(strips)} strips, wall {wall_bytes} bytes, december {'yes' if retro else 'not yet'}, "
        f"{cards} cards, {clips} clips"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--local", action="store_true", help="in-memory tables, demo farmers seeded, no voice")
    parser.add_argument("--no-cards", action="store_true", help="everything but the demo farmers' cards")
    parser.add_argument(
        "--features",
        default=os.environ.get("FROST_FEATURES", DEFAULT_FEATURES),
        help=f"flags switched on (default {DEFAULT_FEATURES}); areaAdjust follows AREA_ADJUST",
    )
    args = parser.parse_args()
    features_on = {f.strip() for f in args.features.split(",") if f.strip()}
    unknown = features_on - set(FEATURES)
    if unknown:
        raise SystemExit(f"unknown features {sorted(unknown)}; known: {', '.join(FEATURES)}")

    if not args.local:
        if not os.environ.get("API_URL"):
            raise SystemExit("API_URL is not set: `source scripts/env.sh` first, or pass --local")
        print("export:", export(os.environ["API_URL"], features_on, not args.no_cards, with_audio=True))
        return

    from farmers import seed
    from frostkit import local

    with local.start():
        seed.run(per_cell=2)
        print("export:", export(LOCAL_API, features_on, not args.no_cards, with_audio=False))


if __name__ == "__main__":
    main()
