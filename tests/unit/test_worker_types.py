"""Arzi is for workers: the kinds of complaint, their questions, read-back and letters."""

from datetime import date

import pytest

from arzi.agent.say import read_back
from arzi.domain.intake import IntakeState, apply_facts, next_field
from arzi.domain.issues import ISSUE_FIELDS, IssueType
from arzi.domain.letter import build_letter
from arzi.domain.prompts import WHERE_TO_SUBMIT, question_for

TODAY = date(2026, 12, 9)


def test_arzi_takes_work_complaints_and_pension() -> None:
    assert {i.value for i in IssueType} == {
        "unpaid_wages",
        "fired_without_notice",
        "pf_esi_not_deposited",
        "injury_at_work",
        "underpaid",
        "pension_delay",
        "other",
    }


def letter_text(issue: IssueType, facts: dict[str, object]) -> str:
    state = apply_facts(IntakeState(issue=issue), {"name": "Karthik", **facts}, from_speech=False)
    return build_letter(state, TODAY).text()


def test_fired_without_notice_letter() -> None:
    text = letter_text(
        IssueType.FIRED_WITHOUT_NOTICE,
        {"employer": "Birla Constructions", "since": "1 December", "period": 8, "amount": 20000},
    )
    assert "Complaint regarding termination without notice" in text
    assert "removed from my job at Birla Constructions on 1 December without any notice" in text
    assert "after working there for 8 months" in text
    assert "₹20,000" in text


def test_pf_esi_letter_says_per_month_not_total() -> None:
    text = letter_text(
        IssueType.PF_ESI_NOT_DEPOSITED,
        {"employer": "Birla Constructions", "scheme": "PF", "period": 6, "amount": 1800},
    )
    assert "PF" in text
    assert "₹1,800 every month for 6 months" in text
    assert "total amount due" not in text


def test_injury_at_work_letter() -> None:
    text = letter_text(
        IssueType.INJURY_AT_WORK,
        {
            "employer": "Birla Constructions",
            "since": "3 November",
            "problem": "fell from scaffolding",
        },
    )
    assert "On 3 November, while working at Birla Constructions, I was injured" in text
    assert "fell from scaffolding" in text


def test_underpaid_letter() -> None:
    text = letter_text(
        IssueType.UNDERPAID,
        {
            "employer": "Birla Constructions",
            "problem": "₹300 a day instead of ₹450",
            "period": 4,
            "amount": 18000,
        },
    )
    assert "paid me less than what is due" in text
    assert "₹300 a day instead of ₹450" in text
    assert "for 4 months" in text


@pytest.mark.parametrize(
    ("issue", "field", "question"),
    [
        (IssueType.FIRED_WITHOUT_NOTICE, "since", "When were you asked to leave the job?"),
        (IssueType.FIRED_WITHOUT_NOTICE, "period", "How many months had you worked there?"),
        (IssueType.PF_ESI_NOT_DEPOSITED, "scheme", "Is it your PF, your ESI, or both?"),
        (IssueType.PF_ESI_NOT_DEPOSITED, "amount", "How much was cut from your salary each month?"),
        (IssueType.INJURY_AT_WORK, "problem", "What happened, and how were you hurt?"),
        (
            IssueType.UNDERPAID,
            "agreed_salary",
            "What monthly salary did the company agree to pay you?",
        ),
        (IssueType.UNDERPAID, "paid_salary", "And how much do they actually pay you each month?"),
    ],
)
def test_each_type_asks_in_its_own_words(issue: IssueType, field: str, question: str) -> None:
    assert question_for(field, "en", issue) == question


def test_the_problem_comes_first_for_every_type() -> None:
    for issue in IssueType:
        s = IntakeState(issue=issue)
        assert next_field(s) != "name", issue
        keys = [f.key for f in ISSUE_FIELDS[issue]]
        assert keys.index("name") > 0, issue


def test_pf_read_back_says_each_month() -> None:
    text = read_back([{"field": "amount", "value": "₹1,800"}], IssueType.PF_ESI_NOT_DEPOSITED)
    assert "each month" in text
    assert "one thousand eight hundred rupees" in text.lower()


def test_where_to_submit_pf_points_to_epfo() -> None:
    assert "EPFO" in WHERE_TO_SUBMIT[IssueType.PF_ESI_NOT_DEPOSITED]
    for issue in (IssueType.FIRED_WITHOUT_NOTICE, IssueType.INJURY_AT_WORK, IssueType.UNDERPAID):
        assert "Labour Office" in WHERE_TO_SUBMIT[issue]
