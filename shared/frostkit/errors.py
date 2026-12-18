"""Errors that cross a boundary: Step Functions retries one, the HTTP layer turns the other into a reply."""

from __future__ import annotations


class RetryableError(Exception):
    """A failure that may pass on its own (throttling, an outside 429 or 5xx).

    Step Functions matches the class name, so every Lambda task retries it with backoff.
    """


class ApiError(Exception):
    """An error the public API answers with `{"error": {"code", "message", ...}}` and `status`."""

    def __init__(self, status: int, code: str, message: str, **extra: object) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.extra = extra

    def body(self) -> dict:
        return {"error": {"code": self.code, "message": self.message, **self.extra}}

    @classmethod
    def bad_request(cls, message: str) -> ApiError:
        return cls(400, "BAD_REQUEST", message)

    @classmethod
    def not_found(cls, message: str) -> ApiError:
        return cls(404, "NOT_FOUND", message)


class RateLimited(ApiError):
    """429 with `retryAfterSec` in the error body and a `Retry-After` header."""

    def __init__(self, retry_after_sec: int, message: str = "Too many requests, try again shortly") -> None:
        super().__init__(429, "RATE_LIMITED", message, retryAfterSec=retry_after_sec)
        self.retry_after_sec = retry_after_sec
