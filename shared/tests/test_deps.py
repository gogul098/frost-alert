import pytest

from frostkit import contracts, deps


def test_fakes_follow_frost_fakes(monkeypatch):
    monkeypatch.setenv("FROST_FAKES", "farmers, forecast")
    assert type(deps.farmers()).__name__ == "FakeFarmers"
    assert type(deps.forecast()).__name__ == "FakeForecast"


def test_unknown_fake_name_is_an_error(monkeypatch):
    monkeypatch.setenv("FROST_FAKES", "farmer")
    with pytest.raises(ValueError, match="farmer"):
        deps.farmers()


def test_missing_package_says_how_to_fake_it(monkeypatch):
    monkeypatch.delenv("FROST_FAKES", raising=False)
    monkeypatch.setattr("importlib.import_module", _raise_not_found)
    with pytest.raises(ModuleNotFoundError, match="FROST_FAKES=advisory"):
        deps.advisory()


def _raise_not_found(name):
    raise ModuleNotFoundError(f"No module named '{name}'", name=name.split(".")[0])


def test_fakes_echo_their_arguments_in_contract_shapes(monkeypatch):
    monkeypatch.setenv("FROST_FAKES", "farmers,forecast,advisory")
    farmer = deps.farmers().create_farmer({"village": "Hisar", "lat": 29.15, "lon": 75.72, "crop": "mustard"})
    assert farmer.keys() == contracts.load("farmers.create.response").keys()
    assert (farmer["cellId"], farmer["crop"]) == ("29.00_75.50", "mustard")
    risk = deps.forecast().get_risk("29.00_75.50", "2023-01-16")
    assert (risk["cellId"], risk["date"]) == ("29.00_75.50", "2023-01-16")
    alert = deps.advisory().make_alert(risk, farmer, run_id="r_1")
    assert (alert["farmerId"], alert["cellId"], alert["runId"], alert["crop"]) == (
        farmer["farmerId"],
        "29.00_75.50",
        "r_1",
        "mustard",
    )
    assert "_note" not in alert


def test_contracts_load_returns_a_fresh_copy():
    first = contracts.load("risk.response")
    first["cellId"] = "changed"
    assert contracts.load("risk.response")["cellId"] != "changed"
    assert contracts.demo()["heroDate"]


def test_fake_forecast_knows_the_sample_archive(monkeypatch):
    monkeypatch.setenv("FROST_FAKES", "forecast")
    forecast = deps.forecast()
    season_date = contracts.load("season.response")["nights"][0]["date"]
    assert forecast.is_archived(contracts.demo()["heroDate"]) and forecast.is_archived(season_date)
    assert not forecast.is_archived("2026-12-18")
