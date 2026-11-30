"""Phone callers have no screen: Arzi never promises a download and never pushes to the line."""

from dataclasses import dataclass

import pytest
from livekit import rtc

from arzi.agent.arzi_agent import (
    ACKS,
    HANDOVER,
    INSTRUCTIONS,
    LANGUAGE_FIRST,
    YES_NO,
    ArziAgent,
    EndCallWhenDone,
)
from arzi.agent.controller import IntakeController
from arzi.agent.worker import is_phone_call, screen_identities
from arzi.domain.intake import IntakeState
from arzi.domain.issues import IssueType
from arzi.domain.prompts import prompt


@dataclass
class FakeParticipant:
    identity: str
    kind: int


WEB = FakeParticipant("user-1", rtc.ParticipantKind.PARTICIPANT_KIND_STANDARD)
PHONE = FakeParticipant("sip-1", rtc.ParticipantKind.PARTICIPANT_KIND_SIP)


def where() -> str:
    return "the district Labour Office"


def render(channel: str) -> str:
    yes, no = YES_NO["en"]
    return INSTRUCTIONS.format(
        language="English", yes=yes, no=no, acks=ACKS["en"], handover=HANDOVER[channel]
    )


def test_a_sip_caller_is_a_phone_call_and_a_page_is_not() -> None:
    assert is_phone_call(PHONE)  # type: ignore[arg-type]
    assert not is_phone_call(WEB)  # type: ignore[arg-type]


def test_state_is_pushed_only_to_pages_never_to_the_phone_line() -> None:
    assert screen_identities([WEB, PHONE]) == ["user-1"]  # type: ignore[list-item]
    assert screen_identities([PHONE]) == []  # type: ignore[list-item]


def test_phone_prompt_never_promises_a_download_and_offers_to_read_it() -> None:
    text = render("phone").lower()
    assert "can download" not in text
    assert "read it aloud" in text
    assert "where_to_submit" in text


def test_web_prompt_still_tells_them_they_can_download() -> None:
    assert "they can download the letter" in render("web")


@pytest.mark.parametrize("ready", [True, False])
def test_phone_goodbye_never_claims_a_saved_or_downloadable_letter(ready: bool) -> None:
    text = EndCallWhenDone(lambda: ready, where, phone=True).goodbye()
    for claim in ["ready to download", "letter is saved", "so far is saved", "continue any time"]:
        assert claim not in text
    assert "Do not say" in text
    assert ("the district Labour Office" in text) is ready


@pytest.mark.parametrize("phone", [False, True])
async def test_switching_language_keeps_the_channel_handover(
    phone: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Regression: set_language rebuilt the instructions without the handover and crashed.
    async def noop() -> None:
        return None

    async def say(_: str) -> None:
        return None

    agent = ArziAgent(
        IntakeController(IntakeState(language="en")),
        push=noop,
        translate=None,
        read_aloud=say,
        phone=phone,
    )
    seen: list[str] = []

    async def capture(text: str) -> None:
        seen.append(text)

    monkeypatch.setattr(agent, "update_instructions", capture)
    result = await agent.set_language(None, "hi")  # type: ignore[arg-type]  # ctx unused
    assert result["language"] == "Hindi"
    assert "Speak Hindi" in seen[0]
    assert HANDOVER["phone" if phone else "web"] in seen[0]


def make_agent(*, resumed: bool = False) -> ArziAgent:
    async def noop() -> None:
        return None

    async def say(_: str) -> None:
        return None

    state = IntakeState(language="en")
    if resumed:
        state.issue = IssueType.UNPAID_WAGES
    return ArziAgent(IntakeController(state), push=noop, translate=None, read_aloud=say, phone=True)


def test_language_question_survives_an_interrupted_greeting() -> None:
    # Regression: a caller's "hello" cut the greeting short, and with it the only place the
    # language question lived; Arzi carried on in English. The standing instructions now keep
    # the question until a language is chosen.
    assert LANGUAGE_FIRST in make_agent().instructions


async def test_language_rule_is_dropped_once_a_language_is_chosen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    agent = make_agent()
    seen: list[str] = []

    async def capture(text: str) -> None:
        seen.append(text)

    monkeypatch.setattr(agent, "update_instructions", capture)
    await agent.set_language(None, "te")  # type: ignore[arg-type]  # ctx unused
    assert LANGUAGE_FIRST not in seen[0]


def test_a_resumed_conversation_does_not_ask_the_language_again() -> None:
    assert LANGUAGE_FIRST not in make_agent(resumed=True).instructions


@pytest.mark.parametrize("lang", ["en", "hi", "te"])
def test_phone_time_limit_line_does_not_say_anything_is_saved(lang: str) -> None:
    assert prompt("session_limit_phone", lang).strip()
    assert "saved" not in prompt("session_limit_phone", "en")
