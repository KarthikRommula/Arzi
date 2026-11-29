"""Settings must load with no environment at all, so the app can start without keys."""

import pytest

from arzi.core.config import Settings

ENV_KEYS = [
    "LIVEKIT_URL",
    "LIVEKIT_API_KEY",
    "LIVEKIT_API_SECRET",
    "ARZI_VOICE_PROVIDER",
    "ARZI_REALTIME_MODEL",
    "ARZI_REALTIME_VOICE",
]


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    return monkeypatch


def test_defaults_without_any_keys(clean_env: pytest.MonkeyPatch) -> None:
    s = Settings(_env_file=None)
    assert s.livekit_ready is False
    assert s.session_max_minutes == 6


def test_voice_provider_defaults_to_realtime(clean_env: pytest.MonkeyPatch) -> None:
    s = Settings(_env_file=None)
    assert s.voice_provider == "realtime"
    assert s.realtime_model == "openai/gpt-realtime-2.1"
    assert s.realtime_voice == "marin"


def test_only_livekit_models_are_configured(clean_env: pytest.MonkeyPatch) -> None:
    s = Settings(_env_file=None)
    for model in (s.realtime_model, s.llm_model, s.guide_tts_model, s.inference_tts_model):
        assert model.split("/")[0] in {"openai", "google", "meta"}
    assert not any("sarvam" in name for name in Settings.model_fields)


def test_unknown_voice_provider_is_rejected(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("ARZI_VOICE_PROVIDER", "sarvam")
    with pytest.raises(ValueError):
        Settings(_env_file=None)


def test_livekit_ready_needs_all_three(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("LIVEKIT_URL", "wss://x.livekit.cloud")
    clean_env.setenv("LIVEKIT_API_KEY", "k")
    assert Settings(_env_file=None).livekit_ready is False
    clean_env.setenv("LIVEKIT_API_SECRET", "s")
    assert Settings(_env_file=None).livekit_ready is True
