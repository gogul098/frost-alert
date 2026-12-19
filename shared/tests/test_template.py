"""template.yaml and statemachine/ agree with frostkit and with the account's limits."""

import json
from pathlib import Path

import pytest

from frostkit import tables

yaml = pytest.importorskip("yaml")
ROOT = Path(__file__).resolve().parents[2]


class _CfnLoader(yaml.SafeLoader):
    """Reads CloudFormation short-form tags (!Ref, !Sub, ...) as plain values."""


_CfnLoader.add_multi_constructor("!", lambda loader, suffix, node: None)


@pytest.fixture(scope="module")
def resources():
    return yaml.load((ROOT / "template.yaml").read_text(), Loader=_CfnLoader)["Resources"]


def _schema(key_schema):
    return tuple(k["AttributeName"] for k in key_schema)


def test_tables_match_frostkit(resources):
    declared = {
        r["Properties"]["TableName"]: r["Properties"] for r in resources.values() if r["Type"] == "AWS::DynamoDB::Table"
    }
    assert set(declared) == {t.default_name for t in tables.TABLES.values()}
    for spec in tables.TABLES.values():
        props = declared[spec.default_name]
        args = tables.create_table_args(spec)
        assert _schema(props["KeySchema"]) == _schema(args["KeySchema"])
        assert props["BillingMode"] == "PAY_PER_REQUEST"
        indexes = {i["IndexName"]: _schema(i["KeySchema"]) for i in props.get("GlobalSecondaryIndexes", [])}
        assert indexes == {i["IndexName"]: _schema(i["KeySchema"]) for i in args.get("GlobalSecondaryIndexes", [])}


def test_no_reserved_concurrency(resources):
    assert "ReservedConcurrentExecutions" not in (ROOT / "template.yaml").read_text()


def test_every_named_role_starts_with_frost(resources):
    for resource in resources.values():
        if resource["Type"] == "AWS::IAM::Role" and "RoleName" in resource["Properties"]:
            assert resource["Properties"]["RoleName"].startswith("frost-")


def test_pipeline_never_runs_more_than_three_areas_at_once():
    definition = json.loads((ROOT / "statemachine" / "nightly.asl.json").read_text())
    maps = [s for s in definition["States"].values() if s["Type"] == "Map"]
    assert [m["MaxConcurrency"] for m in maps] == [3]


def test_the_app_role_cannot_call_bedrock(resources):
    """Wording is pregenerated from the laptop; the Lambdas only read it (advisory.wording fails closed)."""
    statements = resources["FrostAppRole"]["Properties"]["Policies"][0]["PolicyDocument"]["Statement"]
    actions = [a for s in statements for a in ([s["Action"]] if isinstance(s["Action"], str) else s["Action"])]
    assert actions and not [a for a in actions if a.startswith("bedrock:")]


def test_a_throttled_step_waits_up_to_about_ten_tries_but_other_errors_keep_their_retries():
    definition = json.loads((ROOT / "statemachine" / "nightly.asl.json").read_text())
    tasks = [s for s in definition["States"].values() if s["Type"] == "Task" and "Retry" in s]
    for state in definition["States"].values():
        if state["Type"] == "Map":
            tasks += [s for s in state["ItemProcessor"]["States"].values() if s["Type"] == "Task"]
    throttled = [r for t in tasks for r in t["Retry"] if r["ErrorEquals"] == ["Lambda.TooManyRequestsException"]]
    assert len(throttled) == 5  # LoadAreas, CloseLastNight, ScoreArea, PickAction, VoiceNote
    for retry in throttled:
        assert retry["MaxAttempts"] == 10 and retry["MaxDelaySeconds"] == 60 and retry["JitterStrategy"] == "FULL"
        assert retry["IntervalSeconds"] == 2  # a healthy run, never throttled, is no slower
    in_map = next(s for s in definition["States"].values() if s["Type"] == "Map")["ItemProcessor"]["States"]
    assert all(s["Catch"][0]["Next"] == "AreaFailed" for s in in_map.values() if s["Type"] == "Task")


class _TaggedLoader(yaml.SafeLoader):
    """Keeps CloudFormation short-form tags as {"!Tag": value}, to read conditions."""


def _tagged(loader, suffix, node):
    if isinstance(node, yaml.SequenceNode):
        value = loader.construct_sequence(node, deep=True)
    elif isinstance(node, yaml.MappingNode):
        value = loader.construct_mapping(node, deep=True)
    else:
        value = loader.construct_scalar(node)
    return {"!" + suffix: value}


_TaggedLoader.add_multi_constructor("!", _tagged)


def _site_headers(resources) -> dict:
    rules = yaml.safe_load(resources["AmplifyApp"]["Properties"]["CustomHeaders"])["customHeaders"]
    assert [rule["pattern"] for rule in rules] == ["**"], "one rule for every file the site serves"
    return {header["key"]: header["value"] for header in rules[0]["headers"]}


def test_the_site_sends_its_security_headers(resources):
    headers = _site_headers(resources)
    assert headers["X-Content-Type-Options"] == "nosniff" and headers["X-Frame-Options"] == "DENY"
    assert headers["Strict-Transport-Security"].startswith("max-age=31536000")
    assert headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "camera=()" in headers["Permissions-Policy"] and "microphone=()" in headers["Permissions-Policy"]
    csp = dict(
        (part.split()[0], part.split()[1:]) for part in headers["Content-Security-Policy"].split(";") if part.strip()
    )
    assert csp["default-src"] == ["'self'"] and csp["script-src"] == ["'self'"], "only the site's own scripts run"
    assert csp["frame-ancestors"] == ["'none'"] and csp["object-src"] == ["'none'"] and csp["base-uri"] == ["'self'"]
    for directive, sources in csp.items():
        assert "*" not in sources and "'unsafe-eval'" not in sources, f"{directive} is open"
        assert all(s.startswith(("'", "https://", "data:", "blob:")) for s in sources), f"{directive} allows http"
    assert "https://*.execute-api.ap-southeast-2.amazonaws.com" in csp["connect-src"], "the app must reach its API"


def test_the_api_answers_only_the_site_unless_local_development_is_switched_on():
    template = yaml.load((ROOT / "template.yaml").read_text(), Loader=_TaggedLoader)
    assert template["Parameters"]["LocalDevOrigins"]["Default"] == "off"
    assert template["Conditions"]["LocalDev"] == {"!Equals": [{"!Ref": "LocalDevOrigins"}, "on"]}
    # A list with one !If per local address. An !If around the whole list does not deploy: SAM makes it the
    # CORS block itself and API Gateway refuses the import.
    origins = template["Resources"]["HttpApi"]["Properties"]["CorsConfiguration"]["AllowOrigins"]
    assert isinstance(origins, list), "one !If per address, never one around the list"
    always = [o for o in origins if "!If" not in o]
    assert always == [{"!Sub": "https://main.${AmplifyApp.DefaultDomain}"}], "by default only the Amplify site"
    switched = [o["!If"] for o in origins if "!If" in o]
    assert switched, "the local addresses are behind the switch"
    for condition, when_on, when_off in switched:
        assert condition == "LocalDev" and when_on.startswith("http://localhost:")
        assert when_off == {"!Ref": "AWS::NoValue"}, "switched off, the address is not in the list at all"
