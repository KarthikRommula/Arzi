"""Letters use only the user's facts, and edits change exactly one thing."""

from datetime import date

from arzi.domain.edits import Edit, apply_edit
from arzi.domain.intake import IntakeState, apply_facts, confirm, mark_unknown
from arzi.domain.issues import IssueType
from arzi.domain.letter import build_letter, format_inr

TODAY = date(2026, 11, 30)


def wages(**extra: object) -> IntakeState:
    s = IntakeState(issue=IssueType.UNPAID_WAGES, language="te")
    facts = {"name": "Ramesh", "employer": "Ravi Constructions", "amount": 45000}
    facts.update(extra)  # type: ignore[arg-type]
    s = apply_facts(s, facts, from_speech=True)
    for key in ["name", "employer", "amount"]:
        s = confirm(s, key, ok=True)
    return s


def test_format_inr_uses_indian_grouping() -> None:
    assert format_inr(45000) == "45,000"
    assert format_inr(150000) == "1,50,000"
    assert format_inr(999) == "999"


def test_letter_contains_given_facts_and_nothing_unknown() -> None:
    s = mark_unknown(wages(), "period")
    text = build_letter(s, TODAY).text()
    assert "45,000" in text
    assert "Ravi Constructions" in text
    assert "Ramesh" in text
    assert "month" not in text.lower()
    for leak in ["None", "{", "}", "unknown"]:
        assert leak not in text


def test_complaint_count_reads_naturally() -> None:
    s = apply_facts(wages(), {"complaints_made": 2}, from_speech=False)
    assert "raised this twice" in build_letter(s, TODAY).text()


def test_employee_id_and_phone_identify_the_sender() -> None:
    s = apply_facts(wages(), {"employee_id": "RC-1042", "phone": "9000000000"}, from_speech=False)
    closing = build_letter(s, TODAY).closing
    assert closing[1] == "Ramesh"
    assert "Employee ID: RC-1042" in closing
    assert any(line.startswith("Phone: ") for line in closing)
    hindi = build_letter(s.model_copy(update={"letter_language": "hi"}), TODAY).closing
    assert "कर्मचारी आईडी: RC-1042" in hindi


def test_without_employee_id_name_and_phone_still_identify() -> None:
    s = mark_unknown(wages(), "employee_id")
    s = apply_facts(s, {"phone": "9000000000"}, from_speech=False)
    text = build_letter(s, TODAY).text()
    assert "Employee ID" not in text and "Ramesh" in text and "Phone: " in text


def test_period_appears_when_given() -> None:
    s = apply_facts(wages(), {"period": 3}, from_speech=False)
    assert "3 months" in build_letter(s, TODAY).text()


def test_generic_addressee_when_not_given() -> None:
    letter = build_letter(wages(), TODAY)
    assert "The Concerned Officer" in letter.to_lines


def test_hindi_letter() -> None:
    s = wages().model_copy(update={"letter_language": "hi"})
    letter = build_letter(s, TODAY)
    assert "सेवा में" in letter.to_lines[0]
    assert "संबंधित अधिकारी" in letter.to_lines
    assert "45,000" in letter.text()


def test_pending_values_are_left_out_of_the_letter() -> None:
    s = IntakeState(issue=IssueType.UNPAID_WAGES)
    s = apply_facts(s, {"amount": 45000}, from_speech=True)  # not confirmed yet
    assert "45,000" not in build_letter(s, TODAY).text()


def test_every_issue_type_builds_without_facts() -> None:
    for issue in IssueType:
        for lang in ("en", "hi"):
            s = IntakeState(issue=issue, letter_language=lang)
            text = build_letter(s, TODAY).text()
            assert text.strip()
            assert "None" not in text


def test_set_field_changes_only_that_value() -> None:
    s = wages()
    before = build_letter(s, TODAY)
    s2, after = apply_edit(s, Edit(kind="set_field", field="amount", value="60000"), TODAY)
    assert "60,000" in after.text()
    assert "45,000" not in after.text()
    assert s2.fields["name"].status == "confirmed"
    assert len(after.paragraphs) == len(before.paragraphs)


def test_removed_paragraph_stays_removed_after_other_edits() -> None:
    s = wages()
    letter = build_letter(s, TODAY)
    removed_id = letter.paragraphs[1].id
    s, letter = apply_edit(s, Edit(kind="remove_paragraph", paragraph_index=1), TODAY)
    assert removed_id not in [p.id for p in letter.paragraphs]
    s, letter = apply_edit(s, Edit(kind="set_field", field="name", value="Suresh"), TODAY)
    assert removed_id not in [p.id for p in letter.paragraphs]
    assert "Suresh" in letter.text()


def test_added_sentence_survives_rebuild() -> None:
    s = wages()
    s, letter = apply_edit(s, Edit(kind="add_sentence", text="I complained twice."), TODAY)
    s, letter = apply_edit(s, Edit(kind="set_field", field="amount", value="50000"), TODAY)
    assert "I complained twice." in letter.text()


def test_switch_letter_language() -> None:
    s, letter = apply_edit(wages(), Edit(kind="set_letter_language", value="hi"), TODAY)
    assert s.letter_language == "hi"
    assert letter.language == "hi"


def test_remove_out_of_range_paragraph_is_a_no_op() -> None:
    s = wages()
    count = len(build_letter(s, TODAY).paragraphs)
    _, letter = apply_edit(s, Edit(kind="remove_paragraph", paragraph_index=99), TODAY)
    assert len(letter.paragraphs) == count
