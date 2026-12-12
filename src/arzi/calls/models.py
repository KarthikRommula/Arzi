"""What is stored about each call and each caller."""

import secrets
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from arzi.domain.intake import IntakeState

# Where a call came from: "web" (the website, in a browser), "phone" (telephony: the phone line)
# or "test" (the Sarvam console's test agent). Only telephony pays for the phone line.
Channel = Literal["phone", "web", "test"]
Outcome = Literal["letter_created", "details_collected", "dropped"]


class CallCost(BaseModel):
    """Rupees, exactly as Sarvam charged the call."""

    agent: Decimal = Decimal("0")
    phone: Decimal = Decimal("0")
    total: Decimal = Decimal("0")


def billed_cost(usage: Decimal | None, telephony: Decimal | None) -> CallCost | None:
    """What Sarvam charged for the call: ``usage`` is the agent's time, ``telephony`` the phone
    line. Arzi has no price list of its own: a call Sarvam gave no figure for has no cost."""
    if usage is None:
        return None
    phone = telephony or Decimal(0)
    return CallCost(agent=usage, phone=phone, total=usage + phone)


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
    # The company whose helpline was called, and the complaint the letter became. Such a call is
    # shown only in the company's portal, never in the public History or My letters.
    company: str | None = None
    complaint_id: str | None = None
    # On a company's helpline: the employee the caller's number belongs to, whether Suno has
    # asked if it is them ("pending" until it has) and their answer, and whether they agreed to
    # share their name and details (None: not asked, which counts as private).
    employee_id: str | None = None
    identity_check: Literal["pending", "asked", "yes", "no"] | None = None
    identity_asks: int = 0  # replies that asked "Am I speaking with ...?" without an answer yet
    share: bool | None = None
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


UsageKind = Literal["tts", "transliterate"]


class DayUsage(BaseModel):
    """The characters one day sent to Sarvam's model APIs outside a call (India's day)."""

    day: date
    tts: int = 0  # Bulbul speech: the website's guide and Listen
    transliterate: int = 0  # names and places in English letters
