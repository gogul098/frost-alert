import pytest

from advisory import voice, wording
from frostkit import local

NOW = "2026-12-18T16:30:00+05:30"


@pytest.fixture(autouse=True)
def _fresh_caches():
    wording.clear_cache()
    voice.reset_clients()
    yield
    wording.clear_cache()
    voice.reset_clients()


@pytest.fixture
def aws(monkeypatch):
    """In-memory tables and bucket; farmers and forecast answer from contracts/; no real voice."""
    monkeypatch.setenv("FROST_FAKES", "farmers,forecast")
    monkeypatch.setenv("FROST_NOW", NOW)
    monkeypatch.delenv("BEDROCK_WORDING", raising=False)
    with local.start() as env:
        yield env


@pytest.fixture
def aws_voice(monkeypatch):
    """Same as `aws`, with VOICE_MODE=polly (Polly itself is replaced by FakePolly in each test)."""
    monkeypatch.setenv("FROST_FAKES", "farmers,forecast")
    monkeypatch.setenv("FROST_NOW", NOW)
    monkeypatch.delenv("BEDROCK_WORDING", raising=False)
    with local.start(VOICE_MODE="polly") as env:
        yield env


class FakePolly:
    """Answers synthesize_speech with a fake mp3; voices named in `failing` raise like Polly does."""

    def __init__(self, failing=()):
        self.failing = set(failing)
        self.calls = []

    def synthesize_speech(self, **kwargs):
        import io

        from botocore.exceptions import ClientError

        self.calls.append(kwargs)
        if kwargs["VoiceId"] in self.failing:
            raise ClientError({"Error": {"Code": "EngineNotSupportedException", "Message": "no"}}, "SynthesizeSpeech")
        return {"AudioStream": io.BytesIO(b"ID3" + bytes(6000)), "ContentType": "audio/mpeg"}


@pytest.fixture
def fake_polly():
    polly = FakePolly()
    voice.use_clients(polly=polly)
    return polly


@pytest.fixture
def polly_class():
    """The FakePolly class, for tests that need failing voices."""
    return FakePolly
