"""Complaint types and the facts Arzi needs for each one.

The order of each list is the order Arzi asks in and reads facts back in. ``required`` facts
are asked, and must be filled or marked unknown ("I don't have one", "skip") before the letter
is drafted; optional ones are never asked, only kept when the user says them. Name and phone
number are mandatory (``skippable=False``): they identify the sender and can never be marked
unknown. So are the facts the complaint is about (``_must``): for unpaid wages the company,
the months and the amount; without them the letter would say nothing (a rough answer is
fine). Money is never added up by the model: an underpaid worker gives the monthly salary the
company agreed and the one it pays, and Arzi works out the total; unpaid wages may be given as a
monthly salary, and Arzi multiplies it by the months. The phone number comes with the call
(the caller's number, or the one typed on the website), so it is never asked and never read
back. The employee ID and the place are asked
but can be skipped. Every other fact heard by speech is confirmed in one summary before it
goes into the letter (see ``intake``).
"""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel

FieldKind = Literal["text", "amount", "phone", "count", "place"]


class IssueType(StrEnum):
    """The kinds of complaint Arzi can draft. Arzi is for workers (daily-wage, contract and
    company workers), so every kind is about work; pension stays for retired workers."""

    UNPAID_WAGES = "unpaid_wages"
    FIRED_WITHOUT_NOTICE = "fired_without_notice"
    PF_ESI_NOT_DEPOSITED = "pf_esi_not_deposited"
    INJURY_AT_WORK = "injury_at_work"
    UNDERPAID = "underpaid"
    PENSION_DELAY = "pension_delay"
    OTHER = "other"  # another problem at work


class FieldSpec(BaseModel, frozen=True):
    """One fact Arzi may collect."""

    key: str
    kind: FieldKind = "text"
    required: bool = True
    skippable: bool = True


def _f(
    key: str, kind: FieldKind = "text", *, required: bool = True, skippable: bool = True
) -> FieldSpec:
    return FieldSpec(key=key, kind=kind, required=required, skippable=skippable)


def _must(key: str, kind: FieldKind = "text") -> FieldSpec:
    """A fact the complaint is about: without it there is nothing to complain of, so it cannot be
    skipped (a rough answer is fine). Asked again until the caller gives it."""
    return _f(key, kind, skippable=False)


_NAME = _f("name", skippable=False)
_LOCATION = _f("location", "place")
_PHONE = _f("phone", "phone", skippable=False)

ISSUE_FIELDS: dict[IssueType, list[FieldSpec]] = {
    # The problem first (who, how long, how much), then who the caller is and where they live.
    IssueType.UNPAID_WAGES: [
        _must("employer"),
        _must("period", "count"),
        # said as a monthly salary, the total is worked out (``intake.derive_amount``)
        _f("monthly_salary", "amount", required=False),
        _must("amount", "amount"),
        _NAME,
        _f("employee_id"),
        _LOCATION,
        _f("work_type", required=False),
        _f("complaints_made", "count", required=False),
        _PHONE,
    ],
    IssueType.FIRED_WITHOUT_NOTICE: [
        _must("employer"),
        _must("since"),  # the day they were let go
        _must("period", "count"),  # months worked there
        _f("amount", "amount"),  # dues owed, if any
        _NAME,
        _f("employee_id"),
        _LOCATION,
        _PHONE,
    ],
    IssueType.PF_ESI_NOT_DEPOSITED: [
        _must("employer"),
        _must("scheme"),  # PF, ESI or both
        _must("period", "count"),  # months not deposited
        _must("amount", "amount"),  # cut from the salary each month
        _NAME,
        _f("employee_id"),
        _LOCATION,
        _PHONE,
    ],
    IssueType.INJURY_AT_WORK: [
        _must("employer"),
        _must("since"),  # the day it happened
        _must("problem"),  # what happened and the injury
        _f("amount", "amount", required=False),  # medical costs, if said
        _NAME,
        _f("employee_id"),
        _LOCATION,
        _PHONE,
    ],
    IssueType.UNDERPAID: [
        _must("employer"),
        # what the company agreed to pay (or promised), not what others earn; each a month
        _must("agreed_salary", "amount"),
        _must("paid_salary", "amount"),
        _must("period", "count"),
        # never asked or taken from the model: (agreed - paid) x months
        _f("amount", "amount", required=False),
        _f("problem", required=False),  # anything else about the pay, such as unpaid overtime
        _NAME,
        _f("employee_id"),
        _LOCATION,
        _PHONE,
    ],
    IssueType.PENSION_DELAY: [
        _must("pension_office"),
        _must("period", "count"),
        _must("amount", "amount"),
        _NAME,
        _f("ppo_number", required=False),
        _LOCATION,
        _PHONE,
    ],
    IssueType.OTHER: [
        _must("problem"),
        _must("against"),
        _NAME,
        _LOCATION,
        _PHONE,
    ],
}

ALL_FIELDS: dict[str, FieldSpec] = {
    spec.key: spec for specs in ISSUE_FIELDS.values() for spec in specs
}


def fields_for(issue: IssueType | None) -> list[FieldSpec]:
    """The ordered fields for an issue, or an empty list before the issue is known."""
    return ISSUE_FIELDS[issue] if issue is not None else []
