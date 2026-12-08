"""Application settings.

Every value is optional so the app starts with no ``.env`` and no keys. The voice agent runs
on Sarvam's hosted platform; this app answers its tools, keeps every call, and serves the
website. Without DynamoDB settings, calls are kept in memory.
"""

from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# One Bulbul v4 Flash voice per language: a warm, conversational persona where Sarvam has one.
# Tamil has no conversational persona yet, so it uses the calmest narration voice.
DEFAULT_VOICES: dict[str, str] = {
    "en": "simran_en_conversation",
    "hi": "simran_hi_conversation",
    "te": "kavitha_te_conversation",
    "ta": "gokul_ta_narration",
    "kn": "chaitra_kn_conversation",
    "mr": "ishita_mr_conversational",
    "bn": "roopa_bn_conversational",
}


class Settings(BaseSettings):
    """Runtime configuration loaded from the environment and an optional ``.env`` file."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", frozen=True
    )

    sarvam_api_key: SecretStr | None = None

    # Voices: Bulbul v4 Flash. Override one language with e.g. ARZI_VOICE_TE.
    tts_model: Literal["bulbul:v4-flash"] = "bulbul:v4-flash"
    tts_pace: float = Field(default=0.95, ge=0.5, le=2.0, validation_alias="ARZI_TTS_PACE")
    voice_en: str = Field(default=DEFAULT_VOICES["en"], validation_alias="ARZI_VOICE_EN")
    voice_hi: str = Field(default=DEFAULT_VOICES["hi"], validation_alias="ARZI_VOICE_HI")
    voice_te: str = Field(default=DEFAULT_VOICES["te"], validation_alias="ARZI_VOICE_TE")
    voice_ta: str = Field(default=DEFAULT_VOICES["ta"], validation_alias="ARZI_VOICE_TA")
    voice_kn: str = Field(default=DEFAULT_VOICES["kn"], validation_alias="ARZI_VOICE_KN")
    voice_mr: str = Field(default=DEFAULT_VOICES["mr"], validation_alias="ARZI_VOICE_MR")
    voice_bn: str = Field(default=DEFAULT_VOICES["bn"], validation_alias="ARZI_VOICE_BN")

    # Letter translation (formal register, numbers kept as digits).
    translate_model: Literal["sarvam-translate:v1", "mayura:v1"] = Field(
        default="sarvam-translate:v1", validation_alias="ARZI_TRANSLATE_MODEL"
    )

    data_dir: Path = Field(default=Path("data"), validation_alias="ARZI_DATA_DIR")

    # The Sarvam-hosted agent. Finished calls are read from Sarvam's analytics API (falls back
    # to the API key).
    sarvam_app_id: str | None = None
    sarvam_org_id: str | None = None
    sarvam_workspace_id: str | None = None
    sarvam_analytics_key: SecretStr | None = None
    sarvam_analytics_base: str = "https://apps.sarvam.ai"
    # Sarvam's published addresses for tool calls: only requests from them reach the tools.
    sarvam_tool_ips: list[str] = Field(
        default=["4.213.167.70", "35.154.84.150"], validation_alias="ARZI_SARVAM_TOOL_IPS"
    )

    # Call history: DynamoDB. A local endpoint (DynamoDB Local) or AWS credentials turn it on.
    dynamodb_table: str = Field(default="arzi-calls", validation_alias="ARZI_DYNAMODB_TABLE")
    dynamodb_endpoint: str | None = Field(default=None, validation_alias="ARZI_DYNAMODB_ENDPOINT")
    aws_region: str = Field(default="ap-south-1", validation_alias="AWS_REGION")
    use_dynamodb: bool = Field(default=False, validation_alias="ARZI_USE_DYNAMODB")

    # Sarvam's published prices (rupees), so every call's cost can be explained.
    price_agent_minute: Decimal = Field(
        default=Decimal("3.50"), validation_alias="ARZI_PRICE_AGENT_MINUTE"
    )
    price_phone_30s: Decimal = Field(
        default=Decimal("0.20"), validation_alias="ARZI_PRICE_PHONE_30S"
    )
    # An open call older than this is treated as finished.
    open_call_minutes: int = 30

    @property
    def sarvam_ready(self) -> bool:
        """True when the Sarvam key is present."""
        return bool(self.sarvam_api_key and self.sarvam_api_key.get_secret_value())

    @property
    def web_call_ready(self) -> bool:
        """True when the website can start a call with the Sarvam agent."""
        return self.sarvam_ready and bool(self.sarvam_app_id)

    def voice_for(self, lang: str) -> str:
        """The Bulbul voice for a language code such as "te" (English voice as a fallback)."""
        return str(getattr(self, f"voice_{lang}", self.voice_en))


@lru_cache
def get_settings() -> Settings:
    """Process-wide settings instance."""
    return Settings()
