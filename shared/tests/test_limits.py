import pytest

from frostkit import limits
from frostkit.errors import RateLimited


def test_one_call_per_window(aws, at):
    at("2026-12-18T18:00:00+05:30")
    limits.allow("replay", 60)
    at("2026-12-18T18:00:45+05:30")
    with pytest.raises(RateLimited) as caught:
        limits.allow("replay", 60)
    assert caught.value.retry_after_sec == 15
    assert caught.value.body()["error"] == {
        "code": "RATE_LIMITED",
        "message": caught.value.message,
        "retryAfterSec": 15,
    }
    at("2026-12-18T18:01:00+05:30")
    limits.allow("replay", 60)


def test_several_calls_per_window(aws, at):
    at("2026-12-18T18:00:00+05:30")
    for _ in range(3):
        limits.allow("ask", 3600, max_calls=3)
    with pytest.raises(RateLimited):
        limits.allow("ask", 3600, max_calls=3)


def test_limits_are_separate_and_resettable(aws, at):
    at("2026-12-18T18:00:00+05:30")
    limits.allow("replay", 60)
    limits.allow("other", 60)
    limits.reset("replay")
    limits.allow("replay", 60)
