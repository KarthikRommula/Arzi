"""Words the model sends for a detail the caller never gave must never reach the letter."""

import pytest

from arzi.calls.live import LiveHub
from arzi.calls.service import CallService
from arzi.calls.store import MemoryCallStore
from arzi.core.config import Settings

PHONE = "+919000000000"
WAGES = {"issue": "unpaid_wages", "employer": "Sitara", "period": "3", "amount": "45000"}


def make_service() -> CallService:
    return CallService(Settings(_env_file=None), MemoryCallStore(), LiveHub())


async def say(service: CallService, tool: str, **body: str) -> str:
    return str((await service.handle(tool, {"caller_phone": PHONE, **body}))["say"])


async def fields(service: CallService) -> dict[str, object]:
    payload = await service.payload(PHONE)
    assert payload is not None
    return payload["state"]["fields"]  # type: ignore[index,return-value]


@pytest.mark.parametrize(
    "said", ["not mentioned", "Not provided.", "not specified", "unknown", "N/A", "none", "-"]
)
async def test_a_detail_the_caller_did_not_give_is_still_asked(said: str) -> None:
    service = make_service()
    reply = await say(service, "record_facts", issue="unpaid_wages", employer=said)
    assert "employer" not in await fields(service)
    assert "company" in reply.lower()  # the question for it


@pytest.mark.parametrize("said", ["don't know", "none", "I don't have one", "no"])
async def test_a_detail_the_caller_does_not_have_is_skipped_not_written(said: str) -> None:
    service = make_service()
    await say(service, "record_facts", **WAGES, name="Test Kumar")
    reply = await say(service, "record_facts", employee_id=said, location="Hyderabad")
    assert "employee ID" not in reply  # neither read back nor asked again
    await say(service, "confirm_details", correct="true")
    await say(service, "create_letter")
    letter = await say(service, "read_letter")
    assert "Test Kumar" in letter
    assert "Employee ID" not in letter


@pytest.mark.parametrize("said", ["not mentioned", "unknown"])
async def test_not_mentioned_leaves_an_optional_detail_to_be_asked(said: str) -> None:
    service = make_service()
    await say(service, "record_facts", **WAGES, name="Test Kumar")
    reply = await say(service, "record_facts", employee_id=said, location="Hyderabad")
    assert "employee ID" in reply


async def test_a_company_that_only_contains_such_a_word_is_kept() -> None:
    service = make_service()
    await say(service, "record_facts", issue="unpaid_wages", employer="None Such Textiles")
    assert (await fields(service))["employer"]["value"] == "None Such Textiles"  # type: ignore[index]


async def test_the_letter_is_never_changed_to_such_a_word() -> None:
    service = make_service()
    await say(service, "record_facts", **WAGES, name="Test Kumar", location="Hyderabad")
    await say(service, "mark_unknown", field="employee_id")
    await say(service, "confirm_details", correct="true")
    await say(service, "create_letter")
    await say(service, "edit_letter", kind="set_field", field="name", value="not mentioned")
    assert "Test Kumar" in await say(service, "read_letter")
