"""Hindi voice notes: Amazon Polly (Kajal, neural, hi-IN, SSML at 90% rate) cached as mp3 in S3.

Clips are cached by message type, never made per farmer: `audio/v1/hi/<crop>/<stage>/<ACTION>/n<pct>.mp3`
(`NO_ACTION` has one clip per crop and stage, `.../NO_ACTION/all.mp3`; Bedrock wording adds a short hash of
its text, `n71-b1a2b3c.mp3`, so a changed sentence never plays an old clip). The template version (`v1`) is
part of the key, so changed Hindi lines get new clips.

`VOICE_MODE=off` (tests, laptop): `exists` reports every clip as cached and `create` makes nothing, so the
pipeline never calls Polly. `stored` always asks S3 for real; the API uses it before signing a link.
"""

from __future__ import annotations

import hashlib
import os

# Escapes text going into SSML; nothing here parses XML, so bandit B406 does not apply.
from xml.sax.saxutils import escape  # nosec B406

from botocore.exceptions import BotoCoreError, ClientError

from advisory import wording
from advisory.decide import NO_ACTION
from frostkit import aws, log

LANGUAGE = "hi-IN"
RATE = "90%"
FALLBACK = ("Aditi", "standard")
LINK_SECONDS = 3600
_clients: dict[str, object] = {}


def use_clients(*, polly: object | None = None, s3: object | None = None) -> None:
    """Tests: answer with these clients instead of the real ones."""
    if polly is not None:
        _clients["polly"] = polly
    if s3 is not None:
        _clients["s3"] = s3


def reset_clients() -> None:
    _clients.clear()


def _polly():
    return _clients.get("polly") or aws.client("polly")


def _s3():
    return _clients.get("s3") or aws.client("s3")


def voice_mode() -> str:
    return os.environ.get("VOICE_MODE", "polly").lower()


def audio_key(
    crop: str,
    stage: str,
    action_code: str,
    chance_pct: int | None,
    *,
    wording_kind: str = "template",
    text_hi: str | None = None,
) -> str:
    name = "all" if action_code == NO_ACTION else f"n{int(chance_pct)}"
    if wording_kind == "bedrock":
        name += "-b" + hashlib.sha1((text_hi or "").encode("utf-8"), usedforsecurity=False).hexdigest()[:7]
    return f"audio/{wording.version()}/hi/{crop}/{stage}/{action_code}/{name}.mp3"


def ssml(text_hi: str) -> str:
    """The text as SSML, slowed to 90% so a farmer can follow it; markup characters escaped."""
    return f'<speak><prosody rate="{RATE}">{escape(text_hi.strip())}</prosody></speak>'


def stored(audio_key: str) -> bool:
    """Is the clip really in the bucket (HeadObject)."""
    try:
        _s3().head_object(Bucket=aws.bucket(), Key=audio_key)
        return True
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
            return False
        raise


def exists(audio_key: str) -> bool:
    """For the pipeline: cached already? With `VOICE_MODE=off` every clip counts as cached."""
    if voice_mode() == "off":
        return True
    return stored(audio_key)


def synthesize(text_hi: str) -> tuple[bytes, str]:
    """mp3 bytes and the voice used. Kajal neural first (`VOICE_ID`, `VOICE_ENGINE`), then Aditi standard.

    Raises the last error when both voices fail.
    """
    voices = [(os.environ.get("VOICE_ID", "Kajal"), os.environ.get("VOICE_ENGINE", "neural")), FALLBACK]
    last: Exception | None = None
    for voice_id, engine in dict.fromkeys(voices):
        try:
            resp = _polly().synthesize_speech(
                Text=ssml(text_hi),
                TextType="ssml",
                VoiceId=voice_id,
                Engine=engine,
                LanguageCode=LANGUAGE,
                OutputFormat="mp3",
            )
            stream = resp["AudioStream"]
            try:
                audio = stream.read()
            finally:
                stream.close()
            if audio:
                return audio, f"{voice_id}/{engine}"
            last = RuntimeError(f"{voice_id} returned no audio")
        except (ClientError, BotoCoreError) as exc:  # try the next voice
            last = exc
            log.error("voice_engine_failed", exc, voice=voice_id, engine=engine)
    raise last or RuntimeError("no voice configured")


def create(text_hi: str, audio_key: str) -> str:
    """Speak and store one clip: "created", or "failed" (logged; the card then has no play button).

    With `VOICE_MODE=off` nothing is made and "skipped" is returned.
    """
    if voice_mode() == "off":
        return "skipped"
    try:
        audio, used = synthesize(text_hi)
        _s3().put_object(
            Bucket=aws.bucket(),
            Key=audio_key,
            Body=audio,
            ContentType="audio/mpeg",
            CacheControl="public, max-age=86400",
        )
    except (ClientError, BotoCoreError, RuntimeError) as exc:
        log.error("voice_failed", exc, audioKey=audio_key)
        return "failed"
    log.event("voice_created", audioKey=audio_key, voice=used, bytes=len(audio))
    return "created"


def sign(audio_key: str, seconds: int = LINK_SECONDS) -> str:
    """A link to the clip that works for one hour."""
    return _s3().generate_presigned_url(
        "get_object", Params={"Bucket": aws.bucket(), "Key": audio_key}, ExpiresIn=seconds
    )
