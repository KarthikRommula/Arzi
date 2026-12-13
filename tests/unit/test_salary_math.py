"""Money Arzi works out itself, never the model: an underpaid worker's total is (agreed - paid)
x months, and unpaid wages given as a monthly salary are that salary x months. Details that come
from the company (the helpline's company, the employee list) are "on record", not "confirmed".
"""

from datetime import date

from arzi.agent.controller import IntakeController
from arzi.agent.say import read_back, say_status
from arzi.domain.intake import IntakeState, known_facts, next_field
from arzi.domain.letter import build_letter
from arzi.domain.prompts import question_for

UNDERPAID = {
    "employer": "Sitara Constructions",
    "agreed_salary": "1,00,000",
    "paid_salary": "50000",
    "period": "6",
    "name": "Karthik Rommula",
    "employee_id": "SC-101",
    "location": "Hyderabad",
}


def make() -> IntakeController:
    return IntakeController(IntakeState(language="en"), today=lambda: date(2026, 12, 13))


def test_underpaid_asks_the_agreed_salary_then_what_is_paid() -> None:
    c = make()
    c.record("underpaid", {"employer": "Sitara Constructions"})
    assert next_field(c.state) == "agreed_salary"
    assert question_for("agreed_salary", "en", c.state.issue) == (
        "What monthly salary did the company agree to pay you?"
    )
    c.record(None, {"agreed_salary": "100000"})
    assert next_field(c.state) == "paid_salary"


def test_the_total_is_worked_out_by_arzi_and_read_back_for_a_yes() -> None:
    c = make()
    c.prefill_phone("9000000000")  # comes with every call; the summary waits for nothing else
    result = c.record("underpaid", UNDERPAID)
    fields = [p["field"] for p in result["read_back"]]
    assert fields[:5] == ["employer", "agreed_salary", "paid_salary", "period", "amount"]
    values = {p["field"]: p["value"] for p in result["read_back"]}
    assert values["agreed_salary"] == "₹1,00,000"
    assert values["paid_salary"] == "₹50,000"
    assert values["amount"] == "₹3,00,000"  # (1,00,000 - 50,000) x 6, not ₹50,000
    assert c.state.fields["amount"].status == "pending_confirm"


def test_an_amount_the_model_works_out_itself_is_ignored() -> None:
    c = make()
    result = c.record("underpaid", {**UNDERPAID, "amount": "50000"})
    assert c.state.fields["amount"].value == 300000
    assert "amount" not in result["rejected"]


def test_yes_confirms_the_total_and_the_letter_says_how_it_adds_up() -> None:
    c = make()
    c.record("underpaid", UNDERPAID)
    c.confirm_reply(True, [])
    assert c.state.fields["amount"].status == "confirmed"
    text = build_letter(c.state, date(2026, 12, 13)).text()
    assert "agreed to pay me ₹1,00,000 a month" in text
    assert "has paid me only ₹50,000 a month" in text
    assert "for 6 months" in text
    assert "The total amount due to me is ₹3,00,000." in text


def test_a_wrong_total_asks_for_the_salaries_again() -> None:
    c = make()
    c.record("underpaid", UNDERPAID)
    result = c.confirm_reply(False, ["amount"])
    assert "agreed_salary" not in c.state.fields
    assert "paid_salary" not in c.state.fields
    assert "amount" not in c.state.fields
    assert result["next_field"] == "agreed_salary"


def test_paid_not_less_than_agreed_is_asked_again() -> None:
    c = make()
    result = c.record("underpaid", {**UNDERPAID, "paid_salary": "100000"})
    assert "agreed_salary" not in c.state.fields
    assert "paid_salary" not in c.state.fields
    assert result["recheck"] == "salary"
    line = say_status(result)
    assert "agreed" in line.lower()
    assert line.endswith("What monthly salary did the company agree to pay you?")


def test_underpaid_read_back_says_each_salary_a_month_and_the_total() -> None:
    items = [
        {"field": "agreed_salary", "value": "₹1,00,000"},
        {"field": "paid_salary", "value": "₹50,000"},
        {"field": "period", "value": "6"},
        {"field": "amount", "value": "₹3,00,000"},
    ]
    text = read_back(items, "underpaid")
    assert "agreed to pay you one lakh rupees (₹1,00,000) a month" in text
    assert "pays you fifty thousand rupees (₹50,000) a month" in text
    assert "6 months" in text
    assert "three lakh rupees (₹3,00,000) less in total" in text


def test_unpaid_wages_from_a_monthly_salary_are_salary_times_months() -> None:
    c = make()
    result = c.record(
        "unpaid_wages", {"employer": "Ravi Constructions", "monthly_salary": "25000", "period": "4"}
    )
    assert c.state.fields["amount"].value == 100000
    assert result["next_field"] == "name"  # the total is never asked when it can be worked out


def test_unpaid_wages_said_as_a_total_stay_as_said() -> None:
    c = make()
    c.record("unpaid_wages", {"employer": "Ravi Constructions", "amount": "36000", "period": "2"})
    assert c.state.fields["amount"].value == 36000


def test_the_helplines_company_is_on_record_not_confirmed() -> None:
    c = make()
    c.prefill_employer("Sitara Constructions")
    assert c.state.fields["employer"].status == "on_record"
    assert known_facts(c.state)["employer"] == "Sitara Constructions"
    # the caller saying the same company changes nothing and is not read back
    result = c.record("underpaid", {"employer": "Sitara Constructions"})
    assert c.state.fields["employer"].status == "on_record"
    assert all(p["field"] != "employer" for p in result["read_back"])


def test_a_different_company_said_by_the_caller_is_read_back() -> None:
    c = make()
    c.prefill_employer("Sitara Constructions")
    c.record("underpaid", {"employer": "Birla Constructions"})
    assert c.state.fields["employer"].status == "pending_confirm"


def test_employee_list_details_are_on_record() -> None:
    c = make()
    c.prefill_employee("Karthik Rommula", "SC-101", "Hyderabad")
    assert {c.state.fields[k].status for k in ("name", "employee_id", "location")} == {"on_record"}


# ---------- the call of 13 December, 10:53: recognised, then asked for the company ----------


def recognised() -> IntakeController:
    """A website call from an employee on the list, as the server sets it up."""
    c = make()
    c.prefill_phone("6301308494")
    c.prefill_employer("Sitara Constructions")
    c.prefill_employee("Karthik Rommula", "SC-101", "Hyderabad")
    return c


def test_the_read_back_names_the_company_so_it_is_not_asked_for() -> None:
    c = recognised()
    result = c.record("unpaid_wages", {"period": "3", "amount": "20000"})
    assert result["read_back"][0] == {"field": "employer", "value": "Sitara Constructions"}
    line = say_status(result)
    assert line.startswith("Let me check I have this right. You worked for Sitara Constructions")
    assert "Karthik" not in line and "SC-101" not in line  # who they are was settled already


def test_yes_keeps_the_company_on_record() -> None:
    c = recognised()
    c.record("unpaid_wages", {"period": "3", "amount": "20000"})
    result = c.confirm_reply(True, [])
    assert c.state.fields["employer"].status == "on_record"
    assert result["complete"] is True


def test_a_wrong_company_at_the_read_back_is_asked_for() -> None:
    c = recognised()
    c.record("unpaid_wages", {"period": "3", "amount": "20000"})
    result = c.confirm_reply(False, ["employer"])
    assert "employer" not in c.state.fields
    assert result["next_field"] == "employer"


def test_a_shorter_name_for_the_company_on_record_keeps_the_full_name() -> None:
    c = recognised()
    c.record("unpaid_wages", {"employer": "Sitara"})
    assert c.state.fields["employer"].value == "Sitara Constructions"
    assert c.state.fields["employer"].status == "on_record"
    c.record(None, {"employer": "sitara constructions"})
    assert c.state.fields["employer"].status == "on_record"


def test_a_generic_word_for_the_company_is_not_a_name() -> None:
    # Text chat of 13 December: "My company promised me ..." came as employer "company" and
    # replaced the helpline's company; the read-back said "You worked for company".
    from arzi.agent.tools import RecordFactsIn

    for word in ("company", "My company", "the company.", "employer", "my employer"):
        args = RecordFactsIn.model_validate({"caller_phone": "9000000001", "employer": word})
        assert "employer" not in args.facts(), word
    named = RecordFactsIn.model_validate({"caller_phone": "9000000001", "employer": "Ravi Company"})
    assert named.facts()["employer"] == "Ravi Company"
