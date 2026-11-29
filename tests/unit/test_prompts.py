"""Every fact Arzi can ask for has a question in English, Hindi and Telugu."""

from arzi.domain.issues import ISSUE_FIELDS, IssueType
from arzi.domain.prompts import WHERE_TO_SUBMIT, prompt, question_for


def test_every_field_has_a_question_in_each_language() -> None:
    keys = {s.key for specs in ISSUE_FIELDS.values() for s in specs}
    for lang in ("en", "hi", "te"):
        for key in keys:
            assert question_for(key, lang).strip()
        assert prompt("session_limit", lang).strip()


def test_unknown_language_falls_back_to_english() -> None:
    assert question_for("amount", "xx") == question_for("amount", "en")


def test_every_issue_has_a_where_to_submit_hint() -> None:
    assert set(WHERE_TO_SUBMIT) == set(IssueType)
