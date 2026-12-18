from advisory import voice
from frostkit import aws

KEY = "audio/v1/hi/potato/mid/WATER_TONIGHT/n71.mp3"
TEXT = "आज रात पाला पड़ने की संभावना 71 प्रतिशत है।"


def body(key):
    return aws.client("s3").get_object(Bucket=aws.bucket(), Key=key)


def test_missing_then_created_then_exists(aws_voice, fake_polly):
    assert voice.exists(KEY) is False
    assert voice.create(TEXT, KEY) == "created"
    assert voice.exists(KEY) is True and voice.stored(KEY) is True
    obj = body(KEY)
    assert obj["ContentType"] == "audio/mpeg" and obj["ContentLength"] > 5000
    call = fake_polly.calls[0]
    assert (call["VoiceId"], call["Engine"], call["LanguageCode"], call["TextType"]) == (
        "Kajal",
        "neural",
        "hi-IN",
        "ssml",
    )
    assert call["Text"].startswith('<speak><prosody rate="90%">') and "71 प्रतिशत" in call["Text"]


def test_kajal_failing_falls_back_to_aditi_standard(aws_voice, polly_class):
    polly = polly_class(failing={"Kajal"})
    voice.use_clients(polly=polly)
    assert voice.create(TEXT, KEY) == "created"
    assert [(c["VoiceId"], c["Engine"]) for c in polly.calls] == [("Kajal", "neural"), ("Aditi", "standard")]


def test_both_voices_failing_reports_failed_and_stores_nothing(aws_voice, polly_class):
    voice.use_clients(polly=polly_class(failing={"Kajal", "Aditi"}))
    assert voice.create(TEXT, KEY) == "failed"
    assert voice.stored(KEY) is False


def test_voice_mode_off_reports_cached_and_makes_nothing(aws, fake_polly):
    assert voice.exists(KEY) is True
    assert voice.create(TEXT, KEY) == "skipped"
    assert voice.stored(KEY) is False and fake_polly.calls == []


def test_ssml_escapes_markup():
    assert voice.ssml("a & <b>") == '<speak><prosody rate="90%">a &amp; &lt;b&gt;</prosody></speak>'


def test_audio_keys_are_readable_and_versioned():
    assert voice.audio_key("potato", "mid", "WATER_TONIGHT", 71) == KEY
    assert voice.audio_key("mustard", "late", "NO_ACTION", None) == "audio/v1/hi/mustard/late/NO_ACTION/all.mp3"
    bedrock = voice.audio_key("potato", "mid", "WATER_TONIGHT", 71, wording_kind="bedrock", text_hi="x")
    assert bedrock.startswith("audio/v1/hi/potato/mid/WATER_TONIGHT/n71-b") and bedrock.endswith(".mp3")


def test_sign_gives_a_link_to_the_key(aws_voice, fake_polly):
    voice.create(TEXT, KEY)
    url = voice.sign(KEY)
    assert KEY in url and ("X-Amz-Expires=3600" in url or "Expires=" in url)
