"""Speech-to-speech model options: patient turn-taking for OpenAI, model defaults for Gemini."""

import pytest

from arzi.agent.worker import realtime_options
from arzi.core.config import Settings


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    for key in ["ARZI_REALTIME_MODEL", "ARZI_REALTIME_VOICE", "ARZI_EAGERNESS", "ARZI_REASONING"]:
        monkeypatch.delenv(key, raising=False)
    return Settings(_env_file=None)


def test_openai_realtime_waits_for_meaning_not_silence(settings: Settings) -> None:
    opts = realtime_options(settings, "te")
    assert opts["model"] == "openai/gpt-realtime-2.1"
    assert opts["voice"] == "marin"
    assert opts["turn_detection"].type == "semantic_vad"  # type: ignore[attr-defined]
    assert opts["turn_detection"].eagerness == "low"  # type: ignore[attr-defined]
    assert opts["input_audio_noise_reduction"].type == "near_field"  # type: ignore[attr-defined]
    assert opts["reasoning"].effort == "low"  # type: ignore[attr-defined]


def test_no_separate_transcription_model(settings: Settings) -> None:
    # The realtime model alone hears the caller. None (not "left out") is what switches off
    # LiveKit's default side transcriber.
    opts = realtime_options(settings, "hi")
    assert "input_audio_transcription" in opts
    assert opts["input_audio_transcription"] is None


def test_gemini_keeps_its_own_turn_taking(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARZI_REALTIME_MODEL", "google/gemini-3.8-live")
    monkeypatch.setenv("ARZI_REALTIME_VOICE", "Kore")
    opts = realtime_options(Settings(_env_file=None), "te")
    assert opts == {"model": "google/gemini-3.8-live", "voice": "Kore"}


def test_non_reasoning_openai_model_gets_no_reasoning(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARZI_REALTIME_MODEL", "openai/gpt-realtime-mini")
    assert "reasoning" not in realtime_options(Settings(_env_file=None), "en")
