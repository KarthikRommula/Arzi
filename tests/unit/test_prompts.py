"""Every fact Arzi can ask for has a question in English, Hindi and Telugu."""

from arzi.domain.issues import ISSUE_FIELDS, IssueType
from arzi.domain.prompts import WHERE_TO_SUBMIT, question_for


def test_every_field_has_a_question_in_each_language() -> None:
    keys = {s.key for specs in ISSUE_FIELDS.values() for s in specs}
    for lang in ("en", "hi", "te"):
        for key in keys:
            assert question_for(key, lang).strip()


def test_unknown_language_falls_back_to_english() -> None:
    assert question_for("amount", "xx") == question_for("amount", "en")


def test_every_issue_has_a_where_to_submit_hint() -> None:
    assert set(WHERE_TO_SUBMIT) == set(IssueType)


def test_unpaid_wages_asks_one_thing_per_question() -> None:
    """The company and the months unpaid are two questions, never one sentence with two asks."""
    for lang in ("en", "hi", "te"):
        employer = question_for("employer", lang, IssueType.UNPAID_WAGES)
        assert employer == question_for("employer", lang)
        assert employer != question_for("period", lang, IssueType.UNPAID_WAGES)
