"""Web Push at dusk: who asked for it, and the one request that wakes their phone.

Off unless `PUSH_ALERTS=on` and `PUSH_KEY_ID` names a KMS key (ECC_NIST_P256, sign/verify). The
private key never leaves KMS: each push is authorised by a short token (VAPID, RFC 8292) that
KMS signs. Nothing is sent in the push itself (no payload, so nothing to encrypt and nothing a
push service could read): the phone's service worker wakes, fetches tonight's card from our own
API and shows it. A phone that is offline gets the push when it next has signal, for 12 hours.

A subscription's address comes from a browser, so it is only ever stored or called when it is an
https address at one of the known push services (`PUSH_HOSTS`): this function never calls an
address a visitor made up.
"""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterable

from frostkit import aws, clock, db, log

TABLE = "push_subs"
TTL_S = 12 * 3600          # how long a push service keeps a push for a phone with no signal
TOKEN_S = 6 * 3600         # life of a signed token (the standard allows at most 24 hours)
TIMEOUT_S = 5.0
MAX_ENDPOINT_CHARS = 1024
PUSH_HOSTS = (             # Chrome/Android, Firefox, Edge/Windows, Safari
    "fcm.googleapis.com",
    "updates.push.services.mozilla.com",
    "notify.windows.com",
    "web.push.apple.com",
)
_cache: dict = {}


def enabled() -> bool:
    return os.environ.get("PUSH_ALERTS", "off").strip().lower() == "on" and bool(_key_id())


def _key_id() -> str:
    return os.environ.get("PUSH_KEY_ID", "").strip()


def clear_cache() -> None:
    _cache.clear()


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


# ---------------------------------------------------------------- the key
def public_key() -> str:
    """The key a browser subscribes with: the P-256 public point, base64url (65 bytes, 0x04 first)."""
    if "public" not in _cache:
        der = aws.client("kms").get_public_key(KeyId=_key_id())["PublicKey"]
        point = der[-65:]  # a P-256 SubjectPublicKeyInfo ends with the uncompressed point
        if len(der) < 65 or point[0] != 4:
            raise ValueError("PUSH_KEY_ID is not a P-256 key")
        _cache["public"] = _b64(point)
    return _cache["public"]


def _raw_signature(der: bytes) -> bytes:
    """KMS answers an ECDSA signature as DER `SEQUENCE { INTEGER r, INTEGER s }`; a token wants r || s."""
    if len(der) < 8 or der[0] != 0x30:
        raise ValueError("not a DER signature")
    at = 2 if der[1] < 0x80 else 2 + (der[1] & 0x7F)
    parts = []
    for _ in range(2):
        if der[at] != 0x02:
            raise ValueError("not a DER signature")
        size = der[at + 1]
        number = der[at + 2:at + 2 + size].lstrip(b"\x00")
        if len(number) > 32:
            raise ValueError("signature is not P-256")
        parts.append(number.rjust(32, b"\x00"))
        at += 2 + size
    return parts[0] + parts[1]


def _token(audience: str) -> str:
    """A signed token for one push service, reused until it is close to expiring."""
    now = time.time()
    held = _cache.get(("token", audience))
    if held and held[1] - now > 600:
        return held[0]
    expires = int(now) + TOKEN_S
    subject = os.environ.get("APP_URL") or "https://github.com/Sasivisvan/frost-alert"
    head = _b64(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
    claims = _b64(json.dumps({"aud": audience, "exp": expires, "sub": subject}, separators=(",", ":")).encode())
    signed = aws.client("kms").sign(KeyId=_key_id(), Message=f"{head}.{claims}".encode(), MessageType="RAW",
                                    SigningAlgorithm="ECDSA_SHA_256")["Signature"]
    token = f"{head}.{claims}.{_b64(_raw_signature(signed))}"
    _cache[("token", audience)] = (token, expires)
    return token


# ---------------------------------------------------------------- subscriptions
def endpoint_problem(endpoint: object) -> str | None:
    """Why an address must not be stored or called; None when it is a known push service's."""
    if not isinstance(endpoint, str) or not endpoint or len(endpoint) > MAX_ENDPOINT_CHARS:
        return "endpoint must be a web address"
    try:
        url = urllib.parse.urlsplit(endpoint)
        port = url.port
    except ValueError:
        return "endpoint must be a web address"
    host = (url.hostname or "").lower()
    if url.scheme != "https" or port not in (None, 443) or url.username or url.password:
        return "endpoint must be a plain https address"
    if not any(host == known or host.endswith("." + known) for known in PUSH_HOSTS):
        return "endpoint is not a known push service"
    return None


def subscribe(farmer_id: str, endpoint: str, lang: str = "hi") -> dict:
    """Remember one phone for one farmer (a second phone replaces the first). Raises ValueError
    for an address that is not a known push service's."""
    problem = endpoint_problem(endpoint)
    if problem:
        raise ValueError(problem)
    item = {"farmerId": farmer_id, "endpoint": endpoint, "lang": lang if lang in ("hi", "en") else "hi",
            "subscribedAt": clock.iso()}
    db.put(TABLE, item)
    return item


def unsubscribe(farmer_id: str) -> None:
    db.delete(TABLE, {"farmerId": farmer_id})


def subscription(farmer_id: str) -> dict | None:
    return db.get(TABLE, {"farmerId": farmer_id})


# ---------------------------------------------------------------- sending
def _post(endpoint: str, headers: dict) -> int:
    request = urllib.request.Request(endpoint, data=b"", method="POST", headers=headers)  # noqa: S310 - https, known host
    try:
        # endpoint_problem() has passed this address, so bandit B310 (file:// or custom schemes) does not apply.
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:  # noqa: S310  # nosec B310
            return response.status
    except urllib.error.HTTPError as err:
        return err.code


def send(sub: dict) -> str:
    """One push. -> "sent", "gone" (the phone unsubscribed: forgotten here too) or "failed"."""
    endpoint = sub.get("endpoint")
    if endpoint_problem(endpoint):
        unsubscribe(sub["farmerId"])
        return "gone"
    url = urllib.parse.urlsplit(endpoint)
    headers = {"TTL": str(TTL_S), "Urgency": "high", "Content-Length": "0",
               "Authorization": f"vapid t={_token(f'{url.scheme}://{url.netloc}')}, k={public_key()}"}
    status = _post(endpoint, headers)
    if status in (404, 410):
        unsubscribe(sub["farmerId"])
        return "gone"
    return "sent" if 200 <= status < 300 else "failed"


def notify(farmer_ids: Iterable[str], date: str, *, budget_s: float = 20.0, limit: int = 200) -> dict:
    """Push to each of these farmers who asked for it, once per night (a second run for the same
    `date` pushes nobody again). Never raises: a push is an extra, and the evening's call must not
    fail because of it. Stops at `limit` pushes or `budget_s` seconds."""
    counts = {"sent": 0, "gone": 0, "failed": 0, "skipped": 0}
    if not enabled():
        return counts
    started = time.monotonic()
    for farmer_id in farmer_ids:
        try:
            sub = subscription(farmer_id)
            if sub is None or sub.get("lastPushed") == date:
                continue
            if counts["sent"] + counts["failed"] >= limit or time.monotonic() - started > budget_s:
                counts["skipped"] += 1
                continue
            result = send(sub)
            counts[result] += 1
            if result == "sent":
                db.put(TABLE, {**sub, "lastPushed": date, "lastPushedAt": clock.iso()})
        except Exception as err:  # noqa: BLE001 - see the docstring
            counts["failed"] += 1
            log.error("push_failed", err, farmerId=farmer_id)
    return counts
