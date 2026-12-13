"""The intake state machine: what to confirm, what to ask next, and never asking twice."""

import pytest

from arzi.domain.intake import (
    IntakeState,
    apply_facts,
    confirm,
    is_complete,
    mark_unknown,
    next_field,
    pending_confirmations,
)
from arzi.domain.issues import ISSUE_FIELDS, IssueType


def wages_state() -> IntakeState:
    return IntakeState(issue=IssueType.UNPAID_WAGES, language="te")


# The facts an unpaid-wages letter cannot do without (they cannot be skipped).
WAGES_MUST = {"name": "R", "phone": "9000000000", "employer": "E", "period": 2, "amount": 1000}


def test_field_table_matches_design_order() -> None:
    keys = [f.key for f in ISSUE_FIELDS[IssueType.UNPAID_WAGES]]
    # the problem first; a monthly salary, never asked, is read back before the total it gives
    assert keys[:6] == ["employer", "period", "monthly_salary", "amount", "name", "employee_id"]
    assert "phone" in keys


def test_employee_id_is_asked_but_can_be_skipped() -> None:
    s = apply_facts(wages_state(), WAGES_MUST, from_speech=False)
    asked = []
    while (key := next_field(s)) is not None:
        asked.append(key)
        s = mark_unknown(s, key)  # "I don't have one" / "skip"
    assert "employee_id" in asked
    assert is_complete(s)


def test_name_and_phone_can_never_be_skipped() -> None:
    s = wages_state()
    for key in ["name", "phone"]:
        s = mark_unknown(s, key)
        assert key not in s.fields  # refused: still missing, so it is asked again
    assert next_field(s) == "employer"  # the problem is asked first; the name follows
    assert not is_complete(s)


def test_every_issue_asks_for_a_phone_number() -> None:
    for issue in IssueType:
        assert any(f.key == "phone" and f.required for f in ISSUE_FIELDS[issue])


def test_every_spoken_fact_waits_for_confirmation_in_table_order() -> None:
    s = apply_facts(
        wages_state(),
        {"period": 2, "amount": 45000, "name": "Ramesh"},
        from_speech=True,
    )
    assert pending_confirmations(s) == ["period", "amount", "name"]


def test_optional_facts_are_kept_when_said_but_never_asked() -> None:
    s = apply_facts(wages_state(), WAGES_MUST, from_speech=False)
    for spec in ISSUE_FIELDS[IssueType.UNPAID_WAGES]:
        if spec.required and spec.key not in WAGES_MUST:
            s = mark_unknown(s, spec.key)
    assert next_field(s) is None  # work_type and complaints_made are not asked
    s = apply_facts(s, {"work_type": "helper"}, from_speech=True)
    assert s.fields["work_type"].value == "helper"


def test_after_confirming_next_question_is_period() -> None:
    s = apply_facts(
        wages_state(),
        {"name": "Ramesh", "employer": "Ravi Constructions", "amount": 45000},
        from_speech=True,
    )
    for key in ["name", "employer", "amount"]:
        s = confirm(s, key, ok=True)
    assert pending_confirmations(s) == []
    assert next_field(s) == "period"


def test_unknown_field_is_never_asked_again() -> None:
    s = wages_state()
    s = apply_facts(s, WAGES_MUST, from_speech=False)
    s = mark_unknown(s, "employee_id")
    asked = []
    for _ in range(20):
        key = next_field(s)
        if key is None:
            break
        asked.append(key)
        s = mark_unknown(s, key)
    assert "employee_id" not in asked
    assert len(asked) == len(set(asked))


def test_changed_value_needs_reconfirming_but_others_stay_confirmed() -> None:
    s = apply_facts(
        wages_state(),
        {"name": "Ramesh", "employer": "Ravi Constructions", "amount": 45000},
        from_speech=True,
    )
    for key in ["name", "employer", "amount"]:
        s = confirm(s, key, ok=True)
    s = apply_facts(s, {"amount": 60000}, from_speech=True)
    assert s.fields["amount"].status == "pending_confirm"
    assert s.fields["amount"].value == 60000
    assert s.fields["name"].status == "confirmed"
    assert s.fields["employer"].status == "confirmed"


def test_same_value_restated_keeps_confirmation() -> None:
    s = apply_facts(wages_state(), {"amount": 45000}, from_speech=True)
    s = confirm(s, "amount", ok=True)
    s = apply_facts(s, {"amount": 45000}, from_speech=True)
    assert s.fields["amount"].status == "confirmed"


def test_rejected_confirmation_clears_value_so_it_is_asked_again() -> None:
    s = apply_facts(
        wages_state(), {"employer": "E", "period": 2, "amount": 1000}, from_speech=False
    )
    s = apply_facts(s, {"name": "Ramesh"}, from_speech=True)
    s = confirm(s, "name", ok=False)
    assert "name" not in s.fields or s.fields["name"].value is None
    assert next_field(s) == "name"


def test_values_set_by_an_edit_do_not_need_confirmation() -> None:
    s = apply_facts(wages_state(), {"name": "Ramesh"}, from_speech=False)
    assert pending_confirmations(s) == []


def test_complete_once_required_fields_are_settled() -> None:
    s = wages_state()
    assert not is_complete(s)
    s = apply_facts(s, WAGES_MUST, from_speech=False)
    for spec in ISSUE_FIELDS[IssueType.UNPAID_WAGES]:
        if spec.required and spec.key not in WAGES_MUST:
            s = mark_unknown(s, spec.key)
    assert is_complete(s)


def test_no_issue_means_not_complete_and_no_question() -> None:
    s = IntakeState(language="en")
    assert next_field(s) is None
    assert not is_complete(s)


def test_unknown_field_keys_are_ignored() -> None:
    s = apply_facts(wages_state(), {"favourite_colour": "blue"}, from_speech=True)
    assert "favourite_colour" not in s.fields


def test_who_the_letter_goes_to_is_not_a_detail_at_all() -> None:
    for issue in IssueType:
        assert all(f.key != "addressee" for f in ISSUE_FIELDS[issue]), issue
    s = apply_facts(wages_state(), {"addressee": "Manager"}, from_speech=True)
    assert "addressee" not in s.fields  # said or not, it is not kept


MUST_HAVE = {
    IssueType.UNPAID_WAGES: {"employer", "period", "amount", "name"},
    IssueType.PENSION_DELAY: {"pension_office", "period", "amount", "name"},
    IssueType.FIRED_WITHOUT_NOTICE: {"employer", "since", "period", "name"},
    IssueType.PF_ESI_NOT_DEPOSITED: {"employer", "scheme", "period", "amount", "name"},
    IssueType.INJURY_AT_WORK: {"employer", "since", "problem", "name"},
    IssueType.UNDERPAID: {"employer", "agreed_salary", "paid_salary", "period", "name"},
    IssueType.OTHER: {"problem", "against", "name"},
}


@pytest.mark.parametrize("issue", list(IssueType))
def test_the_facts_a_complaint_is_about_cannot_be_skipped(issue: IssueType) -> None:
    s = IntakeState(issue=issue)
    for key in MUST_HAVE[issue]:
        s = mark_unknown(s, key)
        assert key not in s.fields, (issue, key)  # refused: asked again
    skippable = {f.key for f in ISSUE_FIELDS[issue] if f.required} - MUST_HAVE[issue] - {"phone"}
    for key in skippable:
        assert mark_unknown(s, key).fields[key].status == "unknown", (issue, key)
