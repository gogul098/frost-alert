"""The end-to-end checks of BUILD_PLAN 5.3. Run through scripts/e2e.sh local|aws; stops at the first failure.

e2e.py aws [--upto 8]       API_URL and WEB_URL from scripts/env.sh
e2e.py local [--upto 9]     API_URL of `python -m frostapi.local`; static files read from web/app/public

The check signs up its own farmer with `"e2e": true`, and the server gives it an `f_e2e_` ID: its reports are
never shown or counted, and on AWS everything it wrote (farmer, reports, alerts) is deleted when it ends, pass or
fail. A run killed before that is swept by scripts/demo_reset.sh. The replay run it starts is the ordinary replay cache.
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from datetime import time as clock_time

import _repo

import emos
from forecast import sources
from frostkit import aws, clock, contracts, ids

PUBLIC = _repo.ROOT / "web" / "app" / "public"
RUN_TIMEOUT_SEC = 240
POLL_SEC = 3
MIN_AUDIO_BYTES = 5_000
SCHEDULES = ("frost-nightly-1630-ist", "frost-close-night-0730-ist", "frost-truth-0930-ist", "frost-truth-1100-ist")
MAX_CONCURRENT = 4  # 3 pipeline areas + the API answering this script's polls
# Three times the API's 5 a second. Not all at once: API Gateway's throttle is approximate, and 30 requests
# in the same instant on cold Lambdas can pass ~20 and meet the account's 10-execution limit (a 503).
BURST, BURST_PER_SEC = 30, 15


TONIGHT_STATUSES = ("ready", "pending", "no_run", "failed")
FAILED_AFTER_MIN = 17 * 60 + 30  # 17:30 IST
TRUTH_DUE_HOUR = 11  # the second truth fetch


def truth_due(night: str) -> bool:
    """The morning after `night` has passed 11:00 IST, so the station reading should be on its Risk."""
    morning = clock.parse_date(clock.add_days(night, 1))
    return clock.now() >= datetime.combine(morning, clock_time(TRUTH_DUE_HOUR), clock.IST)


def runs_for_tonight(target: "Target") -> str | None:
    status, run = target.api("GET", f"/v1/runs?date={clock.night_date()}")
    return run.get("status") if status == 200 else None


class CheckFailed(Exception):
    pass


def expect(condition: object, message: str) -> None:
    if not condition:
        raise CheckFailed(message)


def close(a: float, b: float, tol: float = 0.01) -> bool:
    return abs(float(a) - float(b)) <= tol


def fetch(url: str, method: str = "GET", body: dict | None = None) -> tuple[int, dict, bytes]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"content-type": "application/json"})
    try:
        # The API_URL/WEB_URL under test, so bandit B310 (file:// or custom schemes) does not apply.
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310  # nosec B310
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urllib.error.HTTPError as err:
        return err.code, {k.lower(): v for k, v in err.headers.items()}, err.read()


class Target:
    """The API, and the web host (aws) or web/app/public (local) for static files."""

    def __init__(self, api_url: str, web_url: str | None) -> None:
        self.api_url = api_url.rstrip("/")
        self.web_url = web_url.rstrip("/") if web_url else None

    def api(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
        status, _, raw = fetch(self.api_url + path, method, body)
        return status, json.loads(raw or b"{}")

    def static(self, path: str) -> tuple[int, str, bytes]:
        if self.web_url:
            status, headers, raw = fetch(self.web_url + path)
            return status, headers.get("content-type", ""), raw
        file = PUBLIC / path.lstrip("/")
        return (200, "", file.read_bytes()) if file.is_file() else (404, "", b"")


class Checks:
    def __init__(self, on_aws: bool, target: Target) -> None:
        self.on_aws, self.target = on_aws, target
        self.demo = contracts.demo()
        self.hero = self.demo["heroDate"]
        self.season = f"{self.demo['seasonTown']}_{self.demo['seasonWinter']}"
        self.farmer_id = ids.e2e_farmer_id()
        self.state: dict = {}

    def static_files(self) -> str:
        if self.on_aws:
            status, _, _ = self.target.static("/")
            expect(status == 200, f"web link answered {status}")
        status, _, raw = self.target.static("/data/config.json")
        expect(status == 200, "no /data/config.json")
        config = json.loads(raw)
        expect(config["season"]["town"] == self.demo["seasonTown"], "config season town differs from demo.json")
        expect(self.hero in config["demo"]["replayDates"] and config["towns"], "config lacks replay dates or towns")
        status, _, raw = self.target.static(f"/data/season/{self.season}.json")
        expect(status == 200, f"no /data/season/{self.season}.json")
        strip = json.loads(raw)
        outcomes = Counter(n["outcome"] for n in strip["nights"])
        summary = strip["summary"]["amberOrRed"]
        expect(len(strip["nights"]) >= 60, f"only {len(strip['nights'])} nights in the strip")
        expect(
            (outcomes["hit"], outcomes["miss"], outcomes["falseAlarm"])
            == (summary["hits"], summary["misses"], summary["falseAlarms"]),
            f"strip outcomes {dict(outcomes)} disagree with its summary {summary}",
        )
        self.state["strip"] = strip
        status, _, raw = self.target.static("/data/wall.json")
        expect(status == 200, "no /data/wall.json")
        wall = json.loads(raw)
        codes = "".join(row["codes"] for row in wall["strips"])
        expect(len(codes) - codes.count("-") == wall["totals"]["nights"], "wall evenings differ from totals.nights")
        expect(codes.count("G") == wall["totals"]["missed"], "wall misses differ from totals.missed")
        status, _, _ = self.target.static("/data/december.json")
        expect(status == 200, "no /data/december.json (export it once model/retro/ exists)")
        status, _, raw = self.target.static(f"/data/cards/{self.season}/potato/{self.hero}.json")
        expect(status == 200, f"no hero card for {self.hero}")
        alert = json.loads(raw)["alert"]
        expect(alert["numbersChecked"] is True, "hero card text not checked")
        if self.on_aws:
            expect(alert["audioUrl"], "hero card has no audio")
            status, ctype, audio = self.target.static(alert["audioUrl"])
            expect(status == 200 and "audio/mpeg" in ctype and len(audio) > MIN_AUDIO_BYTES, "hero clip not served")
        return f"strip {len(strip['nights'])} nights {dict(outcomes)}; wall {len(wall['strips'])} strips"

    def ping(self) -> str:
        status, body = self.target.api("GET", "/v1/ping")
        expect(status == 200 and body.get("ok") is True, f"ping {status} {body}")
        return f"version {body.get('version')}"

    def signup(self) -> str:
        strip = self.state["strip"]
        request = {
            "e2e": True,
            "farmerId": self.farmer_id,  # only an API deployed before the server made e2e IDs reads this
            "name": "E2E check",
            "village": strip["name"],
            "lat": strip["lat"],
            "lon": strip["lon"],
            "crop": "potato",
            "sowingDate": "2026-11-05",
            "lowLying": True,
            "language": "hi",
        }
        status, farmer = self.target.api("POST", "/v1/signup", request)
        expect(status == 201, f"signup {status} {farmer}")
        expect(ids.is_e2e_farmer(farmer["farmerId"]), f"signup gave {farmer['farmerId']}, not an f_e2e_ ID")
        self.farmer_id = farmer["farmerId"]
        expect(farmer["cellId"] == emos.cell_id(strip["lat"], strip["lon"]), f"cellId {farmer['cellId']}")
        expect(farmer["inReplayArea"] is True, "inReplayArea is not true")
        self.state["farmer"] = farmer
        return f"{farmer['farmerId']} in {farmer['cellId']}"

    def replay(self) -> str:
        status, body = self.target.api("POST", "/v1/replay", {"date": self.hero})
        if status == 429:
            time.sleep(body["error"].get("retryAfterSec", 60) + 1)
            status, body = self.target.api("POST", "/v1/replay", {"date": self.hero})
        expect(status == 202, f"replay {status} {body}")
        run_id, started = body["runId"], time.time()
        run = body
        while run["status"] == "RUNNING" and time.time() - started < RUN_TIMEOUT_SEC:
            time.sleep(POLL_SEC)
            status, run = self.target.api("GET", f"/v1/runs?date={self.hero}&runId={run_id}")
            expect(status == 200, f"runs {status} {run}")
        expect(run["status"] == "DONE", f"run {run_id} is {run['status']} after {time.time() - started:.0f} s")
        expect(run["cellsDone"] == run["cellsTotal"], f"cellsDone {run['cellsDone']} of {run['cellsTotal']}")
        self.state.update(run=run, run_window=(started, time.time()))
        return f"{run_id}: {run['cellsTotal']} areas in {time.time() - started:.0f} s"

    def risk(self) -> str:
        farmer, run = self.state["farmer"], self.state["run"]
        query = f"farmerId={farmer['farmerId']}&date={self.hero}&runId={run['runId']}"
        status, card = self.target.api("GET", f"/v1/tonight?{query}")
        expect(status == 200, f"tonight {status} {card}")
        archived = sources.archive(farmer["cellId"], self.hero)
        expect(archived, f"no archived forecast for {farmer['cellId']} on {self.hero}")
        expected = emos.predict(archived["features"], archived["coefficients"])
        why = card["alert"]["why"]
        expect(
            close(why["tminC"], expected["tminC"]) and close(why["sdC"], expected["sdC"]), f"why {why} vs {expected}"
        )
        chance = emos.normal_cdf((why["thresholdC"] - expected["tminC"]) / expected["sdC"])
        expect(close(card["alert"]["frostProb"], chance), f"frostProb {card['alert']['frostProb']} vs {chance:.4f}")
        square = next(n for n in self.state["strip"]["nights"] if n["date"] == self.hero)
        expect(expected["band"] == square["band"], f"4 C band {expected['band']} vs strip square {square['band']}")
        self.state["card"] = card
        return f"{expected['frostProb']:.3f} ({expected['band']}) at 4 C, {chance:.3f} at {why['thresholdC']} C"

    def alert(self) -> str:
        card = self.state["card"]
        alert = card["alert"]
        expect(card["status"] == "ready", f"card status {card['status']}")
        expect(
            alert["why"]["lowLyingApplied"] is True and alert["why"]["thresholdC"] == 5.0, "low-lying rule not applied"
        )
        expect(alert["band"] == emos.band_for(alert["frostProb"]), f"band {alert['band']} for {alert['frostProb']}")
        expect(alert["text"]["hi"].strip() and alert["numbersChecked"] is True, "Hindi text empty or not checked")
        expect(card["truth"] is not None, "no station truth on the card")
        return f"{alert['band']} {alert['chancePct']}% {alert['actionCode']}"

    def audio(self) -> str:
        if not self.on_aws:
            return "skipped locally (VOICE_MODE=off)"
        url = self.state["card"]["alert"]["audioUrl"]
        expect(url, "no audioUrl on the card")
        status, headers, raw = fetch(url)
        expect(status == 200 and "audio/mpeg" in headers.get("content-type", ""), f"clip {status} {headers}")
        expect(len(raw) > MIN_AUDIO_BYTES, f"clip only {len(raw)} bytes")
        return f"{len(raw)} bytes (a person must listen)"

    def any_square(self) -> str:
        other = next(n["date"] for n in reversed(self.state["strip"]["nights"]) if n["date"] != self.hero)
        status, card = self.target.api("GET", f"/v1/tonight?farmerId={self.state['farmer']['farmerId']}&date={other}")
        expect(status == 200 and card.get("status") == "ready", f"tonight {other}: {status} {card.get('status')}")
        return f"{other} {card['alert']['band']}"

    def morning_tap(self) -> str:
        farmer = self.state["farmer"]
        tapped = (clock.now() - timedelta(seconds=60)).isoformat(timespec="seconds")  # clock skew margin
        report = {"farmerId": farmer["farmerId"], "date": self.hero, "frostSeen": "yes"}
        status, body = self.target.api("POST", "/v1/frost-report", report)
        expect(status == 201, f"frost-report {status} {body}")
        expect(body.get("source") == "visitor", f"a stranger's report must be source visitor, got {body.get('source')}")
        status, card = self.target.api("GET", f"/v1/tonight?farmerId={farmer['farmerId']}&date={self.hero}")
        expect(status == 200 and card["report"]["frostSeen"] == "yes", f"card report {card.get('report')}")
        status, live = self.target.api("GET", "/v1/live")
        expect(status == 200 and "recentReports" in live, f"live {status}")
        mine = [
            r
            for r in live["recentReports"]
            if (r["date"], r["cellId"]) == (self.hero, farmer["cellId"]) and r["reportedAt"] >= tapped[:19]
        ]
        expect(not mine, f"the check's own report is listed publicly: {mine}")
        self.state["live"] = live
        return f"source {body['source']}, on its card, not in the public list ({len(live['recentReports'])} rows)"

    def live_nights(self) -> str:
        notes = [self._tonight_status()]
        live = self.state["live"]
        if not live.get("lastRun"):
            return "; ".join([*notes, "no scheduled run yet"])
        last_run = live["lastRun"]
        night = next((n for n in live["liveNights"] if n["date"] == last_run["date"]), None)
        expect(night, f"lastRun {last_run['date']} missing from liveNights")  # listed as soon as its run exists
        if last_run["status"] == "DONE":
            expect(night.get("issuedAt") == last_run["finishedAt"], f"issuedAt {night.get('issuedAt')} vs lastRun")
        if last_run["date"] > clock.night_date():  # a run for today before 12:00 IST: the card can be asked for
            query = f"farmerId={self.state['farmer']['farmerId']}&date={last_run['date']}"
            status, card = self.target.api("GET", f"/v1/tonight?{query}")
            expect(status == 200 and card["date"] == last_run["date"], f"tonight for {last_run['date']}: {status}")
            notes.append(f"today's run listed before 12:00 IST, card {card['status']}")
        checked = [n for n in live["liveNights"] if truth_due(n["date"])]
        for night in checked:
            sources = {row.get("observedSource") for row in night["rows"]}
            expect(sources - {None}, f"night {night['date']}: no row has a station reading after 11:00 IST")
        notes.append(f"{len(live['liveNights'])} live nights, {len(checked)} with readings due and present")
        return "; ".join(notes)

    def _tonight_status(self) -> str:
        """Tonight's card is `failed` once 17:30 IST passes with no finished live run (contract C10)."""
        status, card = self.target.api("GET", f"/v1/tonight?farmerId={self.state['farmer']['farmerId']}")
        expect(status == 200 and card.get("status") in TONIGHT_STATUSES, f"tonight {status} {card.get('status')}")
        now = clock.now()
        live_run = runs_for_tonight(self.target)
        if now.hour * 60 + now.minute >= FAILED_AFTER_MIN and live_run not in ("DONE", "RUNNING"):
            expect(card["status"] == "failed", f"after 17:30 with live run {live_run}, tonight is {card['status']}")
        return f"tonight {card['status']}"

    def aws_only(self) -> str:
        if not self.on_aws:
            return "skipped locally"
        execution = aws.client("stepfunctions").describe_execution(executionArn=self.state["run"]["executionArn"])
        expect(execution["status"] == "SUCCEEDED", f"execution {execution['status']}")
        peak = peak_concurrency(*self.state["run_window"])
        expect(peak <= MAX_CONCURRENT, f"{peak} concurrent executions (at most {MAX_CONCURRENT} expected)")
        armed = schedules_armed()
        for name in SCHEDULES:
            state = aws.client("scheduler").get_schedule(Name=name)["State"]
            expect(
                state == ("ENABLED" if armed else "DISABLED"), f"schedule {name} is {state}, stack says armed={armed}"
            )
        codes = burst(self.target.api_url + "/v1/ping")
        expect(codes[429] and not any(code >= 500 for code in codes), f"burst of {BURST} got {dict(codes)}")
        schedules = "4 schedules enabled" if armed else "4 schedules DISABLED (not armed yet: scripts/schedules.sh on)"
        return f"peak concurrency {peak}, {schedules}, burst {dict(codes)}"

    def all(self) -> list[tuple[str, Callable[[], str]]]:
        return [
            ("static files", self.static_files),
            ("ping", self.ping),
            ("sign-up", self.signup),
            ("replay run", self.replay),
            ("risk", self.risk),
            ("alert", self.alert),
            ("Hindi audio", self.audio),
            ("any square", self.any_square),
            ("morning tap", self.morning_tap),
            ("live nights", self.live_nights),
            ("AWS only", self.aws_only),
        ]


def burst(url: str) -> Counter:
    """BURST requests, BURST_PER_SEC a second, each on its own thread -> status code counts."""

    def one(i: int) -> int:
        time.sleep(i / BURST_PER_SEC)
        return fetch(url)[0]

    with ThreadPoolExecutor(max_workers=BURST) as pool:
        return Counter(pool.map(one, range(BURST)))


def schedules_armed() -> bool:
    """The stack's SchedulesEnabled parameter: what the four schedules' state must match."""
    stack = aws.client("cloudformation").describe_stacks(StackName="frost-alert")["Stacks"][0]
    params = {p["ParameterKey"]: p["ParameterValue"] for p in stack["Parameters"]}
    return params.get("SchedulesEnabled") == "true"


def peak_concurrency(start: float, end: float) -> int:
    """Account-wide Lambda ConcurrentExecutions (1-minute maximum) from the minute the run started. Not
    earlier: a previous e2e run's burst of 30 may have filled the minute before."""
    time.sleep(60)  # the metric lands about a minute late
    points = aws.client("cloudwatch").get_metric_statistics(
        Namespace="AWS/Lambda",
        MetricName="ConcurrentExecutions",
        StartTime=datetime.fromtimestamp(start - start % 60, UTC),
        EndTime=datetime.fromtimestamp(end, UTC) + timedelta(minutes=1),
        Period=60,
        Statistics=["Maximum"],
    )["Datapoints"]
    return int(max((p["Maximum"] for p in points), default=0))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", choices=["local", "aws"])
    parser.add_argument("--upto", type=int, default=11, help="stop after this check (e.g. 8 at Gate B)")
    args = parser.parse_args()
    if not os.environ.get("API_URL"):
        raise SystemExit("API_URL is not set")
    on_aws = args.target == "aws"
    checks = Checks(on_aws, Target(os.environ["API_URL"], os.environ.get("WEB_URL") if on_aws else None))
    try:
        for number, (title, check) in enumerate(checks.all()[: args.upto], start=1):
            try:
                detail = check()
            except (CheckFailed, KeyError, TypeError, StopIteration, json.JSONDecodeError) as exc:
                print(f"FAIL {number:>2} {title}: {type(exc).__name__}: {exc}")
                sys.exit(1)
            print(f"ok   {number:>2} {title}: {detail}")
    finally:
        clean_up(checks.farmer_id, on_aws)


def clean_up(farmer_id: str, on_aws: bool) -> None:
    """Delete what the check wrote (its farmer, reports and alerts); the local API is in memory."""
    if not on_aws:
        return
    import demo_reset  # scripts/: the same sweep, limited to this run's farmer

    removed = demo_reset.remove_e2e(only=[farmer_id])
    print(f"clean-up {farmer_id}: " + ", ".join(f"{n} {name}" for name, n in removed.items()))


if __name__ == "__main__":
    main()
