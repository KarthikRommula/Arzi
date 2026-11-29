"""Complaint types and the facts Arzi needs for each one.

The order of each list is the order Arzi asks in and reads facts back in. ``required`` facts
are asked, and must be filled or marked unknown ("I don't have one", "skip") before the letter
is drafted; optional ones are never asked, only kept when the user says them. Name and phone
number are mandatory (``skippable=False``): they identify the sender and can never be marked
unknown. The employee ID is asked but can be skipped. Every fact heard by speech is confirmed
in one summary before it goes into the letter (see ``intake``).
"""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel

FieldKind = Literal["text", "amount", "phone", "count", "place"]


class IssueType(StrEnum):
    """The kinds of complaint Arzi can draft."""

    UNPAID_WAGES = "unpaid_wages"
    PENSION_DELAY = "pension_delay"
    ELECTRICITY = "electricity"
    GOV_BENEFIT = "gov_benefit"
    PUBLIC_SERVICE = "public_service"
    OTHER = "other"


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


_NAME = _f("name", skippable=False)
_LOCATION = _f("location", "place")
_ADDRESSEE = _f("addressee")
_PHONE = _f("phone", "phone", skippable=False)

ISSUE_FIELDS: dict[IssueType, list[FieldSpec]] = {
    IssueType.UNPAID_WAGES: [
        _NAME,
        _f("employer"),
        _f("employee_id"),
        _f("amount", "amount"),
        _f("period", "count"),
        _LOCATION,
        _f("work_type", required=False),
        _ADDRESSEE,
        _f("complaints_made", "count", required=False),
        _PHONE,
    ],
    IssueType.PENSION_DELAY: [
        _NAME,
        _f("pension_office"),
        _f("period", "count"),
        _f("amount", "amount"),
        _f("ppo_number", required=False),
        _LOCATION,
        _ADDRESSEE,
        _PHONE,
    ],
    IssueType.ELECTRICITY: [
        _NAME,
        _f("consumer_number"),
        _f("problem"),
        _f("amount", "amount", required=False),
        _f("since"),
        _LOCATION,
        _ADDRESSEE,
        _PHONE,
    ],
    IssueType.GOV_BENEFIT: [
        _NAME,
        _f("scheme"),
        _f("problem"),
        _f("amount", "amount", required=False),
        _f("since"),
        _LOCATION,
        _ADDRESSEE,
        _PHONE,
    ],
    IssueType.PUBLIC_SERVICE: [
        _NAME,
        _f("service"),
        _f("problem"),
        _f("since"),
        _LOCATION,
        _ADDRESSEE,
        _PHONE,
    ],
    IssueType.OTHER: [
        _NAME,
        _f("problem"),
        _f("against"),
        _LOCATION,
        _ADDRESSEE,
        _PHONE,
    ],
}

ALL_FIELDS: dict[str, FieldSpec] = {
    spec.key: spec for specs in ISSUE_FIELDS.values() for spec in specs
}


def fields_for(issue: IssueType | None) -> list[FieldSpec]:
    """The ordered fields for an issue, or an empty list before the issue is known."""
    return ISSUE_FIELDS[issue] if issue is not None else []
