"""Application settings.

Every value is optional so the app starts with no ``.env`` and no keys. The voice agent runs
on Sarvam's hosted platform; this app answers its tools, keeps every call, and serves the
website. Without DynamoDB settings, calls are kept in memory.
"""

from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# One Bulbul v4 Flash narration voice per language: calm and measured, for the website's guide
# and for reading a letter aloud (Telugu is Kavitha, the voice Arzi uses on calls).
DEFAULT_VOICES: dict[str, str] = {
    "en": "simran_en_narration",
    "hi": "simran_hi_narration",
    "te": "kavitha_te_narration",
    "ta": "gokul_ta_narration",
    "kn": "chaitra_kn_narration",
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

    data_dir: Path = Field(default=Path("data"), validation_alias="ARZI_DATA_DIR")

    # The Sarvam-hosted agent. The Voice Agents API key (dashboard: Voice Agents, Settings, API
    # Key; sent as X-API-Key) signs website calls and reads finished calls. It is a different
    # key from SARVAM_API_KEY, which only the model APIs (text-to-speech) accept.
    sarvam_app_id: str | None = None
    sarvam_org_id: str | None = None
    sarvam_workspace_id: str | None = None
    sarvam_agents_api_key: SecretStr | None = None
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
    # The AWS profile to sign in with on a laptop (an SSO profile, e.g. intellioai-prod). Read
    # from .env, so `uv run arzi-web` needs nothing else. Unset in the cloud, where the server's
    # own key pair (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY) is used.
    aws_profile: str | None = Field(default=None, validation_alias="AWS_PROFILE")

    # Sarvam's model APIs used outside a call, per 1,000 characters (pay as you go, before GST).
    price_tts_1k_chars: Decimal = Field(
        default=Decimal("2.00"), ge=0, validation_alias="ARZI_PRICE_TTS_1K_CHARS"
    )
    price_transliterate_1k_chars: Decimal = Field(
        default=Decimal("2.00"), ge=0, validation_alias="ARZI_PRICE_TRANSLITERATE_1K_CHARS"
    )
    # Fast2SMS (the "your letter is ready" SMS): its Dev API key also reads what each SMS cost,
    # for the Admin portal's receipt. Without it the receipt has no SMS line.
    fast2sms_api_key: SecretStr | None = None
    # Fixed fees, each taken in full on its charge day (the Admin portal counts it in the period
    # that holds that day): the Sarvam phone number's rent every month from the day it was
    # rented, and the arzi.online domain every year from the day it was bought.
    number_rent_month: Decimal = Field(
        default=Decimal("59.00"), ge=0, validation_alias="ARZI_NUMBER_RENT_MONTH"
    )
    # Where "everything spent so far" starts: the first day Arzi had any cost (AWS began on 4 Dec).
    spending_since: date = Field(default=date(2026, 12, 1), validation_alias="ARZI_SPENDING_SINCE")
    number_since: date = Field(default=date(2026, 12, 8), validation_alias="ARZI_NUMBER_SINCE")
    domain_since: date = Field(default=date(2026, 12, 7), validation_alias="ARZI_DOMAIN_SINCE")
    domain_year: Decimal = Field(
        default=Decimal("109.19"), ge=0, validation_alias="ARZI_DOMAIN_YEAR"
    )
    # Arzi's AWS bill on the Admin portal: read from Cost Explorer for resources carrying the
    # cost-allocation tag below, and shown in rupees at ARZI_USD_INR (set it to today's rate).
    aws_costs: bool = Field(default=False, validation_alias="ARZI_AWS_COSTS")
    aws_cost_tag_key: str = Field(default="project", validation_alias="ARZI_AWS_COST_TAG_KEY")
    aws_cost_tag_value: str = Field(default="arzi", validation_alias="ARZI_AWS_COST_TAG_VALUE")
    usd_inr: Decimal = Field(default=Decimal("95.00"), gt=0, validation_alias="ARZI_USD_INR")
    # Arzi's public phone line, shown on the dashboard (a public number, not a secret).
    helpline: str = Field(default="+918064274500", validation_alias="ARZI_HELPLINE")

    # Each portal opens with its own password; without one it stays closed. Locally from .env, in
    # the cloud from the GitHub secrets of the same names.
    admin_password: SecretStr | None = Field(default=None, validation_alias="ARZI_ADMIN_PASSWORD")
    company_password: SecretStr | None = Field(
        default=None, validation_alias="ARZI_COMPANY_PASSWORD"
    )

    # The company whose employee helpline the phone line is, and its portal (/company).
    # Switched off, phone calls are ordinary Arzi calls.
    company_portal: bool = Field(default=True, validation_alias="ARZI_COMPANY_PORTAL")
    company_id: str = Field(default="sitara", validation_alias="ARZI_COMPANY_ID")
    company_name: str = Field(default="Sitara Constructions", validation_alias="ARZI_COMPANY_NAME")
    # Calls to workers: the second Sarvam agent, its committed version, and the phone connection.
    sarvam_caller_app_id: str | None = None
    sarvam_caller_version: int | None = None
    sarvam_connection_id: str | None = None
    # Where Sarvam reports how a call to a worker ended.
    public_url: str = Field(default="https://arzi.online", validation_alias="ARZI_PUBLIC_URL")
    # The Sarvam text model that reviews complaints.
    review_model: str = Field(default="sarvam-105b", validation_alias="ARZI_REVIEW_MODEL")

    # An open call older than this is treated as finished.
    open_call_minutes: int = 30

    @property
    def sarvam_ready(self) -> bool:
        """True when the Sarvam key is present."""
        return bool(self.sarvam_api_key and self.sarvam_api_key.get_secret_value())

    @field_validator("company_portal", mode="before")
    @classmethod
    def _portal_left_blank(cls, value: object) -> object:
        return True if isinstance(value, str) and not value.strip() else value

    @field_validator("sarvam_caller_version", mode="before")
    @classmethod
    def _no_version_yet(cls, value: object) -> object:
        """A deploy setting nobody has filled in arrives empty: that is not set up, not an error."""
        return None if isinstance(value, str) and not value.strip() else value

    @property
    def caller_ready(self) -> bool:
        """True when Arzi can call workers for the company."""
        key = self.sarvam_agents_api_key
        return bool(
            key
            and key.get_secret_value()
            and self.sarvam_org_id
            and self.sarvam_workspace_id
            and self.sarvam_caller_app_id
            and self.sarvam_caller_version
            and self.sarvam_connection_id
        )

    def aws_session(self) -> Any:
        """A boto3 session: the AWS profile when one is set (a laptop), otherwise AWS's own
        lookup (in the cloud, the server's key pair). boto3 is imported here, so the app starts
        without AWS libraries being touched."""
        import boto3

        return boto3.Session(profile_name=self.aws_profile or None, region_name=self.aws_region)

    @property
    def web_call_ready(self) -> bool:
        """True when the website can start a call with the Sarvam agent."""
        key = self.sarvam_agents_api_key
        return bool(self.sarvam_app_id and key and key.get_secret_value())

    def voice_for(self, lang: str) -> str:
        """The Bulbul voice for a language code such as "te" (English voice as a fallback)."""
        return str(getattr(self, f"voice_{lang}", self.voice_en))


@lru_cache
def get_settings() -> Settings:
    """Process-wide settings instance."""
    return Settings()
