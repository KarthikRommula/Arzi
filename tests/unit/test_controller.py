"""The voice agent's tool logic, tested without a voice platform or a model."""

from datetime import UTC, date, datetime

from arzi.agent import controller
from arzi.agent.controller import IntakeController
from arzi.domain.edits import Edit
from arzi.domain.intake import IntakeState

REQUIRED_WAGES = {
    "name": "Ramesh",
    "employer": "Ravi Constructions",
    "employee_id": "RC-1042",
    "amount": "45000",
    "period": "2",
    "location": "Hyderabad",
    "phone": "9000000000",
}


def make() -> IntakeController:
    return IntakeController(IntakeState(language="te"), today=lambda: date(2026, 11, 30))


def ready() -> IntakeController:
    """Every required fact said and confirmed in one summary."""
    c = make()
    c.record("unpaid_wages", REQUIRED_WAGES)
    c.confirm(list(REQUIRED_WAGES), correct=True)
    return c


def test_nothing_is_read_back_while_facts_are_still_missing() -> None:
    c = make()
    result = c.record("unpaid_wages", {"amount": "45,000"}, story="jeetham ivvaledu")
    assert result["read_back"] == []
    assert result["next_field"] == "employer"  # the problem first; the name comes after
    assert c.state.story == "jeetham ivvaledu"


def test_one_summary_reads_back_every_fact_once_nothing_is_missing() -> None:
    c = make()
    result = c.record("unpaid_wages", REQUIRED_WAGES)
    assert result["next_field"] is None
    assert [p["field"] for p in result["read_back"]] == [
        "employer",
        "period",
        "amount",
        "name",
        "employee_id",
        "location",
        "phone",  # said aloud here, so it is read back; the number that came with a call is not
    ]
    assert result["read_back"][2]["value"] == "₹45,000"
    assert result["complete"] is False


def test_unparseable_amount_is_reported_not_guessed() -> None:
    c = make()
    result = c.record("unpaid_wages", {"amount": "a lot of money"})
    assert result["read_back"] == []
    assert result["rejected"] == ["amount"]
    assert result["next_field"] == "employer"


def test_unknown_issue_is_rejected() -> None:
    result = make().record("weather", {})
    assert "error" in result


def test_confirm_then_next_field() -> None:
    c = make()
    c.record("unpaid_wages", {"name": "Ramesh", "amount": "45000"})
    result = c.confirm(["name", "amount"], correct=True)
    assert result["read_back"] == []
    assert result["next_field"] == "employer"


def test_a_corrected_fact_is_read_back_alone() -> None:
    c = make()
    c.record("unpaid_wages", REQUIRED_WAGES)
    c.confirm([k for k in REQUIRED_WAGES if k != "amount"], correct=True)
    result = c.record(None, {"amount": "120000"})
    assert [p["field"] for p in result["read_back"]] == ["amount"]
    assert c.confirm(["amount"], correct=True)["complete"] is True


def test_mark_unknown_is_never_asked_again() -> None:
    c = make()
    c.record("unpaid_wages", {"name": "Ramesh", "employer": "Ravi Constructions"})
    result = c.unknown("employee_id")
    assert result["next_field"] != "employee_id"


def test_phone_cannot_be_skipped_and_the_model_is_told_why() -> None:
    c = make()
    c.record("unpaid_wages", {})
    result = c.unknown("phone")
    assert result["refused"] == "phone"
    assert "hint" in result


def test_letter_waits_for_the_confirmed_summary() -> None:
    c = make()
    c.record("unpaid_wages", REQUIRED_WAGES)
    result = c.create_letter("en")
    assert result["letter_ready"] is False
    assert c.letter is None


def test_letter_says_where_to_submit() -> None:
    result = ready().create_letter("en")
    assert result["letter_ready"] is True
    assert "Labour Office" in str(result["where_to_submit"])


def test_a_resumed_finished_call_rebuilds_the_same_letter_for_editing() -> None:
    first = ready()
    first.create_letter("en")
    first.edit(Edit(kind="add_sentence", text="My family depends on this income."))
    saved = first.state.model_dump(mode="json")  # what the phone sends back on resume
    again = IntakeController(IntakeState.model_validate(saved), today=lambda: date(2026, 11, 30))
    again.create_letter(again.state.letter_language)
    assert again.letter is not None
    assert again.letter.text() == first.letter.text()


def test_a_fresh_call_has_no_letter_to_rebuild() -> None:
    c = make()
    c.create_letter("en")
    assert c.letter is None


def test_letter_and_edit_change_only_amount() -> None:
    c = ready()
    c.create_letter("en")
    assert c.letter is not None and "45,000" in c.letter.text()
    c.edit(Edit(kind="set_field", field="amount", value="60000"))
    assert "60,000" in c.letter.text() and "45,000" not in c.letter.text()
    assert c.state.fields["name"].status == "confirmed"


def test_edit_reports_when_value_could_not_be_applied() -> None:
    c = ready()
    c.create_letter("en")
    result = c.edit(Edit(kind="set_field", field="amount", value="a lot"))
    assert result["applied"] is False
    assert "45,000" in c.letter.text()


def test_set_language_updates_state() -> None:
    c = make()
    c.state.language = "hi"
    assert c.payload()["state"]["language"] == "hi"


def test_payload_is_json_ready() -> None:
    c = make()
    c.record("unpaid_wages", {"name": "Ramesh"})
    payload = c.payload()
    assert payload["state"]["issue"] == "unpaid_wages"
    assert payload["letter"] is None
    assert payload["ui"]["confirm"] == ["name"]


def test_letter_date_is_indias_date_not_the_servers(monkeypatch):
    """19:30 UTC on 9 December is already 10 December in India; the letter uses India's date."""

    class FakeNow(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 9, 19, 30, tzinfo=UTC).astimezone(tz)

    monkeypatch.setattr(controller, "datetime", FakeNow)
    assert controller._india_today().isoformat() == "2026-12-10"
