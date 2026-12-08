"""Settings must load with no environment at all, so the app can start without keys."""

import pytest

from arzi.core.config import DEFAULT_VOICES, Settings

ENV_KEYS = ["SARVAM_API_KEY", "ARZI_VOICE_TE", "ARZI_TRANSLATE_MODEL"]


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    return monkeypatch


def test_defaults_without_any_keys(clean_env: pytest.MonkeyPatch) -> None:
    s = Settings(_env_file=None)
    assert s.sarvam_ready is False


def test_every_model_is_sarvam(clean_env: pytest.MonkeyPatch) -> None:
    s = Settings(_env_file=None)
    assert s.tts_model == "bulbul:v4-flash"
    assert s.translate_model == "sarvam-translate:v1"


def test_each_language_has_its_own_voice(clean_env: pytest.MonkeyPatch) -> None:
    s = Settings(_env_file=None)
    for code, voice in DEFAULT_VOICES.items():
        assert s.voice_for(code) == voice
        assert f"_{code}_" in voice  # a Telugu voice for Telugu, and so on
    assert s.voice_for("xx") == DEFAULT_VOICES["en"]


def test_one_voice_can_be_overridden(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("ARZI_VOICE_TE", "pooja_te_conversation")
    assert Settings(_env_file=None).voice_for("te") == "pooja_te_conversation"


def test_unknown_translate_model_is_rejected(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("ARZI_TRANSLATE_MODEL", "openai/gpt-5")
    with pytest.raises(ValueError):
        Settings(_env_file=None)


def test_the_sarvam_key_turns_on_speech(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("SARVAM_API_KEY", "sk")
    assert Settings(_env_file=None).sarvam_ready is True
