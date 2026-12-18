"""The router and its error replies, a function URL event, and the local HTTP server."""

import json
import threading
import urllib.request
from urllib.error import HTTPError

import pytest

import forecast.api
from frostapi import handler, local


@pytest.mark.parametrize(("method", "path"), [("GET", "/v1/nothing"), ("POST", "/v1/live"), ("GET", "/v2/ping")])
def test_unknown_routes_are_404(api, method, path):
    response = api.request(method, path)
    assert response.status == 404 and response.body["error"]["code"] == "NOT_FOUND"


@pytest.mark.parametrize(("method", "path"), [("GET", "/v1/map"), ("POST", "/v1/push/subscribe"), ("POST", "/v1/ask")])
def test_cut_features_have_no_routes(api, method, path):
    assert api.request(method, path, body={"farmerId": "f_abc"}).status == 404


def test_a_trailing_slash_is_the_same_route(api):
    assert api.get("/v1/ping/").status == 200


def test_bodies_over_20_kb_are_refused(api):
    response = api.post("/v1/signup", {"name": "x" * 21_000})
    assert response.status == 413 and response.body["error"]["code"] == "BAD_REQUEST"


@pytest.mark.parametrize("body", ["not json", "[1, 2]", None])
def test_bodies_must_be_json_objects(api, body):
    assert api.request("POST", "/v1/frost-report", body=body).status == 400


def test_an_unexpected_failure_is_a_500_without_internals(api, monkeypatch, capsys):
    def explode(*args, **kwargs):
        raise RuntimeError("table frost-alerts said something private")

    monkeypatch.setattr(forecast.api, "live_nights", explode)
    response = api.get("/v1/live")
    assert response.status == 500
    assert response.body == {"error": {"code": "INTERNAL", "message": "Something went wrong on our side"}}
    logged = capsys.readouterr().out
    assert "RuntimeError" in logged and "Traceback" not in logged


def test_one_log_line_per_request(api, capsys):
    api.get("/v1/ping")
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    (request,) = [line for line in lines if line["event"] == "request"]
    assert (request["method"], request["path"], request["status"]) == ("GET", "/v1/ping", 200)


def test_a_function_url_event_works_unchanged(api):
    event = {  # what a Lambda function URL sends: payload 2.0, its own domain, no stage path
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": "/v1/runs",
        "rawQueryString": "date=2023-01-16",
        "headers": {"host": "abc123.lambda-url.ap-southeast-2.on.aws", "x-forwarded-proto": "https"},
        "queryStringParameters": {"date": "2023-01-16"},
        "requestContext": {
            "domainName": "abc123.lambda-url.ap-southeast-2.on.aws",
            "http": {"method": "GET", "path": "/v1/runs", "protocol": "HTTP/1.1", "sourceIp": "203.0.113.9"},
        },
        "isBase64Encoded": False,
    }
    response = handler.handler(event, None)
    assert response["statusCode"] == 404 and json.loads(response["body"])["error"]["code"] == "NOT_FOUND"


@pytest.fixture
def server(api):
    httpd = local.make_server(port=0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()
    httpd.server_close()


def _fetch(url, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method, headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as reply:
            return reply.status, dict(reply.headers), reply.read()
    except HTTPError as err:
        return err.code, dict(err.headers), err.read()


def test_local_server_answers_with_open_cors(server):
    status, headers, body = _fetch(f"{server}/v1/ping")
    assert status == 200 and json.loads(body)["ok"] is True
    assert headers["access-control-allow-origin"] == "*" and headers["cache-control"] == "no-store"


def test_local_server_preflight(server):
    status, headers, _ = _fetch(f"{server}/v1/signup", method="OPTIONS")
    assert status == 204 and "POST" in headers["access-control-allow-methods"]


def test_local_server_post_and_query(server):
    from frostkit import contracts

    status, _, body = _fetch(f"{server}/v1/signup", "POST", contracts.load("farmers.create.request"))
    assert status == 201
    farmer_id = json.loads(body)["farmerId"]
    status, _, body = _fetch(f"{server}/v1/tonight?farmerId={farmer_id}&date=2023-01-16")
    assert status == 200 and json.loads(body)["status"] == "ready"
    status, headers, _ = _fetch(f"{server}/v1/nothing")
    assert status == 404 and headers["access-control-allow-origin"] == "*"
