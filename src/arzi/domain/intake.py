"""The intake state machine.

The voice agent's model proposes facts; this module owns what is stored, what needs a
yes/no confirmation, and which question comes next. Every function returns a new state and
leaves its input unchanged.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from arzi.domain.issues import ALL_FIELDS, FieldSpec, IssueType, fields_for
from arzi.domain.normalize import parse_amount, parse_count, parse_phone

Status = Literal["filled", "unknown", "pending_confirm", "confirmed"]
Value = str | int


class FieldValue(BaseModel):
    """A collected fact and how sure we are about it."""

    value: Value | None = None
    status: Status = "filled"


class IntakeState(BaseModel):
    """Everything Arzi knows about one complaint. Saved on the phone between calls.

    Unknown keys from an older saved copy are ignored, so an old phone never breaks a call.
    """

    model_config = ConfigDict(extra="ignore")

    issue: IssueType | None = None
    language: str = "en"
    letter_language: Literal["en", "hi"] = "en"
    fields: dict[str, FieldValue] = Field(default_factory=dict)
    story: str = ""
    extra_sentences: list[str] = Field(default_factory=list)
    removed_paragraphs: list[str] = Field(default_factory=list)


def _spec(state: IntakeState, key: str) -> FieldSpec | None:
    if state.issue is not None:
        return next((s for s in fields_for(state.issue) if s.key == key), None)
    return ALL_FIELDS.get(key)


def normalize_value(spec: FieldSpec, raw: Value) -> Value | None:
    """Coerce a proposed value to its field's type, or ``None`` if it cannot be trusted."""
    if spec.kind == "amount":
        return raw if isinstance(raw, int) and raw > 0 else parse_amount(str(raw))
    if spec.kind == "phone":
        return parse_phone(str(raw))
    if spec.kind == "count":
        return raw if isinstance(raw, int) and raw > 0 else parse_count(str(raw))
    text = str(raw).strip()
    return text or None


def apply_facts(state: IntakeState, facts: dict[str, Value], *, from_speech: bool) -> IntakeState:
    """Store proposed facts. Every fact heard by speech waits for the user's yes in the
    read-back summary: the model only proposes facts, the user's confirmation authorises them.

    Unknown keys and values that fail to parse are ignored. Restating a value that is
    already confirmed keeps it confirmed; a different value needs confirming again.
    """
    new = state.model_copy(deep=True)
    for key, raw in facts.items():
        spec = _spec(new, key)
        if spec is None or raw is None:
            continue
        value = normalize_value(spec, raw)
        if value is None:
            continue
        old = new.fields.get(key)
        if old is not None and old.status == "confirmed" and old.value == value:
            continue
        new.fields[key] = FieldValue(
            value=value, status="pending_confirm" if from_speech else "filled"
        )
    return new


def can_skip(state: IntakeState, key: str) -> bool:
    """False for the mandatory facts (name, phone) that identify the sender."""
    spec = _spec(state, key)
    return spec is None or spec.skippable


def mark_unknown(state: IntakeState, key: str) -> IntakeState:
    """Record that the user does not know (or skipped) a fact. It is never asked again.
    Mandatory facts are refused: the state is returned unchanged, so they are asked again."""
    new = state.model_copy(deep=True)
    if can_skip(state, key):
        new.fields[key] = FieldValue(value=None, status="unknown")
    return new


def confirm(state: IntakeState, key: str, *, ok: bool) -> IntakeState:
    """Apply the user's yes/no. A "no" clears the value so the question is asked again."""
    new = state.model_copy(deep=True)
    current = new.fields.get(key)
    if current is None or current.value is None:
        return new
    if ok:
        current.status = "confirmed"
    else:
        del new.fields[key]
    return new


def pending_confirmations(state: IntakeState) -> list[str]:
    """Fields waiting for a yes/no, in question order."""
    return [
        s.key
        for s in fields_for(state.issue)
        if (fv := state.fields.get(s.key)) is not None and fv.status == "pending_confirm"
    ]


def _settled(state: IntakeState, key: str) -> bool:
    fv = state.fields.get(key)
    return fv is not None and (fv.status == "unknown" or fv.value is not None)


def next_field(state: IntakeState) -> str | None:
    """The next required fact to ask for. Optional facts are never asked (shorter calls)."""
    return next(
        (s.key for s in fields_for(state.issue) if s.required and not _settled(state, s.key)),
        None,
    )


def is_complete(state: IntakeState) -> bool:
    """True when every required fact is filled or unknown and nothing awaits confirmation."""
    if state.issue is None:
        return False
    required_done = all(_settled(state, s.key) for s in fields_for(state.issue) if s.required)
    return required_done and not pending_confirmations(state)


def known_facts(state: IntakeState) -> dict[str, Value]:
    """Facts that may go into the letter: filled or confirmed values only."""
    return {
        key: fv.value
        for key, fv in state.fields.items()
        if fv.value is not None and fv.status in ("filled", "confirmed")
    }
