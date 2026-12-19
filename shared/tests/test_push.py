"""frostkit.push: the KMS-signed token, which addresses are ever called, and once-a-night sending."""
import base64
import json

import pytest

from frostkit import aws as frost_aws
from frostkit import push

FCM = "https://fcm.googleapis.com/fcm/send/abc123"
NIGHT = "2026-12-19"


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


@pytest.fixture
def push_on(aws, monkeypatch):
    key = frost_aws.client("kms").create_key(KeySpec="ECC_NIST_P256", KeyUsage="SIGN_VERIFY")["KeyMetadata"]["KeyId"]
    monkeypatch.setenv("PUSH_ALERTS", "on")
    monkeypatch.setenv("PUSH_KEY_ID", key)
    monkeypatch.setenv("APP_URL", "https://main.example.amplifyapp.com")
    push.clear_cache()
    yield key
    push.clear_cache()


@pytest.fixture
def posts(monkeypatch):
    """Every push that would leave the process: [(endpoint, headers)]; `posts.status` is the reply."""
    sent = []

    def fake(endpoint, headers):
        sent.append((endpoint, headers))
        return fake.status
    fake.status = 201
    monkeypatch.setattr(push, "_post", fake)
    sent_list = sent
    fake.sent = sent_list
    return fake


def test_off_by_default_and_off_without_a_key(aws, monkeypatch, posts):
    assert not push.enabled()
    monkeypatch.setenv("PUSH_ALERTS", "on")
    assert not push.enabled()  # no key
    push.subscribe("f_a", FCM)
    assert push.notify(["f_a"], NIGHT) == {"sent": 0, "gone": 0, "failed": 0, "skipped": 0} and posts.sent == []


def test_the_public_key_is_the_p256_point_and_the_token_verifies_against_it(push_on):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

    point = _unb64(push.public_key())
    assert len(point) == 65 and point[0] == 4
    token = push._token("https://fcm.googleapis.com")
    head, claims, signature = token.split(".")
    assert json.loads(_unb64(head)) == {"typ": "JWT", "alg": "ES256"}
    body = json.loads(_unb64(claims))
    assert body["aud"] == "https://fcm.googleapis.com" and body["sub"] == "https://main.example.amplifyapp.com"
    raw = _unb64(signature)
    assert len(raw) == 64
    key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), point)
    der = encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big"))
    key.verify(der, f"{head}.{claims}".encode(), ec.ECDSA(hashes.SHA256()))  # raises if the signature is wrong
    assert push._token("https://fcm.googleapis.com") == token  # reused, not signed again


@pytest.mark.parametrize("r, s", [(1, 1), (2**255 + 7, 2**256 - 5), (2**200, 2**8)])
def test_der_signatures_become_two_32_byte_numbers(r, s):
    from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

    raw = push._raw_signature(encode_dss_signature(r, s))
    assert (int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big"), len(raw)) == (r, s, 64)


@pytest.mark.parametrize("endpoint", [
    FCM, "https://updates.push.services.mozilla.com/wpush/v2/x", "https://db5p.notify.windows.com/w/?token=x",
    "https://web.push.apple.com/Qx",
])
def test_known_push_services_are_accepted(endpoint):
    assert push.endpoint_problem(endpoint) is None


@pytest.mark.parametrize("endpoint", [
    "http://fcm.googleapis.com/fcm/send/x", "https://evil.example/fcm.googleapis.com", "https://fcm.googleapis.com.evil.io/x",
    "https://169.254.169.254/latest/meta-data", "https://localhost/x", "https://fcm.googleapis.com:8443/x",
    "https://user:pw@fcm.googleapis.com/x", "https://notfcm.googleapis.com.attacker.dev/", "ftp://fcm.googleapis.com/x",
    "", None, 7, "https://fcm.googleapis.com/" + "x" * 2000, "https://[::1]/x", "https://xfcm.googleapis.comx/",
])
def test_any_other_address_is_refused_and_never_stored(aws, endpoint):
    assert push.endpoint_problem(endpoint)
    with pytest.raises(ValueError):
        push.subscribe("f_a", endpoint)
    assert push.subscription("f_a") is None


def test_one_push_per_farmer_per_night_with_no_payload(push_on, posts):
    push.subscribe("f_a", FCM)
    assert push.notify(["f_a", "f_nobody"], NIGHT)["sent"] == 1
    [(endpoint, headers)] = posts.sent
    assert endpoint == FCM and headers["TTL"] == "43200" and headers["Content-Length"] == "0"
    auth = headers["Authorization"]
    assert auth.startswith("vapid t=") and auth.endswith(f"k={push.public_key()}")
    assert push.notify(["f_a"], NIGHT)["sent"] == 0 and len(posts.sent) == 1       # a second run the same night
    assert push.notify(["f_a"], "2026-12-20")["sent"] == 1 and len(posts.sent) == 2  # the next night


@pytest.mark.parametrize("status", [404, 410])
def test_a_phone_that_unsubscribed_is_forgotten(push_on, posts, status):
    push.subscribe("f_a", FCM)
    posts.status = status
    assert push.notify(["f_a"], NIGHT)["gone"] == 1
    assert push.subscription("f_a") is None


def test_a_failed_push_is_tried_again_next_run_and_never_raises(push_on, posts, monkeypatch):
    push.subscribe("f_a", FCM)
    push.subscribe("f_b", "https://web.push.apple.com/b")
    posts.status = 503
    assert push.notify(["f_a"], NIGHT)["failed"] == 1 and push.subscription("f_a").get("lastPushed") is None

    def boom(endpoint, headers):
        raise OSError("network down")
    monkeypatch.setattr(push, "_post", boom)
    assert push.notify(["f_a", "f_b"], NIGHT) == {"sent": 0, "gone": 0, "failed": 2, "skipped": 0}


def test_a_stored_address_that_is_not_a_push_service_is_dropped_not_called(push_on, posts):
    from frostkit import db

    db.put(push.TABLE, {"farmerId": "f_a", "endpoint": "https://169.254.169.254/latest"})
    assert push.notify(["f_a"], NIGHT)["gone"] == 1 and posts.sent == [] and push.subscription("f_a") is None


def test_the_limit_and_the_time_budget_hold(push_on, posts):
    for i in range(5):
        push.subscribe(f"f_{i}", FCM)
    out = push.notify([f"f_{i}" for i in range(5)], NIGHT, limit=2)
    assert (out["sent"], out["skipped"]) == (2, 3)
    assert push.notify([f"f_{i}" for i in range(5)], NIGHT, budget_s=-1.0)["skipped"] == 3
