"""A call to the company's helpline: the complaint it becomes, and who may hear about it."""

from datetime import UTC, datetime

import pytest

from arzi.calls.live import LiveHub
from arzi.calls.sarvam import Interaction
from arzi.calls.service import CallInProgressError, CallService
from arzi.calls.store import MemoryCallStore
from arzi.company.desk import CompanyDesk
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
    assert "U P 101" in said and "Sitara Constructions" in said
    assert "SMS" not in said
    (c,) = await desk.complaints()
    assert (c.complaint_id, c.phone, c.name) == ("UP-101", PHONE, "Ramesh Kumar")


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


async def test_a_website_letter_is_not_the_companys() -> None:
    service, desk = make()
    await service.start_web(PHONE)
    assert "complaint number" not in await write_letter(service, web=True, employer="Birla")
    assert await desk.complaints() == []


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


async def test_typing_someones_number_on_the_website_tells_nothing() -> None:
    service, _ = make()
    await write_letter(service)
    service._open.clear()
    for body in ({}, {"complaint_number": "101"}, {"complaint_number": "101", "name": "Guess"}):
        said = await tool(service, "check_status", web=True, **body)
        assert "wages" not in said and "Ramesh" not in said and "been received" not in said


async def test_an_open_website_call_proves_no_number_either() -> None:
    service, _ = make()
    await service.start_web(PHONE)
    assert "could not find" in await tool(service, "check_status")


async def test_the_number_and_name_open_the_status_on_the_website() -> None:
    service, _ = make()
    await write_letter(service)
    said = await tool(
        service, "check_status", web=True, complaint_number="UP-101", name="ramesh kumar"
    )
    assert "has been received" in said and "wages" not in said


@pytest.mark.parametrize(
    ("provider", "company"), [("vobiz", "sitara"), ("realtime", None), ("default", None)]
)
async def test_only_a_phone_call_is_the_companys(provider: str, company: str | None) -> None:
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
