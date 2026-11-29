"""Letter translation through a LiveKit Inference LLM: strict parsing of the model's reply."""

import pytest

from arzi.core.exceptions import ProviderError
from arzi.services.livekit_llm import build_translation_prompt, parse_translation


def test_plain_json_array_is_accepted() -> None:
    assert parse_translation('["ఒకటి", "రెండు"]', 2) == ["ఒకటి", "రెండు"]


def test_code_fenced_json_is_accepted() -> None:
    raw = '```json\n["एक", "दो"]\n```'
    assert parse_translation(raw, 2) == ["एक", "दो"]


@pytest.mark.parametrize("raw", ['["only one"]', "not json", '{"a": 1}', "[1, 2]"])
def test_wrong_shape_is_rejected_not_shown(raw: str) -> None:
    with pytest.raises(ProviderError):
        parse_translation(raw, 2)


def test_prompt_names_the_language_and_forbids_changing_facts() -> None:
    prompt = build_translation_prompt(["The amount due is ₹45,000."], "te")
    assert "Telugu" in prompt
    assert "₹45,000" in prompt
    assert "do not add" in prompt.lower()
