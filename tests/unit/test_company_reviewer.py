"""The reviewer: what it may say about a complaint, and what a call may ask."""

from datetime import UTC, datetime
from typing import Any

import pytest

from arzi.calls.models import TranscriptLine
from arzi.company.models import Answer, CallTask, Complaint
from arzi.company.reviewer import read_answers, review
from arzi.company.rules import MAX_POLICIES, Rules, asks_for_private_details, rule_texts

NOW = datetime(2026, 12, 10, tzinfo=UTC)
RULES = Rules(policies=["Paid by the 7th."], details={"unpaid_wages": ["The site", "The month"]})


def a_complaint(**more: Any) -> Complaint:
    base = {"number": 101, "complaint_id": "UP-101", "company": "sitara", "phone": "+919000000000"}
    return Complaint(
        **{**base, "call_id": "c", "created_at": NOW, "updated_at": NOW, "issue": "unpaid_wages"},
        **more,
    )


class Model:
    def __init__(self, **form: Any) -> None:
        self.form = form
        self.read = ""

    async def __call__(self, system: str, user: str, name: str, schema: dict) -> dict[str, Any]:
        self.read = user
        return self.form


async def look(model: Model, c: Complaint | None = None, rules: Rules = RULES) -> tuple:
    return await review(c or a_complaint(), rules, [], model, NOW)


async def test_a_detail_the_model_leaves_out_counts_as_missing() -> None:
    found, questions = await look(Model(summary="Not paid.", D1={"found": True}))
    assert found.missing == ["The month"]
    assert questions == ["We need to know one thing: the month."]


async def test_a_rule_counts_only_with_the_employees_own_words() -> None:
    found, _ = await look(
        Model(
            P1={"worker_said": "not paid since May", "may_break": True, "view": "Late wages."},
            L1={"worker_said": "", "may_break": True, "view": "Guessed."},
            L99={"worker_said": "x", "may_break": True, "view": "Made up."},
        )
    )
    assert [f.rule_id for f in found.findings] == ["P1"]


@pytest.mark.parametrize("form", [{}, {"P1": "yes", "D1": None, "summary": None}])
async def test_a_form_filled_in_badly_breaks_nothing(form: dict) -> None:
    found, questions = await look(Model(**form))
    assert found.findings == [] and len(questions) == 2


async def test_a_question_for_private_details_is_never_drafted() -> None:
    rules = Rules(details={"unpaid_wages": ["Their bank account number", "The month"]})
    _, questions = await look(
        Model(
            D1={"found": False, "question": "What is your bank account number?"},
            D2={"found": False, "question": "Please tell me the OTP."},
        ),
        rules=rules,
    )
    assert questions == ["We need to know one thing: the month."]


async def test_an_answered_question_is_not_asked_again() -> None:
    done = CallTask(
        kind="ask",
        drafted_by="staff",
        created_at=NOW,
        state="done",
        answers=[Answer(question="Which site?", answer="Miyapur")],
    )
    model = Model(D1={"found": False, "question": "Which site?"}, D2={"found": True})
    _, questions = await look(model, a_complaint(tasks=[done]))
    assert questions == []
    assert "Miyapur" in model.read


async def test_answers_the_model_leaves_out_are_empty() -> None:
    lines = [TranscriptLine(role="user", text="Suresh", text_en=None)]
    answers = await read_answers(["Who?", "Where?"], lines, Model(A1=" Suresh "))
    assert [a.answer for a in answers] == ["Suresh", ""]


async def test_a_very_long_call_is_cut_in_the_middle() -> None:
    model = Model()
    lines = [TranscriptLine(role="user", text="x" * 100, text_en=None) for _ in range(500)]
    await review(a_complaint(), RULES, lines, model, NOW)
    assert len(model.read) < 16_000


@pytest.mark.parametrize(
    "text",
    ["your OTP", "Aadhaar number", "adhar?", "UPI id", "bank details", "the ATM card", "PAN card"],
)
def test_private_details_are_recognised(text: str) -> None:
    assert asks_for_private_details(text)


@pytest.mark.parametrize(
    "text", ["Which site?", "Was the money put in your bank account?", "Who is the supervisor?"]
)
def test_ordinary_questions_are_not(text: str) -> None:
    assert not asks_for_private_details(text)


def test_only_the_laws_for_that_kind_of_complaint_are_shown() -> None:
    assert set(rule_texts(RULES, "injury_at_work")) == {"P1", "L6"}
    assert set(rule_texts(RULES, "pension_delay")) == {"P1"}


def test_rules_are_tidied_and_limited() -> None:
    rules = Rules(policies=["  a   b ", "", "c"], details={"made_up": ["x"], "other": [" y "]})
    assert rules.policies == ["a b", "c"]
    assert rules.details == {"other": ["y"]}
    with pytest.raises(ValueError):
        Rules(policies=["x"] * (MAX_POLICIES + 1))
