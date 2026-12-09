"""Sarvam API use outside calls is counted for the Admin portal; counting never breaks a call."""

from datetime import date

import pytest

from arzi.calls.store import MemoryCallStore
from arzi.core.config import Settings
from arzi.web.deps import Services

EVER = (date(2000, 1, 1), date(2100, 1, 1))


def services(monkeypatch: pytest.MonkeyPatch, tmp_path: object) -> Services:
    monkeypatch.setenv("ARZI_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SARVAM_API_KEY", "sarvam-test-key")
    return Services(Settings(_env_file=None), store=MemoryCallStore())


async def test_only_text_sent_to_sarvam_is_counted(
    monkeypatch: pytest.MonkeyPatch, tmp_path: object
) -> None:
    async def fake_romanize(text: str, settings: Settings) -> str:
        return "Latin"

    monkeypatch.setattr("arzi.web.deps.romanize", fake_romanize)
    s = services(monkeypatch, tmp_path)
    to_latin = s._romanizer()
    assert to_latin is not None
    await to_latin("Karthik")  # already in English letters: Sarvam is not asked
    await to_latin("కార్తీక్")
    (today,) = await s.store.usage(*EVER)
    assert (today.tts, today.transliterate) == (0, len("కార్తీక్"))


async def test_a_store_failure_is_logged_not_raised(
    monkeypatch: pytest.MonkeyPatch, tmp_path: object, caplog: pytest.LogCaptureFixture
) -> None:
    s = services(monkeypatch, tmp_path)

    async def broken(*args: object) -> None:
        raise RuntimeError("DynamoDB unreachable")

    monkeypatch.setattr(s.store, "add_usage", broken)
    await s.count_usage("tts", 10)
    assert "could not count tts usage" in caplog.text
