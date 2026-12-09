"""A recording run adds its characters to the day's speech count (and only with a database)."""

import importlib.util
from datetime import date
from pathlib import Path

from arzi.calls.store import MemoryCallStore
from arzi.core.config import Settings

ROOT = Path(__file__).resolve().parent.parent.parent


def generator():
    spec = importlib.util.spec_from_file_location(
        "generate_ui_voice", ROOT / "scripts" / "generate_ui_voice.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


async def test_recorded_characters_are_counted_when_a_database_is_configured(monkeypatch) -> None:
    gen = generator()
    store = MemoryCallStore()
    monkeypatch.setattr(gen, "make_store", lambda settings: store)
    await gen.count_spend(Settings(_env_file=None, ARZI_USE_DYNAMODB="true"), 2850)
    (today,) = await store.usage(date(2000, 1, 1), date(2100, 1, 1))
    assert (today.tts, today.transliterate) == (2850, 0)


async def test_without_a_database_nothing_is_written_and_it_says_so(capsys, monkeypatch) -> None:
    gen = generator()
    store = MemoryCallStore()
    monkeypatch.setattr(gen, "make_store", lambda settings: store)
    await gen.count_spend(Settings(_env_file=None), 100)
    assert await store.usage(date(2000, 1, 1), date(2100, 1, 1)) == []
    assert "NOT counted" in capsys.readouterr().out
