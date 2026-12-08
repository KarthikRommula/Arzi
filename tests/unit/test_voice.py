"""Speech for the website's guide: Bulbul v4 Flash over Sarvam's REST API."""

import base64

import pytest

from arzi.core.config import Settings
from arzi.core.exceptions import KeyNotSetError, ProviderError
from arzi.services import sarvam_voice
from arzi.services.sarvam_voice import sarvam_code, synthesize


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    monkeypatch.delenv("ARZI_VOICE_TE", raising=False)
    return Settings(_env_file=None)


def test_language_codes_fall_back_to_english() -> None:
    assert sarvam_code("te") == "te-IN"
    assert sarvam_code("xx") == "en-IN"


async def test_speaks_with_the_languages_voice(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[dict[str, object]] = []

    async def fake_request(payload: dict[str, object], key: str) -> dict[str, object]:
        sent.append(payload)
        return {"audios": [base64.b64encode(b"RIFFwav").decode()]}

    monkeypatch.setattr(sarvam_voice, "_request", fake_request)
    audio = await synthesize("నమస్తే", "te", settings)
    assert audio == b"RIFFwav"
    assert sent[0]["language_code"] == "te-IN"
    assert sent[0]["speaker"] == settings.voice_for("te")
    assert sent[0]["model"] == "bulbul:v4-flash"


async def test_a_reply_without_audio_is_a_provider_error(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_request(payload: dict[str, object], key: str) -> dict[str, object]:
        return {"audios": []}

    monkeypatch.setattr(sarvam_voice, "_request", fake_request)
    with pytest.raises(ProviderError):
        await synthesize("hello", "en", settings)


async def test_no_key_says_key_not_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    with pytest.raises(KeyNotSetError):
        await synthesize("hello", "en", Settings(_env_file=None))
