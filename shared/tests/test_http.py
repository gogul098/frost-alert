import base64
import json

import pytest

from frostkit import http
from frostkit.errors import ApiError, RateLimited


def event(method="GET", path="/v1/ping", query=None, body=None, b64=False):
    raw = base64.b64encode(body.encode()).decode() if (body is not None and b64) else body
    return {
        "rawPath": path,
        "requestContext": {"http": {"method": method, "path": path}},
        "queryStringParameters": query,
        "headers": {"Content-Type": "application/json"},
        "body": raw,
        "isBase64Encoded": b64,
    }


def test_parse_reads_method_path_query_and_headers():
    req = http.parse(event(query={"farmerId": "f_1", "date": ""}))
    assert (req.method, req.path, req.arg("farmerId"), req.arg("date", "none")) == ("GET", "/v1/ping", "f_1", "none")
    assert req.headers["content-type"] == "application/json"


@pytest.mark.parametrize("b64", [False, True])
def test_json_body_plain_or_base64(b64):
    assert http.parse(event("POST", body='{"date": "2023-01-16"}', b64=b64)).json() == {"date": "2023-01-16"}


@pytest.mark.parametrize(
    "body",
    ["", "not json", "[1, 2]", "[" * 15_000, '{"lat": ' + "9" * 5000 + "}"],
    ids=["empty", "not json", "not an object", "nested too deep", "5000-digit number"],
)
def test_bad_json_is_a_400(body):
    with pytest.raises(ApiError) as caught:
        http.parse(event("POST", body=body)).json()
    assert caught.value.status == 400


def test_parse_keeps_the_callers_address():
    raw = event()
    raw["requestContext"]["http"]["sourceIp"] = "203.0.113.7"
    assert http.parse(raw).source_ip == "203.0.113.7"
    assert http.parse(event()).source_ip == ""


def test_large_body_is_refused():
    with pytest.raises(ApiError) as caught:
        http.parse(event("POST", body="x" * 20_001))
    assert caught.value.status == 413


def test_require_names_the_missing_parameter():
    with pytest.raises(ApiError, match="farmerId"):
        http.parse(event()).require("farmerId")


def test_reply_cache_headers():
    assert http.reply(200, {}, max_age=300)["headers"]["cache-control"] == "public, max-age=300"
    assert http.reply(200, {})["headers"]["cache-control"] == "no-store"


def test_reply_keeps_hindi_readable():
    assert "पाला" in http.reply(200, {"hi": "पाला"})["body"]


def test_respond_turns_errors_into_replies(capsys):
    def route(req):
        if req.path == "/v1/missing":
            raise ApiError.not_found("no such farmer")
        if req.path == "/v1/busy":
            raise RateLimited(42)
        raise RuntimeError("boom")

    missing = http.respond(event(path="/v1/missing"), route)
    assert missing["statusCode"] == 404
    assert json.loads(missing["body"]) == {"error": {"code": "NOT_FOUND", "message": "no such farmer"}}
    busy = http.respond(event(path="/v1/busy"), route)
    assert (busy["statusCode"], busy["headers"]["retry-after"]) == (429, "42")
    crash = http.respond(event(path="/v1/crash"), route)
    assert crash["statusCode"] == 500
    assert "boom" not in crash["body"]
    assert '"event": "request_failed"' in capsys.readouterr().out


def test_cors_preflight_never_reaches_the_router():
    def route(req):
        raise AssertionError("routed a preflight")

    assert http.respond(event("OPTIONS", path="/v1/replay"), route)["statusCode"] == 204
