"""Stand-ins for `farmers.api`, `forecast.api` and `advisory.api` that answer from contracts/ samples.

Selected by `FROST_FAKES` through `frostkit.deps`. Each keeps the real signature (BUILD_PLAN 3.5) and
echoes its arguments into the sample where a caller would notice (ids, dates, areas).
"""

from __future__ import annotations

import json

from frostkit import clock, ids, paths
from frostkit.contracts import demo, load


def _cell_id(lat: float, lon: float) -> str:
    import emos  # the only place cell ids are computed; imported late so frostkit stays importable alone

    return emos.cell_id(lat, lon)


class FakeFarmers:
    def create_farmer(self, data: dict) -> dict:
        farmer = load("farmers.create.response")
        farmer.update({k: v for k, v in data.items() if k in farmer})
        farmer["farmerId"] = data.get("farmerId") or ids.farmer_id()
        if "lat" in data and "lon" in data:
            farmer["cellId"] = _cell_id(data["lat"], data["lon"])
        farmer["createdAt"] = clock.iso()
        return farmer

    def get_farmer(self, farmer_id: str, on_date: str | None = None) -> dict | None:
        return {**load("farmers.create.response"), "farmerId": farmer_id}

    def list_by_cell(
        self, cell_id: str, on_date: str | None = None, limit: int = 500, start: str | None = None
    ) -> dict:
        page = load("farmers.by-cell.response")
        page["cellId"] = cell_id
        page["farmers"] = [{**f, "cellId": cell_id} for f in page["farmers"][:limit]]
        return page

    def list_cells(self) -> dict:
        return load("cells.response")

    def stage_for(self, crop: str, sowing_date: str, on_date: str) -> str:
        return load("farmers.create.response")["stage"]


class FakeForecast:
    def get_risk(self, cell_id: str, date: str) -> dict | None:
        return {**load("risk.response"), "cellId": cell_id, "date": date}

    def risk_for_date(self, date: str) -> list[dict]:
        return [self.get_risk(c["cellId"], date) for c in load("cells.response")["cells"]]

    def score_now(self, cell_id: str, date: str) -> dict | None:
        return {**self.get_risk(cell_id, date), "runId": None}

    def archive_dates(self) -> dict:
        season = load("season.response")
        return {
            "replayDates": demo()["replayDates"],
            "seasonTowns": season["availableTowns"],
            "seasonDates": [n["date"] for n in season["nights"]],
        }

    def is_archived(self, date: str) -> bool:
        dates = self.archive_dates()
        return date in dates["replayDates"] or date in dates["seasonDates"]

    def towns(self) -> list[dict]:
        return [{**t, "cellId": _cell_id(t["lat"], t["lon"])} for t in load("config.response")["towns"]]

    def save_report(self, report: dict) -> dict:
        sample = load("frost-report.response")
        area = {**sample["area"], "cellId": report.get("cellId", sample["area"]["cellId"])}
        report_id = ids.report_id(area["cellId"], report["date"], report["farmerId"])
        return {"reportId": report_id, "area": area}

    def report_status(self, cell_id: str, date: str, farmer_id: str) -> dict:
        area = {**load("frost-report.response")["area"], "cellId": cell_id}
        return {"frostSeen": None, "area": area}

    def reports_for_date(self, date: str) -> dict:
        return {**load("reports.by-date.response"), "date": date}

    def recent_reports(self, limit: int = 50) -> list[dict]:
        return load("live.response")["recentReports"][:limit]

    def truth(self, cell_id: str, date: str) -> dict | None:
        return load("tonight.response")["truth"]

    def season(self, town: str, winter: str) -> dict:
        return {**load("season.response"), "town": town, "winter": winter}

    def accuracy(self) -> dict:
        path = paths.model_dir() / "accuracy.json"
        return json.loads(path.read_text()) if path.exists() else {}

    def live_nights(self, since: str) -> list[dict]:
        return load("live.response")["liveNights"]


class FakeAdvisory:
    def get_alert(self, farmer_id: str, date: str) -> dict | None:
        return {**load("alerts.response"), "farmerId": farmer_id, "date": date}

    def make_alert(self, risk: dict, farmer: dict, run_id: str | None = None) -> dict:
        alert = load("alerts.response")
        alert.update(
            farmerId=farmer["farmerId"],
            date=risk["date"],
            cellId=risk["cellId"],
            runId=run_id,
            crop=farmer.get("crop", alert["crop"]),
            stage=farmer.get("stage", alert["stage"]),
            lowLying=farmer.get("lowLying", alert["lowLying"]),
        )
        return alert

    def get_advice(self, crop: str, stage: str, band: str, rain_or_cloudy: bool) -> dict:
        alert = load("alerts.response")
        return {k: alert[k] for k in ("actionCode", "doBy", "text", "source")}

    def pregenerate(self, use_bedrock: bool) -> dict:
        return {"rows": 0, "stored": 0, "failedCheck": 0, "errors": 0}


FAKES = {"farmers": FakeFarmers(), "forecast": FakeForecast(), "advisory": FakeAdvisory()}
