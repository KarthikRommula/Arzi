"""Application settings.

Every value is optional so the app starts with no ``.env`` and no keys. Everything Arzi uses
runs on LiveKit (the call, the voices and the translation model through LiveKit Inference), so
the only keys are the three LiveKit ones; ``livekit_ready`` says whether they are set.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from the environment and an optional ``.env`` file."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", frozen=True
    )

    livekit_url: str | None = None
    livekit_api_key: str | None = None
    livekit_api_secret: SecretStr | None = None

    # "realtime": one speech-to-speech model: it hears and speaks directly, Telugu included.
    # "inference": separate speech-to-text, LLM and text-to-speech models (all LiveKit Inference).
    voice_provider: Literal["realtime", "inference"] = Field(
        default="realtime", validation_alias="ARZI_VOICE_PROVIDER"
    )
    # openai/gpt-realtime-2.1 (default), openai/gpt-realtime-2.1-mini (cheaper) or
    # google/gemini-3.8-live. The voice must belong to the same family (OpenAI: marin, cedar,
    # coral, sage...; Gemini: Kore, Puck, Aoede...).
    realtime_model: str = Field(
        default="openai/gpt-realtime-2.1", validation_alias="ARZI_REALTIME_MODEL"
    )
    realtime_voice: str = Field(default="marin", validation_alias="ARZI_REALTIME_VOICE")
    # OpenAI semantic turn detection: "low" waits for the speaker to really finish (people
    # pause while thinking), instead of replying on the first silence.
    realtime_eagerness: Literal["low", "medium", "high", "auto"] = Field(
        default="low", validation_alias="ARZI_EAGERNESS"
    )
    realtime_reasoning: Literal["minimal", "low", "medium", "high"] = Field(
        default="low", validation_alias="ARZI_REASONING"
    )
    # Text model: the "inference" pipeline's brain and the letter translation.
    llm_model: str = Field(
        default="google/gemini-3.1-flash-lite", validation_alias="ARZI_LLM_MODEL"
    )
    inference_stt_model: str = "meta/muse-voice-transcribe-1.0"
    inference_tts_model: str = "google/gemini-3.8-flash-lite-tts"
    inference_tts_voice: str = "Kore"
    # Voice for the picture guide and for reading the letter after a call.
    guide_tts_model: str = Field(
        default="google/gemini-3.8-flash-tts", validation_alias="ARZI_GUIDE_TTS_MODEL"
    )
    guide_tts_voice: str = Field(default="Kore", validation_alias="ARZI_GUIDE_TTS_VOICE")
    agent_name: str = "arzi"

    # A live call ends after this many minutes (everything collected is kept). Caps cost.
    session_max_minutes: float = 6.0

    data_dir: Path = Field(default=Path("data"), validation_alias="ARZI_DATA_DIR")

    @property
    def livekit_ready(self) -> bool:
        """True when all three LiveKit values are present."""
        return bool(
            self.livekit_url
            and self.livekit_api_key
            and self.livekit_api_secret
            and self.livekit_api_secret.get_secret_value()
        )


@lru_cache
def get_settings() -> Settings:
    """Process-wide settings instance."""
    return Settings()
