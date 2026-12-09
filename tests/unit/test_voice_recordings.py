"""The recorded phrases (static/voice/ui) match the texts the site speaks."""

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
UI = ROOT / "src" / "arzi" / "web" / "static" / "voice" / "ui"


def generator():
    spec = importlib.util.spec_from_file_location(
        "generate_ui_voice", ROOT / "scripts" / "generate_ui_voice.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_recording_is_named_by_its_text_and_has_a_file() -> None:
    gen = generator()
    phrases = json.loads((UI / "phrases.json").read_text(encoding="utf-8"))
    index = set(json.loads((UI / "index.json").read_text(encoding="utf-8")))
    assert index == set(phrases)
    for key, item in phrases.items():
        assert gen.phrase_key(item["lang"], item["text"]) == key  # the browser derives the same
        assert (UI / f"{key}.mp3").stat().st_size > 1000, item["text"]


@pytest.mark.skipif(
    subprocess.run(["node", "--version"], capture_output=True).returncode != 0, reason="needs node"
)
def test_every_fixed_phrase_the_site_speaks_has_a_recording() -> None:
    gen = generator()
    missing = [
        (lang, text[:40])
        for lang, text in gen.collect()
        if not (UI / f"{gen.phrase_key(lang, text)}.mp3").exists()
    ]
    assert not missing, f"run scripts/generate_ui_voice.py --apply: {missing}"
