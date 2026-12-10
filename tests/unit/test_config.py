"""Settings must load with no environment at all, so the app can start without keys."""

import pytest

from arzi.core.config import DEFAULT_VOICES, Settings

ENV_KEYS = ["SARVAM_API_KEY", "ARZI_VOICE_TE"]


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


def test_each_language_has_its_own_voice(clean_env: pytest.MonkeyPatch) -> None:
    s = Settings(_env_file=None)
    for code, voice in DEFAULT_VOICES.items():
        assert s.voice_for(code) == voice
        assert f"_{code}_" in voice  # a Telugu voice for Telugu, and so on
    assert s.voice_for("xx") == DEFAULT_VOICES["en"]


def test_one_voice_can_be_overridden(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("ARZI_VOICE_TE", "pooja_te_conversation")
    assert Settings(_env_file=None).voice_for("te") == "pooja_te_conversation"


def test_the_sarvam_key_turns_on_speech(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("SARVAM_API_KEY", "sk")
    assert Settings(_env_file=None).sarvam_ready is True


@pytest.mark.parametrize("version", ["", "  "])
def test_a_calling_agent_not_set_up_yet_does_not_stop_the_app(
    monkeypatch: pytest.MonkeyPatch, version: str
) -> None:
    # GitHub passes a variable nobody has set as an empty one.
    monkeypatch.setenv("SARVAM_CALLER_VERSION", version)
    assert Settings(_env_file=None).sarvam_caller_version is None


def test_the_calling_agents_version_is_read_as_a_number(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SARVAM_CALLER_VERSION", "3")
    assert Settings(_env_file=None).sarvam_caller_version == 3


@pytest.mark.parametrize(("value", "on"), [("", True), ("true", True), ("false", False)])
def test_the_company_portal_is_on_unless_switched_off(
    monkeypatch: pytest.MonkeyPatch, value: str, on: bool
) -> None:
    monkeypatch.setenv("ARZI_COMPANY_PORTAL", value)
    assert Settings(_env_file=None).company_portal is on
