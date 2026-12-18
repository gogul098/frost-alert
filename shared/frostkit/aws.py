"""boto3 clients pinned to the project Region, created once per process.

S3 uses the regional endpoint so presigned links work right after a bucket is created.
`reset()` drops cached clients (frostkit.local calls it when moto starts or stops).
"""

from __future__ import annotations

import os
from functools import cache

import boto3
from botocore.config import Config

DEFAULT_REGION = "ap-southeast-2"
_CONFIG = Config(retries={"mode": "standard", "max_attempts": 3}, connect_timeout=5, read_timeout=20)


def region() -> str:
    return os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or DEFAULT_REGION


@cache
def client(service: str):
    if service == "s3":
        return boto3.client(
            "s3",
            region_name=region(),
            endpoint_url=f"https://s3.{region()}.amazonaws.com",
            config=_CONFIG.merge(Config(signature_version="s3v4", s3={"addressing_style": "virtual"})),
        )
    return boto3.client(service, region_name=region(), config=_CONFIG)


@cache
def resource(service: str):
    return boto3.resource(service, region_name=region(), config=_CONFIG)


def bucket() -> str:
    """The data bucket (`BUCKET`, set by the template and by frostkit.local)."""
    name = os.environ.get("BUCKET")
    if not name:
        raise RuntimeError("BUCKET is not set (deployed: from the template; laptop: source scripts/env.sh)")
    return name


def reset() -> None:
    client.cache_clear()
    resource.cache_clear()
