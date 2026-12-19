"""The model benchmark's results file (services/forecast/training/experiments/results.json).

Checks that it exists, that every candidate named in the pre-registered protocol
(services/forecast/RESEARCH.md) is listed, and that the recorded decision follows from the recorded
numbers by the written rule. The rule is re-implemented here on purpose, independently of
experiments/decide.py. Standard library only.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

FORECAST = Path(__file__).resolve().parents[1]
RESULTS = FORECAST / "training" / "experiments" / "results.json"
PROTOCOL_IDS = {"emos-v1", "rule-5C", "climatology", "C0", "C1", "C2", "C3", "C4-platt", "C4-isotonic", "C5",
                "C5-platt", "C6", "BMA", "neural-distributional", "QRF", "analog", "station-partial-pooling"}
RULE_CANDIDATES = ["C1", "C2", "C3", "C4-platt", "C4-isotonic", "C5", "C5-platt", "C6"]


@pytest.fixture(scope="module")
def res():
    assert RESULTS.exists(), "run experiments/run_benchmark.py"
    return json.loads(RESULTS.read_text())


def _s(res, model, design, subset):
    hits = [r for r in res["records"] if r["model"] == model and r["design"] == design]
    assert len(hits) == 1, (model, design)
    return hits[0]["subsets"][subset]


def test_every_protocol_candidate_is_listed(res):
    ids = {c["id"] for c in res["candidates"]}
    assert PROTOCOL_IDS <= ids
    for c in res["candidates"]:
        assert c["status"] in ("run", "not run")
        if c["status"] == "not run":
            assert c.get("reason")


def test_every_run_model_has_every_design_and_subset(res):
    run = [c["id"] for c in res["candidates"] if c["status"] == "run"]
    for m in run:
        for d in ("LOSO", "LOWO", "LOSAW"):
            for sub in ("all", "source"):
                s = _s(res, m, d, sub)
                assert s["nights"] > 0 and s["brierSkill"] is not None


def test_baseline_was_reproduced(res):
    assert res["baselineReproduction"]["ok"] is True
    s = _s(res, "emos-v1", "LOSAW", "source")
    assert s["caughtAtEqualAlerts"] == {"candidate": 51, "emos": 51, "rule": 49}
    assert s["equalAlertCount"] == 117
    assert _s(res, "emos-v1", "LOSAW", "all")["caughtAt15"] == 145


def _passes(res, m) -> tuple[bool, list[str]]:
    s, e = _s(res, m, "LOSAW", "source"), _s(res, "emos-v1", "LOSAW", "source")
    failed = []
    gain = s["brierSkill"] - e["brierSkill"]
    if not gain >= 0.03:
        failed.append("1")
    b = s["bootstrap"]
    if not (b["stationWinter"]["gain"]["lower1pct"] > 0 and b["date"]["gain"]["lower1pct"] > 0):
        failed.append("2")
    c = s["caughtAtEqualAlerts"]
    if not c["candidate"] >= max(c["emos"], c["rule"]) + 3:
        failed.append("3")
    top = "bin50plus" if s["reliability"]["bin50plus"]["nights"] >= 15 else "bin30plus"
    for bin_ in ("bin15to50", top):
        sc, se = s["reliability"][bin_], e["reliability"][bin_]
        if sc["nights"] == 0 or abs(sc["said"] - sc["happened"]) > abs(se["said"] - se["happened"]) + 0.03:
            failed.append("4")
            break
    lo = _s(res, m, "LOSO", "source")["brierSkill"] - _s(res, "emos-v1", "LOSO", "source")["brierSkill"]
    lw = _s(res, m, "LOWO", "source")["brierSkill"] - _s(res, "emos-v1", "LOWO", "source")["brierSkill"]
    wall = _s(res, m, "LOSAW", "all")["caughtAt15"] >= _s(res, "emos-v1", "LOSAW", "all")["caughtAt15"]
    if not (lo >= -1e-12 and lw >= -1e-12 and wall):
        failed.append("5")
    if not failed:
        c6 = res["decision"]["candidates"][m]["conditions"]["6"]
        if not c6.get("pass"):
            failed.append("6")
    return not failed, failed


def test_decision_follows_from_the_numbers(res):
    run = {c["id"] for c in res["candidates"] if c["status"] == "run"}
    passing = []
    for m in RULE_CANDIDATES:
        if m not in run:
            assert res["decision"]["candidates"][m]["status"] == "not run"
            continue
        ok, failed = _passes(res, m)
        rec = res["decision"]["candidates"][m]
        assert rec["passesAll"] is ok, m
        assert sorted(rec["failed"]) == sorted(failed), (m, rec["failed"], failed)
        if ok:
            passing.append(m)
    assert sorted(res["decision"]["passing"]) == sorted(passing)
    if not passing:
        assert res["decision"]["chosen"] == "emos-v1"
    else:
        gain = {m: _s(res, m, "LOSAW", "source")["gainVsEmos"] for m in passing}
        best = sorted(passing, key=lambda m: (res["parameters"][m], -gain[m]))[0]
        assert res["decision"]["chosen"] == best


def test_recorded_gains_match_recorded_skills(res):
    for r in res["records"]:
        for sub, s in r["subsets"].items():
            e = _s(res, "emos-v1", r["design"], sub)
            assert abs(s["gainVsEmos"] - (s["brierSkill"] - e["brierSkill"])) < 1e-12
