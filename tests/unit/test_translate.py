"""Letter translation through Sarvam Translate: every number survives, nothing half-done."""

import pytest

from arzi.core.config import Settings
from arzi.core.exceptions import KeyNotSetError, ProviderError
from arzi.services import sarvam_translate
from arzi.services.sarvam_translate import (
    check_numbers_kept,
    numbers_in,
    split_for_request,
    translate_paragraphs,
)


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    monkeypatch.delenv("ARZI_TRANSLATE_MODEL", raising=False)
    return Settings(_env_file=None)


def test_numbers_ignore_commas_inside_amounts() -> None:
    assert numbers_in("₹45,000 for 3 months, call 98765 43210") == sorted(
        ["45000", "3", "98765", "43210"]
    )


def test_a_lost_or_changed_number_is_rejected() -> None:
    check_numbers_kept("₹45,000 for 3 months", "3 నెలలకు ₹45000")
    with pytest.raises(ProviderError):
        check_numbers_kept("₹45,000 for 3 months", "3 నెలలకు ₹4500")
    with pytest.raises(ProviderError):
        check_numbers_kept("₹45,000 for 3 months", "నెలలకు ₹45000")


def test_long_text_is_split_at_sentence_ends_within_the_limit() -> None:
    text = "One sentence here. " * 30
    pieces = split_for_request(text.strip(), 100)
    assert all(len(p) <= 100 for p in pieces)
    assert " ".join(pieces).split() == text.split()


def test_one_overlong_sentence_is_cut_at_the_limit() -> None:
    pieces = split_for_request("x" * 250, 100)
    assert [len(p) for p in pieces] == [100, 100, 50]


async def test_each_paragraph_is_translated_formally_with_digits(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[dict[str, str]] = []

    async def fake_request(http: object, payload: dict[str, str], key: str) -> str:
        sent.append(payload)
        return "TE:" + payload["input"]

    monkeypatch.setattr(sarvam_translate, "_request", fake_request)
    out = await translate_paragraphs(["Amount ₹45,000.", "", "Thank you."], "te", settings)
    assert out == ["TE:Amount ₹45,000.", "", "TE:Thank you."]
    assert len(sent) == 2  # the empty paragraph costs nothing
    assert all(p["target_language_code"] == "te-IN" for p in sent)
    assert all(p["source_language_code"] == "en-IN" for p in sent)
    assert all(p["mode"] == "formal" and p["numerals_format"] == "international" for p in sent)
    assert all(p["model"] == "sarvam-translate:v1" for p in sent)


async def test_same_language_needs_no_translation(settings: Settings) -> None:
    assert await translate_paragraphs(["Hello"], "en", settings) == ["Hello"]


async def test_no_key_says_key_not_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    with pytest.raises(KeyNotSetError):
        await translate_paragraphs(["Hello"], "te", Settings(_env_file=None))


async def test_provider_failure_is_reported_not_shown(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(http: object, payload: dict[str, str], key: str) -> str:
        raise ConnectionError("down")

    monkeypatch.setattr(sarvam_translate, "_request", broken)
    with pytest.raises(ProviderError):
        await translate_paragraphs(["Hello"], "te", settings)
