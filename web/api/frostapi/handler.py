"""Lambda entry point of `frost-api`: `frostapi.handler.handler`.

Takes an API Gateway HTTP API event (payload 2.0); a Lambda function URL sends the same shape, so the
fallback in BUILD_PLAN section 2 needs no change here. CORS is configured on the API, not in code.
Errors: an `ApiError` becomes its status and `{"error": {"code", "message"}}`; anything else is a 500
`INTERNAL`, logged with its type and message and never with a stack trace in the body.
"""

from __future__ import annotations

import os
import re
import time
from collections.abc import Callable, Mapping
from typing import Any

from frostapi import routes_farmer, routes_live, routes_push, routes_reports, routes_runs, routes_tonight
from frostkit import http, log
from frostkit.errors import ApiError
from frostkit.http import Request


def ping(req: Request) -> dict:
    return http.reply(200, {"ok": True, "version": os.environ.get("GIT_SHA", "local")})


# (method, path, route). `{name}` matches one path segment and is passed to the route by name.
ROUTES: list[tuple[str, str, Callable[..., dict]]] = [
    ("GET", "/v1/ping", ping),
    ("POST", "/v1/signup", routes_farmer.signup),
    ("GET", "/v1/farmers/{farmerId}", routes_farmer.get_farmer),
    ("GET", "/v1/tonight", routes_tonight.tonight),
    ("POST", "/v1/frost-report", routes_reports.frost_report),
    ("GET", "/v1/live", routes_live.live),
    ("POST", "/v1/replay", routes_runs.replay),
    ("GET", "/v1/runs", routes_runs.run_status),
    ("GET", "/v1/push/key", routes_push.key),
    ("POST", "/v1/push/subscribe", routes_push.subscribe),
    ("POST", "/v1/push/unsubscribe", routes_push.unsubscribe),
]


def _compile(path: str) -> re.Pattern[str]:
    return re.compile("^" + re.sub(r"\\\{(\w+)\\\}", r"(?P<\1>[^/]+)", re.escape(path)) + "$")


_TABLE = [(method, _compile(path), route) for method, path, route in ROUTES]


def route(req: Request) -> dict:
    path = req.path.rstrip("/") or "/"
    for method, pattern, target in _TABLE:
        match = pattern.match(path)
        if match and method == req.method:
            return target(req, **match.groupdict())
    raise ApiError.not_found(f"no route for {req.method} {req.path}")


def handler(event: Mapping[str, Any], context: object = None) -> dict:
    started = time.perf_counter()
    response = http.respond(event, route)
    http_info = event.get("requestContext", {}).get("http", {})
    log.event(
        "request",
        method=http_info.get("method"),
        path=event.get("rawPath"),
        status=response["statusCode"],
        ms=round((time.perf_counter() - started) * 1000),
    )
    return response
