"""What is stored about each call and each caller."""

import math
import secrets
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from arzi.core.config import Settings
from arzi.domain.intake import IntakeState

# Where a call came from: "web" (the website, in a browser), "phone" (telephony: the phone line)
# or "test" (the Sarvam console's test agent). Only telephony pays for the phone line.
Channel = Literal["phone", "web", "test"]
Outcome = Literal["letter_created", "details_collected", "dropped"]


class CallCost(BaseModel):
    """Rupees, worked out from the call length and Sarvam's published prices."""

    agent: Decimal = Decimal("0")
    phone: Decimal = Decimal("0")
    total: Decimal = Decimal("0")


def call_cost(seconds: int, channel: Channel, settings: Settings) -> CallCost:
    """Agent time is billed per started minute; a phone line per started 30 seconds."""
    seconds = max(0, seconds)
    agent = settings.price_agent_minute * math.ceil(seconds / 60)
    phone = settings.price_phone_30s * math.ceil(seconds / 30) if channel == "phone" else Decimal(0)
    return CallCost(agent=agent, phone=phone, total=agent + phone)


class TranscriptLine(BaseModel):
    """One turn of the conversation."""

    role: Literal["user", "agent"]
    text: str
    text_en: str | None = None  # the English translation, when the turn was in another language


def new_call_id() -> str:
    """A short, unguessable call id such as ``c_3f9a1b2c4d5e``."""
    return f"c_{secrets.token_hex(6)}"


def new_caller_id() -> str:
    """A short, unguessable caller id such as ``u_7d2c9e41a0b3``: it names a caller in History's
    addresses so their phone number never appears in a URL, a log or the browser's history."""
    return f"u_{secrets.token_hex(6)}"


class CallRecord(BaseModel):
    """One call: in progress until ``ended_at`` is set."""

    call_id: str = Field(default_factory=new_call_id)
    phone: str
    channel: Channel
    started_at: datetime
    updated_at: datetime
    ended_at: datetime | None = None
    seconds: int | None = None
    cost: CallCost | None = None
    language: str | None = None
    issue: str | None = None
    outcome: Outcome | None = None
    interaction_id: str | None = None
    state: IntakeState = Field(default_factory=IntakeState)
    letter: dict[str, object] | None = None
    transcript: list[TranscriptLine] = Field(default_factory=list)

    @property
    def is_open(self) -> bool:
        return self.ended_at is None


class UserSummary(BaseModel):
    """One row of the Users table."""

    phone: str
    caller_id: str = Field(default_factory=new_caller_id)
    first_call_at: datetime
    last_call_at: datetime
    calls: int = 0
    total_cost: Decimal = Decimal("0")
