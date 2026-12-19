"""In-memory AWS for tests and local runs: moto DynamoDB and S3 with every table and the bucket created.

    with frostkit.local.start():          # or: env = frostkit.local.start(); ...; env.stop()
        ...                                # boto3 calls never leave the process

moto is a development dependency only; this module is never imported by Lambda code.
"""

from __future__ import annotations

import os

from frostkit import aws, tables

LOCAL_BUCKET = "frost-alert-local-data"
# Not credentials: moto's documented placeholder value. It makes boto3 talk only to the in-memory AWS of this
# module; real AWS refuses it.
MOTO_PLACEHOLDER = "testing"
LOCAL_ENV = {
    "AWS_ACCESS_KEY_ID": MOTO_PLACEHOLDER,
    "AWS_SECRET_ACCESS_KEY": MOTO_PLACEHOLDER,
    "AWS_SESSION_TOKEN": MOTO_PLACEHOLDER,
    "AWS_DEFAULT_REGION": aws.DEFAULT_REGION,
    "AWS_REGION": aws.DEFAULT_REGION,
    "BUCKET": LOCAL_BUCKET,
    "PIPELINE_MODE": "inline",
    "VOICE_MODE": "off",
    "MODEL_SOURCE": "local",
    "AREA_ADJUST": "off",
    "FIELD_MODEL": "off",
    "PUSH_ALERTS": "off",
}
# Physical table names come from these when set; a shell that sourced scripts/env.sh must not leak in.
_CLEARED = [t.env_var for t in tables.TABLES.values()] + ["AWS_PROFILE", "STATE_MACHINE_ARN"]


class LocalAws:
    """Handle on a running moto mock; restores the environment on stop()."""

    def __init__(self, env: dict[str, str]) -> None:
        from moto import mock_aws

        self._saved = {k: os.environ.get(k) for k in [*env, *_CLEARED]}
        for key in _CLEARED:
            os.environ.pop(key, None)
        os.environ.update(env)
        self._mock = mock_aws()
        self._mock.start()
        aws.reset()
        tables.create_all(aws.client("dynamodb"))
        aws.client("s3").create_bucket(
            Bucket=env["BUCKET"], CreateBucketConfiguration={"LocationConstraint": env["AWS_DEFAULT_REGION"]}
        )
        self.bucket = env["BUCKET"]

    def stop(self) -> None:
        self._mock.stop()
        aws.reset()
        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def __enter__(self) -> LocalAws:
        return self

    def __exit__(self, *exc: object) -> None:
        self.stop()


def start(**env: str) -> LocalAws:
    """Start the mock. Keyword arguments override `LOCAL_ENV`, e.g. `start(VOICE_MODE="polly")`."""
    return LocalAws({**LOCAL_ENV, **env})
