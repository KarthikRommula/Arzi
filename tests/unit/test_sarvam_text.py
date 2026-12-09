"""English letters for names and places: which values need it, and when nothing is sent."""

import pytest

from arzi.core.config import Settings
from arzi.core.exceptions import KeyNotSetError
from arzi.services.sarvam_text import _capitalised, romanize, script_language


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("హైదరాబాద్", "te-IN"),
        ("रमेश", "hi-IN"),
        ("சென்னை", "ta-IN"),
        ("ಬೆಂಗಳೂರು", "kn-IN"),
        ("Birla హైదరాబాద్", "te-IN"),
        ("Karthik", None),
        ("₹50,000", None),
    ],
)
def test_script_language_finds_the_callers_script(text: str, code: str | None) -> None:
    assert script_language(text) == code


def test_names_get_a_capital_letter() -> None:
    assert _capitalised("manager") == "Manager"
    assert _capitalised("birla construction") == "Birla Construction"
    assert _capitalised("SBI bank") == "SBI Bank"  # capitals already there are kept


async def test_latin_text_is_returned_without_a_request() -> None:
    assert await romanize("Karthik", Settings(_env_file=None)) == "Karthik"


async def test_without_a_sarvam_key_it_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    with pytest.raises(KeyNotSetError):
        await romanize("కార్తీక్", Settings(_env_file=None))
