"""Arzi hangs up by itself, but never before the letter exists unless the caller asks to stop."""

import pytest
from livekit.agents.llm import ToolError, utils

from arzi.agent.arzi_agent import EndCallWhenDone


def where() -> str:
    return "the district Labour Office"


async def test_refuses_to_hang_up_before_the_letter_exists() -> None:
    tool = EndCallWhenDone(letter_ready=lambda: False, where_to_submit=where)
    with pytest.raises(ToolError):
        await tool._end_call(ctx=None)  # type: ignore[arg-type]  # refused before ctx is used


def test_goodbye_names_the_real_office_when_the_letter_is_ready() -> None:
    text = EndCallWhenDone(letter_ready=lambda: True, where_to_submit=where).goodbye()
    assert "the district Labour Office" in text
    assert "letter is saved" in text


def test_goodbye_never_claims_a_letter_that_does_not_exist() -> None:
    text = EndCallWhenDone(letter_ready=lambda: False, where_to_submit=where).goodbye()
    assert "letter is saved" not in text
    assert "Do not say a letter is ready" in text


def test_is_one_end_call_tool_that_can_note_a_request_to_stop() -> None:
    tool = EndCallWhenDone(letter_ready=lambda: True, where_to_submit=where)
    assert [t.id for t in tool.tools] == ["end_call"]
    schema = utils.build_legacy_openai_schema(tool.tools[0])  # what the model is sent
    assert "user_asked_to_stop" in schema["function"]["parameters"]["properties"]
