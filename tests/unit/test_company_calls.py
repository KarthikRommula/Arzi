"""A call to the company's helpline: the complaint it becomes, and who may hear about it."""

from datetime import UTC, datetime

import pytest

from arzi.calls.live import LiveHub
from arzi.calls.sarvam import Interaction
from arzi.calls.service import CallInProgressError, CallService
from arzi.calls.store import MemoryCallStore
from arzi.company.desk import CompanyDesk
from arzi.company.employees import BadEmployeeError, EmployeeIn
from arzi.company.store import MemoryComplaintStore
from arzi.core.config import Settings

PHONE, DIALLED = "+919000000000", "09000000000"  # as it is kept, and as the phone line sends it


class NoPhone:
    ready = False

    async def dial(self, c: object, task: object) -> str:
        raise AssertionError("nobody may be called")


async def no_model(*_: object) -> dict[str, object]:
    raise AssertionError("not reviewed here")


def make(company: bool = True) -> tuple[CallService, CompanyDesk]:
    settings, calls = Settings(_env_file=None), MemoryCallStore()
    desk = CompanyDesk(settings, MemoryComplaintStore(), calls, NoPhone(), no_model)  # type: ignore[arg-type]
    return CallService(settings, calls, LiveHub(), company=desk if company else None), desk


async def tool(service: CallService, called: str, /, web: bool = False, **body: str) -> str:
    """A tool call from the phone line (Sarvam's own caller id) or from the website."""
    who = {"caller_phone": PHONE} if web else {"caller_phone": "", "user_identifier": DIALLED}
    return str((await service.handle(called, {**who, **body}))["say"])


async def write_letter(service: CallService, web: bool = False, **more: str) -> str:
    facts = {"issue": "unpaid_wages", "period": "3", "amount": "45000", "name": "Ramesh Kumar"}
    await tool(service, "record_facts", web=web, **facts, location="Hyderabad", **more)
    await tool(service, "mark_unknown", web=web, field="employee_id")
    await tool(service, "confirm_details", web=web, correct="true")
    return await tool(service, "create_letter", web=web)


async def test_a_phone_letter_becomes_a_complaint_and_its_number_is_said() -> None:
    service, desk = make()
    said = await write_letter(service)
    assert "U P 101" in said
    assert "I have sent the letter to your number via SMS" in said
    assert "can see" not in said  # who sees it is the caller's choice
    (c,) = await desk.complaints()
    assert (c.complaint_id, c.phone, c.name) == ("UP-101", PHONE, "Ramesh Kumar")
    assert (c.identity, c.privacy) == ("unidentified", "private")


async def test_the_company_is_not_asked_for() -> None:
    service, _ = make()
    reply = await tool(service, "record_facts", issue="unpaid_wages", period="3", amount="45000")
    assert "name" in reply.lower()


async def test_words_that_are_no_answer_do_not_replace_the_company() -> None:
    service, _ = make()
    await write_letter(service, employer="not mentioned")
    letter = await tool(service, "read_letter")
    assert "Sitara Constructions" in letter and "not mentioned" not in letter


async def test_asking_for_the_letter_twice_makes_one_complaint() -> None:
    service, desk = make()
    await write_letter(service)
    assert "U P 101" in await tool(service, "create_letter")
    assert len(await desk.complaints()) == 1


async def test_a_website_letter_becomes_a_complaint_like_a_phone_letter() -> None:
    service, desk = make()
    await service.start_web(PHONE)
    said = await write_letter(service, web=True)
    assert "U P 101" in said and "SMS" in said
    (c,) = await desk.complaints()
    assert c.phone == PHONE


async def test_without_a_portal_the_line_works_as_before() -> None:
    service, desk = make(company=False)
    assert "SMS" in await write_letter(service, employer="Birla")
    assert await desk.complaints() == []
    assert "can't check that" in await tool(service, "check_status")


async def test_a_failure_to_register_never_costs_the_caller_their_letter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, desk = make()

    async def broken(_: object) -> None:
        raise RuntimeError("database down")

    monkeypatch.setattr(desk, "register", broken)
    assert "letter is ready" in await write_letter(service)


async def test_a_helpline_call_is_not_shown_to_whoever_types_the_number() -> None:
    service, _ = make()
    await write_letter(service)
    assert await service.payload(PHONE) is None


async def test_the_employee_hears_their_status_on_their_own_phone() -> None:
    service, _ = make()
    await write_letter(service)
    assert "unpaid wages" in await tool(service, "check_status")


async def test_the_website_hears_the_status_of_its_number_like_the_phone() -> None:
    service, _ = make()
    await write_letter(service)
    service._open.clear()
    assert "unpaid wages" in await tool(service, "check_status", web=True)


async def test_from_another_number_the_number_and_name_open_only_the_status() -> None:
    service, _ = make()
    await write_letter(service)
    other = {"caller_phone": "+919111111111"}
    body = {**other, "complaint_number": "UP-101", "name": "ramesh kumar"}
    said = str((await service.handle("check_status", body))["say"])
    assert "has been received" in said and "wages" not in said
    guess = str((await service.handle("check_status", {**other, "complaint_number": "101"}))["say"])
    assert "been received" not in guess and "wages" not in guess


@pytest.mark.parametrize(
    ("provider", "company"), [("vobiz", "sitara"), ("realtime", "sitara"), ("default", None)]
)
async def test_phone_and_website_calls_are_the_companys(provider: str, company: str | None) -> None:
    """A console test call (provider ``default``) never reaches the company."""
    service, _ = make()
    await service.finish(
        Interaction(
            interaction_id="x",
            user_contact=PHONE,
            channel_provider=provider,
            end_datetime=datetime(2026, 12, 10, tzinfo=UTC),
        )
    )
    (rec,) = await service.store.calls_for(PHONE)
    assert rec.company == company


async def test_a_website_call_left_open_does_not_cost_the_company_the_complaint() -> None:
    service, desk = make()
    await service.start_web(PHONE)  # opened and abandoned, or by anyone who typed the number
    said = await write_letter(service)
    assert "U P 101" in said
    (c,) = await desk.complaints()
    assert c.phone == PHONE
    assert await service.payload(PHONE) is None  # nor is it shown on the website


async def test_a_letter_that_could_not_be_registered_is_when_the_call_ends(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, desk = make()
    working = desk.register

    async def broken(_: object) -> None:
        raise RuntimeError("database down")

    monkeypatch.setattr(desk, "register", broken)
    await write_letter(service)
    monkeypatch.setattr(desk, "register", working)
    await service.finish(
        Interaction(
            interaction_id="x",
            user_contact=PHONE,
            channel_provider="vobiz",
            end_datetime=datetime(2026, 12, 10, tzinfo=UTC),
        )
    )
    (c,) = await desk.complaints()
    (rec,) = await service.store.calls_for(PHONE)
    assert rec.complaint_id == c.complaint_id == "UP-101"


async def test_a_helpline_call_cannot_be_carried_on_from_the_website() -> None:
    service, _ = make()
    await write_letter(service)
    with pytest.raises(CallInProgressError):
        await service.start_web(PHONE)


# ---------- who is calling, and whether they may be named ----------


async def on_the_list(desk: CompanyDesk, phone: str = DIALLED) -> None:
    await desk.add_employee(
        EmployeeIn(employee_id="sc-1042", name="Karthik Rommula", phone=phone, role="Mason")
    )


async def test_a_caller_on_the_list_is_asked_if_it_is_them() -> None:
    service, desk = make()
    await on_the_list(desk)
    said = await tool(service, "record_facts", issue="unpaid_wages", period="3", amount="45000")
    assert "am I speaking with Karthik Rommula?" in said
    said = await tool(service, "confirm_identity", is_them="true")
    assert said.startswith("Thank you, Karthik.")
    assert "your name" not in said.lower()  # the name came from the list: not asked


async def test_a_confirmed_caller_is_linked_and_not_read_back_their_name() -> None:
    service, desk = make()
    await on_the_list(desk)
    await tool(service, "record_facts", issue="unpaid_wages", period="3", amount="45000")
    await tool(service, "confirm_identity", is_them="true")
    said = await tool(service, "record_facts", location="Hyderabad")
    assert "Karthik" not in said and "Hyderabad" in said
    await tool(service, "confirm_details", correct="true")
    await tool(service, "create_letter")
    (c,) = await desk.complaints()
    assert (c.name, c.employee_id, c.identity, c.verified_by) == (
        "Karthik Rommula",
        "SC-1042",
        "verified",
        "caller",
    )
    assert c.facts["employee_id"] == "SC-1042"


async def test_someone_else_on_the_employees_phone_is_asked_their_name() -> None:
    service, desk = make()
    await on_the_list(desk)
    await tool(service, "record_facts", issue="unpaid_wages", period="3", amount="45000")
    said = await tool(service, "confirm_identity", is_them="false")
    assert "name" in said.lower()
    await write_letter(service)
    (c,) = await desk.complaints()
    assert (c.name, c.employee_id, c.identity) == ("Ramesh Kumar", None, "unidentified")


async def test_a_caller_not_on_the_list_is_served_and_tagged_unidentified() -> None:
    service, desk = make()
    await on_the_list(desk, phone="9888877777")
    said = await tool(service, "record_facts", issue="unpaid_wages", period="3", amount="45000")
    assert "speaking with" not in said
    assert "U P 101" in await write_letter(service)
    (c,) = await desk.complaints()
    assert c.identity == "unidentified"


async def test_the_identity_question_is_asked_until_it_is_answered() -> None:
    service, desk = make()
    await on_the_list(desk)
    await tool(service, "record_facts", issue="unpaid_wages")
    assert "speaking with" in await tool(service, "record_facts", period="3")
    await tool(service, "confirm_identity", is_them="true")
    assert "speaking with" not in await tool(service, "record_facts", amount="30000")


async def test_a_website_caller_is_looked_up_like_a_phone_caller() -> None:
    service, desk = make()
    await on_the_list(desk, phone=PHONE)
    await service.start_web(PHONE)
    said = await tool(service, "record_facts", web=True, issue="unpaid_wages", period="3")
    assert "am I speaking with Karthik Rommula?" in said


async def test_a_website_call_still_shows_its_details_on_its_page() -> None:
    service, _ = make()
    await service.start_web(PHONE)
    await tool(service, "record_facts", web=True, issue="unpaid_wages", period="3")
    shown = await service.payload(PHONE)
    assert shown is not None and not shown["ended"]


@pytest.mark.parametrize(("share", "privacy"), [("true", "shared"), ("false", "private")])
async def test_the_callers_answer_decides_if_they_are_named(share: str, privacy: str) -> None:
    service, desk = make()
    await write_letter(service)
    said = await tool(service, "set_privacy", share=share)
    assert ("kept private" in said) is (privacy == "private")
    (c,) = await desk.complaints()
    assert c.privacy == privacy


async def test_a_call_that_ends_before_the_answer_stays_private() -> None:
    service, desk = make()
    await write_letter(service)
    await service.finish(
        Interaction(
            interaction_id="x",
            user_contact=PHONE,
            channel_provider="vobiz",
            end_datetime=datetime(2026, 12, 10, tzinfo=UTC),
        )
    )
    (c,) = await desk.complaints()
    assert c.privacy == "private"


async def test_staff_can_add_an_unidentified_caller_to_the_list() -> None:
    service, desk = make()
    await write_letter(service)
    c = await desk.add_from_complaint("UP-101", EmployeeIn(employee_id="SC-7", name="Ramesh Kumar"))
    assert (c.employee_id, c.identity, c.verified_by) == ("SC-7", "verified", "staff")
    (e,) = await desk.employees()
    assert e.phone == PHONE  # the number they called from


async def test_the_call_start_names_the_employee_for_the_first_reply() -> None:
    service, desk = make()
    await on_the_list(desk)
    who = {"caller_phone": "", "user_identifier": DIALLED}
    started = await service.handle("identify_caller", who)
    assert started == {"caller_name": "Karthik Rommula", "say": ""}
    # As on the live call of 12 December: the agent saved the problem first instead of asking.
    # The reply asks, so the caller is never asked for their name.
    said = await tool(service, "record_facts", issue="unpaid_wages", period="4")
    assert "am I speaking with Karthik Rommula?" in said
    said = await tool(service, "confirm_identity", is_them="yes")
    assert said.startswith("Thank you, Karthik.") and "name" not in said.lower()


async def test_an_agent_that_asked_by_itself_is_not_asked_twice() -> None:
    service, desk = make()
    await on_the_list(desk)
    await service.handle("identify_caller", {"caller_phone": "", "user_identifier": DIALLED})
    assert (await tool(service, "confirm_identity", is_them="yes")).startswith("Thank you")
    said = await tool(service, "record_facts", issue="unpaid_wages", period="4")
    assert "speaking with" not in said and "name" not in said.lower()


@pytest.mark.parametrize("web", [False, True])
async def test_the_call_start_names_nobody_it_does_not_know(web: bool) -> None:
    service, desk = make()
    await on_the_list(desk, phone="9888877777")
    if web:
        await service.start_web(PHONE)
    who = {"caller_phone": PHONE if web else "", "user_identifier": DIALLED}
    assert (await service.handle("identify_caller", who))["caller_name"] == ""


async def test_an_employee_with_an_address_is_asked_only_about_the_problem() -> None:
    service, desk = make()
    await desk.add_employee(
        EmployeeIn(employee_id="SC-1", name="Karthik Rommula", phone=DIALLED, address="Miyapur")
    )
    await tool(service, "record_facts", issue="unpaid_wages")
    said = await tool(service, "confirm_identity", is_them="true")
    assert "months" in said.lower() or "how long" in said.lower()
    said = await tool(service, "record_facts", period="3", amount="54000")
    assert said.startswith("Let me check")  # straight to the read-back: nothing else asked
    assert "Miyapur" not in said and "Karthik" not in said  # from the list: not read back
    await tool(service, "confirm_details", correct="true")
    await tool(service, "create_letter")
    assert "Miyapur" in await tool(service, "read_letter")


async def test_a_caller_not_on_the_list_is_not_asked_for_an_employee_id() -> None:
    service, _ = make()
    await tool(service, "record_facts", issue="unpaid_wages", period="3", amount="45000")
    said = await tool(service, "record_facts", name="Ramesh Kumar")
    assert "employee id" not in said.lower() and "live" in said.lower()


async def test_someone_else_on_an_employees_phone_is_not_asked_for_an_id_either() -> None:
    service, desk = make()
    await on_the_list(desk)
    await tool(service, "record_facts", issue="unpaid_wages", period="3", amount="45000")
    await tool(service, "confirm_identity", is_them="no")
    said = await tool(service, "record_facts", name="Ramesh Kumar")
    assert "employee id" not in said.lower()


async def test_the_question_is_asked_again_when_a_reply_was_lost() -> None:
    # The live call of 12 December, 23:54: the caller kept talking, Sarvam merged the turn and
    # dropped the reply that asked, and the agent saved the problem again.
    service, desk = make()
    await on_the_list(desk)
    await service.handle("identify_caller", {"caller_phone": "", "user_identifier": DIALLED})
    first = await tool(service, "record_facts", issue="unpaid_wages", period="3")
    again = await tool(service, "record_facts", issue="unpaid_wages", period="3", story="Unpaid.")
    assert "speaking with Karthik Rommula" in first and "speaking with Karthik Rommula" in again
    assert (await tool(service, "confirm_identity", is_them="yes")).startswith(
        "Thank you, Karthik."
    )


async def test_a_caller_who_never_answers_is_asked_three_times_then_helped_anyway() -> None:
    service, desk = make()
    await on_the_list(desk)
    said = [await tool(service, "record_facts", issue="unpaid_wages") for _ in range(4)]
    assert ["speaking with" in s for s in said] == [True, True, True, False]
    assert "months" in said[3].lower()  # back to the usual questions
    said = await tool(service, "record_facts", period="3", amount="30000")
    assert "name" in said.lower()  # as for a stranger: their name is asked
    said = await tool(service, "record_facts", name="Ravi")
    assert "employee id" not in said.lower()  # and never an employee ID


async def test_staff_link_a_complaint_to_the_employee_who_owns_the_number() -> None:
    service, desk = make()
    await on_the_list(desk)
    await tool(service, "record_facts", issue="unpaid_wages", period="3", amount="30000")
    await tool(service, "confirm_identity", is_them="no")  # e.g. the question was misheard
    await write_letter(service)
    with pytest.raises(BadEmployeeError, match="SC-1042"):
        await desk.add_from_complaint("UP-101", EmployeeIn(employee_id="SC-9", name="Ramesh"))
    c = await desk.add_from_complaint("UP-101", EmployeeIn(employee_id="sc-1042"))
    assert (c.employee_id, c.identity, c.verified_by) == ("SC-1042", "verified", "staff")
    (e,) = await desk.employees()
    assert (e.name, e.role) == ("Karthik Rommula", "Mason")  # the list is left as it was
