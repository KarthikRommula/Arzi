"""Finished calls from Sarvam's analytics API.

Sarvam's interactions list carries everything a call record needs: length, start and end, the
caller's number, the agent's variables at the end, and the transcript in the caller's language
and in English. Reading it (instead of trusting a webhook body) means a forged webhook cannot
plant data: the webhook only asks the server to read the list now.
"""

import logging
from datetime import UTC, datetime, timedelta

import aiohttp
from pydantic import BaseModel, Field

from arzi.calls.models import TranscriptLine
from arzi.core.config import Settings
from arzi.core.exceptions import ProviderError

logger = logging.getLogger(__name__)
TIMEOUT = aiohttp.ClientTimeout(total=20)


class Interaction(BaseModel):
    """The fields of one Sarvam interaction that Arzi uses."""

    interaction_id: str
    user_identifier: str | None = None
    user_contact: str | None = None
    duration_in_seconds: float | None = 0
    start_datetime: datetime | None = None
    end_datetime: datetime | None = None
    language_name: str | None = None
    channel_direction: str | None = None
    channel_provider: str | None = None
    ended_by: str | None = None
    agent_variables: dict[str, object] | None = None
    original_transcript: list[dict[str, object]] = Field(default_factory=list)
    translate_transcript: list[dict[str, object]] = Field(default_factory=list)

    def caller(self) -> str | None:
        """The caller's number as the agent saw it, else as the platform recorded it."""
        variables = self.agent_variables or {}
        for value in (variables.get("caller_phone"), self.user_identifier, self.user_contact):
            if isinstance(value, str) and value.strip():
                return value
        return None

    def transcript(self) -> list[TranscriptLine]:
        """Each turn in the caller's language, with the English translation alongside."""
        lines: list[TranscriptLine] = []
        english = self.translate_transcript
        for i, msg in enumerate(self.original_transcript):
            role = "agent" if msg.get("role") in ("agent", "assistant", "bot") else "user"
            en = english[i].get("text") if i < len(english) else None
            lines.append(
                TranscriptLine(
                    role=role,
                    text=str(msg.get("text") or ""),
                    text_en=str(en) if en and en != msg.get("text") else None,
                )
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
        secret = s.sarvam_analytics_key or s.sarvam_api_key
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
