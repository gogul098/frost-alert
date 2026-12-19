"""API Gateway HTTP API (payload 2.0) events in, JSON replies out.

CORS is set on the API in template.yaml; code never adds CORS headers (frostapi.local does, locally only).
"""

from __future__ import annotations

import base64
import binascii
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from frostkit import log
from frostkit.errors import ApiError, RateLimited

MAX_BODY_BYTES = 20_000
CACHE_ARCHIVED_SEC = 300  # archived nights
CACHE_LIVE_SEC = 30  # live card, /v1/live


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    query: Mapping[str, str] = field(default_factory=dict)
    headers: Mapping[str, str] = field(default_factory=dict)  # names lower-cased
    body: bytes = b""
    source_ip: str = ""  # requestContext.http.sourceIp: the caller's address as API Gateway saw it (never logged)

    def arg(self, name: str, default: str | None = None) -> str | None:
        value = self.query.get(name)
        return value if value not in (None, "") else default

    def require(self, name: str) -> str:
        value = self.arg(name)
        if value is None:
            raise ApiError.bad_request(f"query parameter '{name}' is required")
        return value

    def json(self) -> dict:
        """The body as a JSON object; anything else is a 400."""
        if not self.body:
            raise ApiError.bad_request("a JSON body is required")
        try:
            data = json.loads(self.body)
        except (ValueError, RecursionError):  # bad JSON or UTF-8, a 5,000-digit number, nesting too deep
            raise ApiError.bad_request("the body is not valid JSON") from None
        if not isinstance(data, dict):
            raise ApiError.bad_request("the body must be a JSON object")
        return data


def parse(event: Mapping[str, Any]) -> Request:
    """HTTP API payload 2.0 event -> Request. Raises ApiError for bodies over 20 KB or bad base64."""
    raw = event.get("body") or ""
    try:
        body = base64.b64decode(raw, validate=True) if event.get("isBase64Encoded") else raw.encode()
    except (binascii.Error, ValueError):
        raise ApiError.bad_request("the body is not valid base64") from None
    if len(body) > MAX_BODY_BYTES:
        raise ApiError(413, "BAD_REQUEST", f"the body is over {MAX_BODY_BYTES // 1000} KB")
    http = event.get("requestContext", {}).get("http", {})
    return Request(
        method=(http.get("method") or "GET").upper(),
        path=event.get("rawPath") or http.get("path") or "/",
        query=dict(event.get("queryStringParameters") or {}),
        headers={k.lower(): v for k, v in (event.get("headers") or {}).items()},
        body=body,
        source_ip=str(http.get("sourceIp") or ""),
    )


def _json_default(value: Any) -> Any:
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, set | frozenset):
        return sorted(value)
    raise TypeError(f"{type(value).__name__} is not JSON serialisable")


def reply(
    status: int, body: Any, max_age: int = 0, headers: Mapping[str, str] | None = None, private: bool = False
) -> dict:
    """JSON reply. `max_age` > 0 -> `Cache-Control: public, max-age=N` (`private, max-age=N` when `private`: a
    body that holds a farmer's profile may sit in that person's browser, never in a shared cache); 0 -> `no-store`."""
    cache = f"{'private' if private else 'public'}, max-age={max_age}" if max_age > 0 else "no-store"
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json; charset=utf-8", "cache-control": cache, **(headers or {})},
        "body": json.dumps(body, default=_json_default, ensure_ascii=False, separators=(",", ":")),
    }


def error_reply(err: ApiError) -> dict:
    headers = {"retry-after": str(err.retry_after_sec)} if isinstance(err, RateLimited) else None
    return reply(err.status, err.body(), headers=headers)


def respond(event: Mapping[str, Any], route: Callable[[Request], dict]) -> dict:
    """Parse, route, reply. ApiError -> its status; anything else -> 500 INTERNAL, logged, no stack trace.

    A CORS preflight (OPTIONS) gets an empty 204: the API's catch-all route sends it here, and API Gateway
    adds the CORS headers configured in template.yaml.
    """
    try:
        request = parse(event)
        if request.method == "OPTIONS":
            return {"statusCode": 204, "headers": {"cache-control": "no-store"}, "body": ""}
        return route(request)
    except ApiError as err:
        return error_reply(err)
    except Exception as exc:  # the one place an unknown error becomes a reply
        log.error("request_failed", exc, path=event.get("rawPath"))
        return error_reply(ApiError(500, "INTERNAL", "Something went wrong on our side"))
