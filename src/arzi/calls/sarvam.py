"""Finished calls from Sarvam's analytics API.

Sarvam's interactions list carries everything a call record needs: length, start and end, the
caller's number, the agent's variables at the end, and the transcript in the caller's language
and in English. Reading it (instead of trusting a webhook body) means a forged webhook cannot
plant data: the webhook only asks the server to read the list now.
"""

import logging
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import aiohttp
from pydantic import BaseModel, Field

from arzi.calls.models import Channel, TranscriptLine
from arzi.calls.phone import normalize_caller
from arzi.core.config import Settings
from arzi.core.exceptions import ProviderError

logger = logging.getLogger(__name__)
TIMEOUT = aiohttp.ClientTimeout(total=20)
# Sarvam's channel_provider for the website (the browser SDK) and for the console's test agent.
WEB_PROVIDER = "realtime"
TEST_PROVIDER = "default"


class Interaction(BaseModel):
    """The fields of one Sarvam interaction that Arzi uses."""

    interaction_id: str
    user_identifier: str | None = None
    user_contact: str | None = None
    duration_in_seconds: float | None = 0
    # What Sarvam itself charged for the call, in rupees: the agent's time (``usage_cost``) and
    # the phone line (``telephony_cost``). Both are 0.0 for the console's free test calls.
    usage_cost: Decimal | None = None
    telephony_cost: Decimal | None = None
    start_datetime: datetime | None = None
    end_datetime: datetime | None = None
    language_name: str | None = None
    channel_direction: str | None = None
    channel_provider: str | None = None
    ended_by: str | None = None
    is_debug_call: int | bool | None = None  # 1 for the Sarvam console's test agent
    agent_variables: dict[str, object] | None = None
    original_transcript: list[dict[str, object]] = Field(default_factory=list)
    translate_transcript: list[dict[str, object]] = Field(default_factory=list)

    def caller(self) -> str | None:
        """The caller's number as the agent saw it, else as the platform recorded it.

        Only a value that is a phone number counts: on the phone line Sarvam puts a hash in
        ``user_identifier`` and the number in ``user_contact``.
        """
        variables = self.agent_variables or {}
        for value in (variables.get("caller_phone"), self.user_identifier, self.user_contact):
            if isinstance(value, str) and normalize_caller(value):
                return value
        return None

    def channel(self) -> Channel | None:
        """Web, telephony (``phone``) or test, from what Sarvam reports; None when it does not say.

        Seen in Sarvam's data: a console test call has ``is_debug_call`` 1 and provider
        ``default``; the website is ``realtime``; the phone line is its telephony provider
        (``vobiz``), so any other provider named is a phone call.
        """
        provider = (self.channel_provider or "").strip().lower()
        if self.is_debug_call or provider == TEST_PROVIDER:
            return "test"
        if provider in ("", "unknown"):
            return None
        return "web" if provider == WEB_PROVIDER else "phone"

    def transcript(self) -> list[TranscriptLine]:
        """Each turn in the caller's language, with the English translation alongside."""
        lines: list[TranscriptLine] = []
        english = self.translate_transcript
        for i, msg in enumerate(self.original_transcript):
            role = "agent" if msg.get("role") in ("agent", "assistant", "bot") else "user"
            text = str(msg.get("text") or "").strip()
            en = str(english[i].get("text") or "").strip() if i < len(english) else ""
            # Sarvam's original line can carry stray newlines the English copy lacks; the same
            # words are not a translation, so they are shown once.
            lines.append(
                TranscriptLine(role=role, text=text, text_en=en if en and en != text else None)
            )
        return lines

    @staticmethod
    def utc(value: datetime | None) -> datetime | None:
        """Sarvam sends UTC without an offset."""
        if value is None:
            return None
        return value if value.tzinfo else value.replace(tzinfo=UTC)


class SarvamAnalytics:
    """Reads finished interactions for the Arzi agent."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def ready(self) -> bool:
        s = self._settings
        return bool(s.sarvam_org_id and s.sarvam_workspace_id and s.sarvam_app_id and self._key())

    def _key(self) -> str | None:
        s = self._settings
        secret = s.sarvam_agents_api_key
        return secret.get_secret_value() if secret else None

    async def recent(self, since: timedelta) -> list[Interaction]:
        """Interactions that ended in the last ``since``, oldest first, with transcripts."""
        s = self._settings
        now = datetime.now(UTC)
        url = (
            f"{s.sarvam_analytics_base}/api/analytics/v1/{s.sarvam_org_id}/"
            f"{s.sarvam_workspace_id}/{s.sarvam_app_id}/interactions"
        )
        params = {
            "start_datetime": (now - since).isoformat(),
            "end_datetime": now.isoformat(),
            "include_transcript": "true",
            "sort_by": "end_datetime",
            "sort_order": "asc",
            "limit": "200",
        }
        headers = {"X-API-Key": self._key() or ""}
        try:
            async with (
                aiohttp.ClientSession(timeout=TIMEOUT) as http,
                http.get(url, params=params, headers=headers) as resp,
            ):
                if resp.status != 200:
                    raise ProviderError(f"analytics failed with status {resp.status}")
                data = await resp.json()
        except (aiohttp.ClientError, TimeoutError) as exc:
            raise ProviderError(f"analytics failed: {exc}") from exc
        items = data.get("items", []) if isinstance(data, dict) else []
        found: list[Interaction] = []
        for item in items:
            try:
                found.append(Interaction.model_validate(item))
            except ValueError:
                logger.warning("skipped an interaction Arzi could not read")
        return [i for i in found if i.end_datetime is not None]
