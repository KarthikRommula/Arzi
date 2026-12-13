"""The intake state machine.

The voice agent's model proposes facts; this module owns what is stored, what needs a
yes/no confirmation, and which question comes next. Every function returns a new state and
leaves its input unchanged.

Money is worked out here, never by the model: an underpaid worker's total is (agreed - paid) x
months, and unpaid wages given as a monthly salary are salary x months (``derive_amount``).
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from arzi.domain.issues import ALL_FIELDS, FieldSpec, IssueType, fields_for
from arzi.domain.normalize import parse_amount, parse_count, parse_phone

# filled: given outside speech (a correction to the written letter, the call's own number);
# on_record: from the company itself (the helpline's company, the employee list), never asked or
# read back, and not the caller's yes; pending_confirm: heard, waiting for the read-back's yes.
Status = Literal["filled", "on_record", "unknown", "pending_confirm", "confirmed"]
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


def apply_facts(
    state: IntakeState,
    facts: dict[str, Value],
    *,
    from_speech: bool,
    on_record: bool = False,
) -> IntakeState:
    """Store proposed facts. Every fact heard by speech waits for the user's yes in the
    read-back summary: the model only proposes facts, the user's confirmation authorises them.
    ``on_record`` marks facts that come from the company itself (see ``Status``).

    Unknown keys and values that fail to parse are ignored, and so is an amount Arzi works out
    itself. Restating a value that is already confirmed or on record keeps it so; a different
    value needs confirming again.
    """
    new = state.model_copy(deep=True)
    for key, raw in facts.items():
        spec = _spec(new, key)
        if spec is None or raw is None or (key == "amount" and _always_derived(new)):
            continue
        value = normalize_value(spec, raw)
        if value is None:
            continue
        old = new.fields.get(key)
        if old is not None and old.status in ("confirmed", "on_record") and old.value == value:
            continue
        if old is not None and old.status == "on_record" and _names_part_of(value, old.value):
            continue  # "Sitara" for "Sitara Constructions": the full name on record stays
        status: Status = (
            "pending_confirm" if from_speech else "on_record" if on_record else "filled"
        )
        new.fields[key] = FieldValue(value=value, status=status)
    _derive_amount(new)
    return new


# What a worked-out amount is made from, per kind of complaint.
_AMOUNT_FROM: dict[IssueType, tuple[str, ...]] = {
    IssueType.UNDERPAID: ("agreed_salary", "paid_salary", "period"),
    IssueType.UNPAID_WAGES: ("monthly_salary", "period"),
}


def _words(text: str) -> list[str]:
    return [w for w in "".join(ch if ch.isalnum() else " " for ch in text.casefold()).split() if w]


def _names_part_of(said: Value, on_record: Value | None) -> bool:
    """True when what was said only repeats part of a name on record ("Sitara" or "sitara
    constructions" for "Sitara Constructions"), so it adds nothing and changes nothing."""
    if not isinstance(said, str) or not isinstance(on_record, str):
        return False
    part, whole = _words(said), _words(on_record)
    return bool(part) and all(w in whole for w in part)


def _number(state: IntakeState, key: str) -> int | None:
    fv = state.fields.get(key)
    return fv.value if fv is not None and isinstance(fv.value, int) else None


def _always_derived(state: IntakeState) -> bool:
    """An underpaid worker's total is only ever worked out, never taken as said."""
    return state.issue is IssueType.UNDERPAID


def amount_is_derived(state: IntakeState) -> bool:
    """True when Arzi works out the amount rather than asking for it."""
    return _always_derived(state) or (
        state.issue is IssueType.UNPAID_WAGES and _number(state, "monthly_salary") is not None
    )


def salary_inputs(state: IntakeState) -> list[str]:
    """The salaries a worked-out amount comes from: asked again when the caller says the total
    is wrong (the months are read back on their own)."""
    if state.issue is None or not amount_is_derived(state):
        return []
    keys = _AMOUNT_FROM.get(state.issue, ())
    return [k for k in keys if k != "period" and k in state.fields]


def no_shortfall(state: IntakeState) -> bool:
    """An underpaid worker whose pay is not less than what was agreed: the two salaries were
    misheard or swapped, so both are asked again."""
    agreed, paid = _number(state, "agreed_salary"), _number(state, "paid_salary")
    if state.issue is not IssueType.UNDERPAID or agreed is None or paid is None:
        return False
    return paid >= agreed


def _total(state: IntakeState) -> int | None:
    """The amount the facts add up to, or ``None`` while any of them is missing."""
    months = _number(state, "period")
    if months is None:
        return None
    if state.issue is IssueType.UNDERPAID:
        agreed, paid = _number(state, "agreed_salary"), _number(state, "paid_salary")
        if agreed is None or paid is None or paid >= agreed:
            return None
        return (agreed - paid) * months
    monthly = _number(state, "monthly_salary")
    return None if monthly is None else monthly * months


def _derive_amount(state: IntakeState) -> None:
    """Work out the amount, in place, from the facts it is made of. It needs the same yes as
    they do: waiting while any of them waits, confirmed once one of them was said and all are
    settled."""
    if state.issue is None or not amount_is_derived(state):
        return
    total = _total(state)
    if total is None:
        if _always_derived(state):
            state.fields.pop("amount", None)
        return
    statuses = {state.fields[k].status for k in _AMOUNT_FROM[state.issue]}
    status: Status = (
        "pending_confirm"
        if "pending_confirm" in statuses
        else "confirmed"
        if "confirmed" in statuses
        else "filled"
    )
    old = state.fields.get("amount")
    if (
        old is not None
        and old.value == total
        and old.status == "confirmed"
        and status != "pending_confirm"
    ):
        return
    state.fields["amount"] = FieldValue(value=total, status=status)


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
    _derive_amount(new)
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
        if fv.value is not None and fv.status in ("filled", "on_record", "confirmed")
    }
