"""`python -m frostapi.local`: the API on http://localhost:8100 with no AWS at all.

DynamoDB and S3 are in memory (moto, through `frostkit.local`), the demo farmers are seeded, the pipeline
runs inline in a thread (`PIPELINE_MODE=inline`) and no voice is made (`VOICE_MODE=off`). CORS is open here
and only here; on AWS the HTTP API sets it. Requests reach `frostapi.handler.handler` as the same payload
2.0 event API Gateway sends, built by `http_event`, which the tests use too.
"""

from __future__ import annotations

import argparse
import base64
import json
import time
import uuid
from collections.abc import Mapping
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit

from frostapi import handler, pipeline
from frostkit import deps, local, log

DEFAULT_HOST, DEFAULT_PORT = "127.0.0.1", 8100
DEMO_FARMERS_PER_AREA = 4
CORS_HEADERS = {
    "access-control-allow-origin": "*",
    "access-control-allow-methods": "GET, POST, OPTIONS",
    "access-control-allow-headers": "content-type",
    "access-control-max-age": "600",
}


def http_event(
    method: str,
    path: str,
    query: Mapping[str, str] | None = None,
    body: str | bytes | Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
) -> dict:
    """An API Gateway HTTP API event (payload 2.0). A mapping body is sent as JSON, bytes as base64."""
    query = dict(query or {})
    encoded = False
    if isinstance(body, Mapping):
        body = json.dumps(body)
    elif isinstance(body, bytes):
        body, encoded = base64.b64encode(body).decode(), True
    return {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": path,
        "rawQueryString": urlencode(query),
        "headers": {"content-type": "application/json", **{k.lower(): v for k, v in (headers or {}).items()}},
        "queryStringParameters": query or None,
        "requestContext": {
            "http": {
                "method": method,
                "path": path,
                "protocol": "HTTP/1.1",
                "sourceIp": "127.0.0.1",
                "userAgent": "frostapi.local",
            },
            "requestId": uuid.uuid4().hex,
            "routeKey": "$default",
            "stage": "$default",
            "timeEpoch": int(time.time() * 1000),
        },
        "body": body,
        "isBase64Encoded": encoded,
    }


def _query(raw: str) -> dict[str, str]:
    """Repeated parameters joined by commas, as API Gateway does."""
    joined: dict[str, str] = {}
    for name, value in parse_qsl(raw, keep_blank_values=True):
        joined[name] = f"{joined[name]},{value}" if name in joined else value
    return joined


def call(event: Mapping[str, Any]) -> dict:
    """One request through the Lambda handler, taking turns with the inline pipeline (see pipeline.LOCAL_LOCK)."""
    with pipeline.LOCAL_LOCK:
        return handler.handler(event)


class LocalApi(BaseHTTPRequestHandler):
    server_version = "frostapi-local"

    def do_OPTIONS(self) -> None:  # noqa: N802 (BaseHTTPRequestHandler's naming)
        self._send(204, {}, b"")

    def do_GET(self) -> None:  # noqa: N802
        self._call()

    def do_POST(self) -> None:  # noqa: N802
        self._call()

    def _call(self) -> None:
        url = urlsplit(self.path)
        length = int(self.headers.get("content-length") or 0)
        body = self.rfile.read(length) if length else None
        response = call(http_event(self.command, url.path, _query(url.query), body, dict(self.headers.items())))
        self._send(response["statusCode"], response["headers"], response["body"].encode())

    def _send(self, status: int, headers: Mapping[str, str], body: bytes) -> None:
        self.send_response(status)
        for name, value in {**headers, **CORS_HEADERS, "content-length": str(len(body))}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        pass  # the handler already logs one JSON line per request


def seed_demo_farmers(per_area: int = DEMO_FARMERS_PER_AREA) -> dict | None:
    """The demo farmers in every town (skipped when the farmers package is faked)."""
    if "farmers" in deps.faked():
        return None
    from farmers import seed  # the real package only; the fake has nothing to seed

    return seed.run(per_cell=per_area)


def make_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> ThreadingHTTPServer:
    """The local HTTP server (port 0 picks a free port). In-memory AWS must already be running."""
    server = ThreadingHTTPServer((host, port), LocalApi)
    server.daemon_threads = True
    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m frostapi.local", description=__doc__.splitlines()[0])
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args(argv)
    with local.start(PIPELINE_MODE="inline", VOICE_MODE="off"):
        seeded = seed_demo_farmers()
        server = make_server(args.host, args.port)
        url = f"http://{args.host}:{server.server_port}"
        log.event("local_api_ready", url=url, seeded=seeded)
        print(f"Frost Alert API on {url} (in-memory AWS; Ctrl-C stops)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()


if __name__ == "__main__":
    main()
