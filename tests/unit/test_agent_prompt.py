"""The voice prompt renders in every language and never carries example values."""

import pytest

from arzi.agent.arzi_agent import ACKS, HANDOVER, INSTRUCTIONS, LANGUAGE_NAMES, YES_NO


@pytest.mark.parametrize("channel", list(HANDOVER))
@pytest.mark.parametrize("code", list(LANGUAGE_NAMES))
def test_prompt_renders_for_every_language(code: str, channel: str) -> None:
    yes, no = YES_NO[code]
    text = INSTRUCTIONS.format(
        language=LANGUAGE_NAMES[code], yes=yes, no=no, acks=ACKS[code], handover=HANDOVER[channel]
    )
    assert LANGUAGE_NAMES[code] in text
    assert yes in text
    assert "{" not in text


def test_prompt_has_no_example_values_the_model_could_repeat() -> None:
    for value in ["Ravi", "Ramesh", "Guntur", "45,000", "45000", "60,000"]:
        assert value not in INSTRUCTIONS


def test_prompt_never_coaches_after_a_question() -> None:
    assert "for example, you can say" not in INSTRUCTIONS.lower()


def test_prompt_never_points_at_the_screen_or_asks_for_english_spelling() -> None:
    text = INSTRUCTIONS.lower()
    for ui_word in ["green", "big green", "shown on the screen"]:
        assert ui_word not in text
    assert "never ask the person to spell anything or to say it in english" in text


def test_prompt_confirms_with_one_summary_not_field_by_field() -> None:
    assert "Don't read facts back one by one" in INSTRUCTIONS
    assert "read_back" in INSTRUCTIONS
    assert "never a yes" in INSTRUCTIONS
