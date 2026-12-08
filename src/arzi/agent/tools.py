"""The six tools the Sarvam agent calls, as request models.

The model fills these arguments from the conversation. It may send ``""`` for anything it did
not hear and ``"true"``/``"false"`` as text, so every model is lenient: empty strings become
``None`` and Booleans and numbers are parsed from text.
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, field_validator

from arzi.domain.issues import ALL_FIELDS

FACT_NAMES: tuple[str, ...] = tuple(sorted(ALL_FIELDS))


class ToolIn(BaseModel):
    """Every tool request carries the caller's number: the ``caller_phone`` agent variable (set
    by the website) and Sarvam's call-context "User Identifier" (the caller's number on a phone
    call, the typed number on the website). Either one is enough."""

    model_config = ConfigDict(extra="ignore")

    caller_phone: str | None = None
    user_identifier: str | None = None

    def caller_candidates(self) -> tuple[str | None, str | None]:
        return self.caller_phone, self.user_identifier

    @field_validator("*", mode="before")
    @classmethod
    def _blank_is_none(cls, value: Any) -> Any:
        if isinstance(value, str) and value.strip() in ("", "null", "None"):
            return None
        return value


class RecordFactsIn(ToolIn):
    """Facts the caller mentioned. Each fact is its own optional field."""

    model_config = ConfigDict(extra="allow")

    issue: str | None = None
    story: str | None = None

    def facts(self) -> dict[str, str]:
        """The facts that were actually given, by name."""
        raw = {**(self.model_extra or {})}
        return {
            k: str(v).strip()
            for k, v in raw.items()
            if k in ALL_FIELDS and v is not None and str(v).strip()
        }


class ConfirmIn(ToolIn):
    """The caller's yes or no to the read-back."""

    correct: bool | None = None
    wrong_fields: str | None = None

    def wrong(self) -> list[str]:
        text = (self.wrong_fields or "").replace(";", ",")
        return [f.strip().lower().replace(" ", "_") for f in text.split(",") if f.strip()]


class UnknownIn(ToolIn):
    """The caller does not know a fact or wants to skip it."""

    field: str | None = None


class CreateLetterIn(ToolIn):
    """Write the letter, in English or Hindi."""

    letter_language: Literal["en", "hi"] = "en"

    @field_validator("letter_language", mode="before")
    @classmethod
    def _default_language(cls, value: Any) -> Any:
        return value if value in ("en", "hi") else "en"


class EditIn(ToolIn):
    """One change to the letter."""

    kind: str | None = None
    field: str | None = None
    value: str | None = None
    paragraph_number: int | None = None
    text: str | None = None

    @field_validator("paragraph_number", mode="before")
    @classmethod
    def _whole_number(cls, value: Any) -> Any:
        try:
            return int(float(value)) if value is not None else None
        except TypeError, ValueError:
            return None


class ReadLetterIn(ToolIn):
    """Read the letter aloud."""


TOOLS: dict[str, type[ToolIn]] = {
    "record_facts": RecordFactsIn,
    "confirm_details": ConfirmIn,
    "mark_unknown": UnknownIn,
    "create_letter": CreateLetterIn,
    "edit_letter": EditIn,
    "read_letter": ReadLetterIn,
}
