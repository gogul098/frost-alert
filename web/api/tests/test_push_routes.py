"""The push routes: nothing to see while push is off; only known push services are ever stored."""
import pytest

from frostapi import routes_push
from frostkit import aws, push

FCM = "https://fcm.googleapis.com/fcm/send/abc123"


@pytest.fixture
def push_on(api, monkeypatch):
    key = aws.client("kms").create_key(KeySpec="ECC_NIST_P256", KeyUsage="SIGN_VERIFY")["KeyMetadata"]["KeyId"]
    monkeypatch.setenv("PUSH_ALERTS", "on")
    monkeypatch.setenv("PUSH_KEY_ID", key)
    push.clear_cache()
    yield
    push.clear_cache()


def test_while_push_is_off_the_app_is_told_so_and_cannot_subscribe(api, farmer):
    assert api.get("/v1/push/key").body == {"enabled": False, "publicKey": None}
    out = api.post("/v1/push/subscribe", {"farmerId": farmer["farmerId"], "subscription": {"endpoint": FCM}})
    assert out.status == 400 and push.subscription(farmer["farmerId"]) is None


def test_subscribe_and_unsubscribe(push_on, api, farmer):
    key = api.get("/v1/push/key")
    assert key.body["enabled"] is True and len(key.body["publicKey"]) == 87 and "max-age=3600" in key.cache
    body = {"farmerId": farmer["farmerId"], "subscription": {"endpoint": FCM}, "lang": "en"}
    out = api.post("/v1/push/subscribe", body)
    assert (out.status, out.body) == (201, {"farmerId": farmer["farmerId"], "subscribed": True})
    stored = push.subscription(farmer["farmerId"])
    assert (stored["endpoint"], stored["lang"]) == (FCM, "en")
    out = api.post("/v1/push/unsubscribe", {"farmerId": farmer["farmerId"]})
    assert out.status == 200 and push.subscription(farmer["farmerId"]) is None


@pytest.mark.parametrize("subscription", [
    {"endpoint": "https://169.254.169.254/latest/meta-data"}, {"endpoint": "http://fcm.googleapis.com/x"},
    {"endpoint": "https://evil.example/push"}, {"endpoint": 7}, {}, None, "https://fcm.googleapis.com/x", [FCM],
])
def test_an_address_that_is_not_a_push_service_is_refused(push_on, api, farmer, subscription):
    out = api.post("/v1/push/subscribe", {"farmerId": farmer["farmerId"], "subscription": subscription})
    assert out.status == 400 and push.subscription(farmer["farmerId"]) is None


def test_unknown_farmers_and_bad_ids_are_refused(push_on, api):
    assert api.post("/v1/push/subscribe", {"farmerId": "f_nobody", "subscription": {"endpoint": FCM}}).status == 404
    assert api.post("/v1/push/subscribe", {"farmerId": "../x", "subscription": {"endpoint": FCM}}).status == 400
    assert api.post("/v1/push/unsubscribe", {"farmerId": "f_nobody"}).status == 404


def test_changes_are_capped_per_address(push_on, api, farmer):
    body = {"farmerId": farmer["farmerId"], "subscription": {"endpoint": FCM}}
    for _ in range(routes_push.CHANGES_PER_ADDRESS):
        assert api.post("/v1/push/subscribe", body).status == 201
    assert api.post("/v1/push/subscribe", body).status == 429
