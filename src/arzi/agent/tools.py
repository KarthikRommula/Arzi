"""The ten tools the Sarvam agent calls, as request models (``identify_caller`` runs by itself as
each call starts; the agent chooses the others).

The model fills these arguments from the conversation. It may send ``""`` for anything it did
not hear and ``"true"``/``"false"`` as text, so every model is lenient: empty strings become
``None`` and Booleans and numbers are parsed from text.
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, field_validator

from arzi.domain.issues import ALL_FIELDS

FACT_NAMES: tuple[str, ...] = tuple(sorted(ALL_FIELDS))

# What the model writes for a detail it did not hear: as good as blank, so it is still asked.
_NOT_SAID = frozenset(
    {
        "-",
        "n/a",
        "na",
        "nil",
        "null",
        "unknown",
        "not known",
        "not mentioned",
        "not provided",
        "not given",
        "not specified",
        "not stated",
        "not said",
        "not available",
        "not applicable",
    }
)
# What the caller says for a detail they do not have: skipped, where it may be.
_NONE = frozenset(
    {
        "no",
        "none",
        "no id",
        "don't know",
        "i don't know",
        "do not know",
        "don't have",
        "i don't have",
        "don't have one",
        "i don't have one",
        "do not have one",
        "i do not have one",
        "don't have it",
        "i don't have it",
    }
)

# A word for "the company" is not its name: "My company promised me ..." once came as employer
# "company" and replaced the helpline's company on record.
_NOT_A_NAME = frozenset(
    {
        "company",
        "my company",
        "the company",
        "our company",
        "employer",
        "my employer",
        "the employer",
        "office",
        "my office",
        "the office",
    }
)
_NAMED = frozenset({"employer", "against", "pension_office"})


def _plain(text: object) -> str:
    return " ".join(str(text).replace("\u2019", "'").casefold().split()).strip(" .!") or "-"


def is_no_answer(text: object) -> bool:
    """True for a value that is not one, such as "not mentioned": never to be put in a letter."""
    return _plain(text) in _NOT_SAID | _NONE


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
            if k in ALL_FIELDS
            and v is not None
            and not is_no_answer(v)
            and not (k in _NAMED and _plain(v) in _NOT_A_NAME)
        }

    def without(self) -> list[str]:
        """The facts the caller said they do not have."""
        raw = self.model_extra or {}
        return [k for k, v in raw.items() if k in ALL_FIELDS and v and _plain(v) in _NONE]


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


class CheckStatusIn(ToolIn):
    """What has happened to a complaint made earlier. Without a number, the caller's own."""

    complaint_number: str | None = None
    name: str | None = None


class IdentifyCallerIn(ToolIn):
    """Run by Sarvam as the call starts, before anyone speaks: whose number is calling."""


class ConfirmIdentityIn(ToolIn):
    """The caller's answer to "Am I speaking with ...?". Anything but a clear yes is no."""

    is_them: bool | None = None


class SetPrivacyIn(ToolIn):
    """The caller's answer to whether their name and details may be shared with the company.
    Anything but a clear yes keeps them private."""

    share: bool | None = None


TOOLS: dict[str, type[ToolIn]] = {
    "record_facts": RecordFactsIn,
    "confirm_details": ConfirmIn,
    "mark_unknown": UnknownIn,
    "create_letter": CreateLetterIn,
    "edit_letter": EditIn,
    "read_letter": ReadLetterIn,
    "check_status": CheckStatusIn,
    "identify_caller": IdentifyCallerIn,
    "confirm_identity": ConfirmIdentityIn,
    "set_privacy": SetPrivacyIn,
}
