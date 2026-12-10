"""Calls: the channel of a finished call, facts kept in English letters, and live updates."""

import asyncio
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from arzi.calls.live import LiveHub
from arzi.calls.sarvam import Interaction
from arzi.calls.service import CallService
from arzi.calls.store import MemoryCallStore
from arzi.core.config import Settings
from arzi.core.exceptions import ProviderError

PHONE = "+919000000000"


def make_service(romanize: object = None) -> CallService:
    settings = Settings(_env_file=None)
    return CallService(settings, MemoryCallStore(), LiveHub(), romanize=romanize)  # type: ignore[arg-type]


def interaction(provider: str, seconds: float = 4.0) -> Interaction:
    """A finished call as Sarvam reports it, with its own charge: 4.50 agent, no phone line."""
    return Interaction(
        usage_cost=Decimal("4.5"),
        telephony_cost=Decimal("0.0"),
        interaction_id=f"20261209/{provider}-1",
        user_identifier=PHONE,
        duration_in_seconds=seconds,
        start_datetime=datetime(2026, 12, 9, 8, 33, tzinfo=UTC),
        end_datetime=datetime(2026, 12, 9, 8, 34, tzinfo=UTC),
        channel_provider=provider,
    )


# ---------- which channel a finished call came from ----------


@pytest.mark.parametrize(
    ("provider", "channel"),
    [("realtime", "web"), ("default", "test"), ("vobiz", "phone"), ("exotel", "phone")],
)
def test_channel_comes_from_the_sarvam_provider(provider: str, channel: str) -> None:
    assert interaction(provider).channel() == channel


def test_a_call_from_the_sarvam_console_is_a_test_call() -> None:
    inter = interaction("realtime").model_copy(update={"is_debug_call": 1})
    assert inter.channel() == "test"


async def test_a_test_call_is_kept_as_test_and_pays_no_phone_line() -> None:
    service = make_service()
    await service.finish(interaction("default", seconds=41))
    (rec,) = await service.store.calls_for(PHONE)
    assert rec.channel == "test"
    assert rec.cost is not None
    assert rec.cost.phone == Decimal(0)


@pytest.mark.parametrize("provider", ["", "UNKNOWN", "unknown"])
def test_an_unknown_provider_says_nothing_about_the_channel(provider: str) -> None:
    assert interaction(provider).channel() is None


async def test_a_website_call_is_not_billed_a_phone_line() -> None:
    service = make_service()
    await service.finish(interaction("realtime", seconds=4))
    (rec,) = await service.store.calls_for(PHONE)
    assert rec.channel == "web"
    assert rec.cost is not None
    assert rec.cost.phone == Decimal(0)
    assert rec.cost.total == Decimal("4.50")


async def test_a_phone_call_without_the_agent_number_is_filed_under_the_line_number() -> None:
    # Sarvam's phone line puts a hash in user_identifier and the number in user_contact.
    inter = interaction("vobiz", seconds=39).model_copy(
        update={
            "user_identifier": "9f2c" * 16,
            "user_contact": PHONE,
            "agent_variables": {"caller_phone": ""},
        }
    )
    assert inter.caller() == PHONE
    service = make_service()
    assert await service.finish(inter)
    (rec,) = await service.store.calls_for(PHONE)
    assert rec.channel == "phone"


def test_no_usable_number_means_no_caller() -> None:
    inter = interaction("realtime").model_copy(
        update={"user_identifier": "9f2c" * 16, "user_contact": "NO_USER_CONTACT_IDENTIFIER"}
    )
    assert inter.caller() is None


async def test_a_call_opened_by_a_tool_takes_the_channel_sarvam_reports() -> None:
    service = make_service()
    await service.handle("record_facts", {"caller_phone": PHONE, "issue": "unpaid_wages"})
    await service.finish(
        interaction("realtime", seconds=199).model_copy(update={"usage_cost": Decimal("18.0")})
    )
    (rec,) = await service.store.calls_for(PHONE)
    assert rec.channel == "web"
    assert rec.cost is not None
    assert rec.cost.total == Decimal("18.0")


async def test_a_phone_call_still_pays_for_the_line() -> None:
    service = make_service()
    await service.finish(
        interaction("vobiz", seconds=39).model_copy(update={"telephony_cost": Decimal("0.4")})
    )
    (rec,) = await service.store.calls_for(PHONE)
    assert rec.channel == "phone"
    assert rec.cost is not None
    assert rec.cost.total == Decimal("4.90")


# ---------- the transcript ----------


def test_the_same_words_with_stray_newlines_are_shown_once() -> None:
    inter = interaction("realtime").model_copy(
        update={
            "original_transcript": [
                {"role": "agent", "text": "Goodbye!\n\n"},
                {"role": "user", "text": "నమస్తే"},
            ],
            "translate_transcript": [
                {"role": "agent", "text": "Goodbye!"},
                {"role": "user", "text": "Hello"},
            ],
        }
    )
    farewell, greeting = inter.transcript()
    assert (farewell.text, farewell.text_en) == ("Goodbye!", None)
    assert (greeting.text, greeting.text_en) == ("నమస్తే", "Hello")


# ---------- the kind of complaint ----------


async def test_the_issue_falls_back_to_what_sarvam_classified() -> None:
    service = make_service()
    inter = interaction("realtime", seconds=199)
    inter.agent_variables = {"call_outcome": "letter_created", "issue_type": "unpaid_wages"}
    await service.finish(inter)
    (rec,) = await service.store.calls_for(PHONE)
    assert rec.issue == "unpaid_wages"


async def test_the_issue_recorded_during_the_call_wins() -> None:
    service = make_service()
    await service.handle("record_facts", {"caller_phone": PHONE, "issue": "pension_delay"})
    inter = interaction("realtime")
    inter.agent_variables = {"issue_type": "unpaid_wages"}
    await service.finish(inter)
    (rec,) = await service.store.calls_for(PHONE)
    assert rec.issue == "pension_delay"


@pytest.mark.parametrize("issue_type", ["", "not_a_kind", None])
async def test_no_usable_classification_leaves_the_issue_empty(issue_type: str | None) -> None:
    service = make_service()
    inter = interaction("realtime")
    inter.agent_variables = {"issue_type": issue_type}
    await service.finish(inter)
    (rec,) = await service.store.calls_for(PHONE)
    assert rec.issue is None


async def test_other_on_a_dropped_call_means_no_complaint() -> None:
    service = make_service()
    inter = interaction("realtime")
    inter.agent_variables = {"call_outcome": "dropped", "issue_type": "other"}
    await service.finish(inter)
    (rec,) = await service.store.calls_for(PHONE)
    assert rec.issue is None


# ---------- changing a written letter, in the same call ----------

WAGES = {
    "caller_phone": PHONE,
    "issue": "unpaid_wages",
    "name": "Karthik",
    "employer": "Birla Constructions",
    "employee_id": "RC-1",
    "amount": "50000",
    "period": "5",
    "location": "Hyderabad",
}


async def written_letter(service: CallService) -> None:
    await service.handle("record_facts", WAGES)
    await service.handle("confirm_details", {"caller_phone": PHONE, "correct": "true"})
    await service.handle("create_letter", {"caller_phone": PHONE, "letter_language": "en"})


async def test_a_detail_can_be_changed_in_the_letter_during_the_same_call() -> None:
    service = make_service()
    await written_letter(service)
    reply = await service.handle(
        "edit_letter",
        {"caller_phone": PHONE, "kind": "set_field", "field": "name", "value": "John Ibrahim"},
    )
    assert reply["applied"] is True
    (rec,) = await service.store.calls_for(PHONE)  # the same letter, not a second call
    assert rec.letter is not None
    assert "John Ibrahim" in str(rec.letter)
    assert "Karthik" not in str(rec.letter)


async def test_a_change_without_a_kind_is_a_detail_change() -> None:
    service = make_service()
    await written_letter(service)
    reply = await service.handle(
        "edit_letter", {"caller_phone": PHONE, "field": "amount", "value": "60000"}
    )
    assert reply["applied"] is True
    assert "60,000" in str((await service.store.calls_for(PHONE))[0].letter)


async def test_a_change_that_does_nothing_asks_again() -> None:
    service = make_service()
    await written_letter(service)
    reply = await service.handle(
        "edit_letter", {"caller_phone": PHONE, "field": "no_such_detail", "value": "x"}
    )
    assert reply["applied"] is False
    assert "once more" in str(reply["say"]).lower()


async def test_a_change_before_the_letter_exists_offers_to_write_it() -> None:
    service = make_service()
    reply = await service.handle(
        "edit_letter", {"caller_phone": PHONE, "field": "name", "value": "John"}
    )
    assert reply["applied"] is False
    assert "haven't written" in str(reply["say"])


async def test_a_changed_name_in_another_script_is_kept_in_english_letters() -> None:
    async def romanize(text: str) -> str:
        return "Ramesh"

    service = make_service(romanize)
    await written_letter(service)
    await service.handle("edit_letter", {"caller_phone": PHONE, "field": "name", "value": "రమేష్"})
    letter = str((await service.store.calls_for(PHONE))[0].letter)
    assert "Ramesh" in letter
    assert "రమేష్" not in letter


async def test_reading_the_letter_does_not_offer_changes() -> None:
    service = make_service()
    await written_letter(service)
    reply = await service.handle("read_letter", {"caller_phone": PHONE})
    assert "Birla Constructions" in str(reply["say"])
    assert "change" not in str(reply["say"]).lower()


# ---------- the call's shape ----------


async def test_the_phone_number_is_never_asked_or_read_back() -> None:
    service = make_service()
    reply = await service.handle("record_facts", dict(WAGES))
    assert "9000000000" not in str(reply["say"])
    assert "90000 00000" not in str(reply["say"])
    assert reply["next_field"] is None  # nothing left to ask: the number came with the call
    fields = (await service.store.calls_for(PHONE))[0].state.fields
    assert fields["phone"].value == "9000000000"
    assert fields["phone"].status != "pending_confirm"


async def test_the_letter_is_always_in_english() -> None:
    service = make_service()
    await service.handle("record_facts", WAGES)
    await service.handle("confirm_details", {"caller_phone": PHONE, "correct": "true"})
    await service.handle("create_letter", {"caller_phone": PHONE, "letter_language": "hi"})
    letter = (await service.store.calls_for(PHONE))[0].letter
    assert letter is not None
    assert letter["language"] == "en"


async def test_once_confirmed_arzi_writes_the_letter_without_asking_which_language() -> None:
    service = make_service()
    await service.handle("record_facts", WAGES)
    reply = await service.handle("confirm_details", {"caller_phone": PHONE, "correct": "true"})
    say = str(reply["say"]).lower()
    assert "hindi" not in say
    assert "english" not in say


async def test_the_ready_letter_closing_says_sms_and_asks_if_anything_else() -> None:
    service = make_service()
    await service.handle("record_facts", WAGES)
    await service.handle("confirm_details", {"caller_phone": PHONE, "correct": "true"})
    reply = await service.handle("create_letter", {"caller_phone": PHONE})
    assert reply["say"] == (
        "Your letter is ready. I have sent the letter to your number via SMS. "
        "Is there anything else you'd like to talk about?"
    )
    assert reply["where_to_submit"]  # still returned for the website, just not spoken


# ---------- facts in English letters ----------


async def test_names_and_places_said_in_telugu_are_kept_in_english_letters() -> None:
    seen: list[str] = []

    async def romanize(text: str) -> str:
        seen.append(text)
        return {"బిర్లా కన్స్ట్రక్షన్స్": "Birla Constructions", "హైదరాబాద్": "Hyderabad"}[text]

    service = make_service(romanize)
    await service.handle(
        "record_facts",
        {
            "caller_phone": PHONE,
            "issue": "unpaid_wages",
            "employer": "బిర్లా కన్స్ట్రక్షన్స్",
            "location": "హైదరాబాద్",
            "amount": "50000",
        },
    )
    fields = (await service.store.calls_for(PHONE))[0].state.fields
    assert fields["employer"].value == "Birla Constructions"
    assert fields["location"].value == "Hyderabad"
    assert fields["amount"].value == 50000  # numbers are never sent for transliteration
    assert sorted(seen) == sorted(["బిర్లా కన్స్ట్రక్షన్స్", "హైదరాబాద్"])


async def test_english_values_are_not_sent_for_transliteration() -> None:
    async def romanize(text: str) -> str:
        raise AssertionError(f"should not be called for {text!r}")

    service = make_service(romanize)
    await service.handle(
        "record_facts", {"caller_phone": PHONE, "issue": "unpaid_wages", "name": "Karthik"}
    )
    assert (await service.store.calls_for(PHONE))[0].state.fields["name"].value == "Karthik"


async def test_a_failed_transliteration_keeps_what_the_caller_said() -> None:
    async def romanize(text: str) -> str:
        raise ProviderError("transliteration failed with status 500")

    service = make_service(romanize)
    reply = await service.handle(
        "record_facts", {"caller_phone": PHONE, "issue": "unpaid_wages", "name": "కార్తీక్"}
    )
    assert "say" in reply
    assert (await service.store.calls_for(PHONE))[0].state.fields["name"].value == "కార్తీక్"


# ---------- live updates ----------


async def test_a_quiet_spell_does_not_end_the_live_updates() -> None:
    hub = LiveHub()
    sub = hub.subscribe(PHONE)
    try:
        assert await sub.next(within=0.01) is None  # nothing yet: a ping, not the end
        hub.publish(PHONE, {"n": 1})
        assert await sub.next(within=1) == {"n": 1}
    finally:
        sub.close()
    hub.publish(PHONE, {"n": 2})  # no one is watching any more: nothing to deliver
    await asyncio.sleep(0)


async def test_skipping_a_must_have_fact_explains_and_asks_again() -> None:
    service = make_service()
    await service.handle("record_facts", {"caller_phone": PHONE, "issue": "unpaid_wages"})
    reply = await service.handle("mark_unknown", {"caller_phone": PHONE, "field": "amount"})
    say = str(reply["say"])
    assert "rough" in say.lower()
    assert "amount" in say
    assert say.endswith("Roughly how much money do they owe you?")  # the same fact, asked again
    assert reply["refused"] == "amount"


async def test_a_console_test_call_files_details_under_the_caller_phone_variable() -> None:
    # In the Sarvam console the user identifier is the tester's login email; the caller_phone
    # variable set in the console carries the number.
    service = make_service()
    body = {"user_identifier": "tester@example.com", "caller_phone": "9000000000"}
    await service.handle("record_facts", {**body, "issue": "unpaid_wages"})
    (rec,) = await service.store.calls_for(PHONE)
    assert rec.issue == "unpaid_wages"


# ---------- the cost: Sarvam's own figures, else the published prices ----------


async def test_the_cost_is_what_sarvam_charged() -> None:
    """A real web call: Sarvam says 4.50 for 38.8 s and nothing for the line."""
    service = make_service()
    inter = interaction("realtime", seconds=38.8).model_copy(
        update={"usage_cost": Decimal("4.5"), "telephony_cost": Decimal("0.0")}
    )
    await service.finish(inter)
    (rec,) = await service.store.calls_for(PHONE)
    assert rec.cost is not None
    assert (rec.cost.agent, rec.cost.phone, rec.cost.total) == (
        Decimal("4.5"),
        Decimal(0),
        Decimal("4.5"),
    )


async def test_sarvams_phone_line_charge_is_kept() -> None:
    service = make_service()
    inter = interaction("vobiz", seconds=38.8).model_copy(
        update={"usage_cost": Decimal("4.5"), "telephony_cost": Decimal("0.4")}
    )
    await service.finish(inter)
    (rec,) = await service.store.calls_for(PHONE)
    assert rec.cost is not None
    assert (rec.cost.agent, rec.cost.phone, rec.cost.total) == (
        Decimal("4.5"),
        Decimal("0.4"),
        Decimal("4.9"),
    )


async def test_a_console_test_call_is_free_as_sarvam_says() -> None:
    service = make_service()
    inter = interaction("default", seconds=62.5).model_copy(
        update={"is_debug_call": 1, "usage_cost": Decimal("0.0"), "telephony_cost": Decimal("0.0")}
    )
    await service.finish(inter)
    (rec,) = await service.store.calls_for(PHONE)
    assert rec.channel == "test"
    assert rec.cost is not None
    assert rec.cost.total == Decimal(0)


async def test_a_call_sarvam_gave_no_charge_for_has_no_cost() -> None:
    """Arzi has no price list: without Sarvam's figure the cost is unknown, never guessed."""
    service = make_service()
    inter = interaction("realtime", seconds=61).model_copy(
        update={"usage_cost": None, "telephony_cost": None}
    )
    assert await service.finish(inter)
    (rec,) = await service.store.calls_for(PHONE)
    assert rec.cost is None
