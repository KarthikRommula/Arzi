"""Record the landing page's demo call: Ramesh Kumar's complaint, from Suno's call to Sandesh's.

The lines live in ``static/voice/demo/demo.json`` (``file``, ``speaker``, ``lang``, ``text``, and
``en``, the English shown under each line). Each speaker has its own Bulbul voice, the same ones
the agents use on calls where there is one: Suno is Kavitha, Sandesh is Shubh, and Ramesh, the
employee, is Tarun.

    uv run python scripts/generate_demo_voice.py            # dry run: list what is missing, no cost
    uv run python scripts/generate_demo_voice.py --apply    # record the missing lines
    uv run python scripts/generate_demo_voice.py --apply --force   # record every line again

Sarvam charges ₹2 per 1,000 characters. With a database configured the characters are added to
today's speech count, like ``generate_ui_voice.py``. Needs ``ffmpeg`` on the PATH and
SARVAM_API_KEY from ``.env``.
"""

import argparse
import asyncio
import base64
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from generate_ui_voice import PRICE_PER_1K, count_spend, to_mp3  # noqa: E402

from arzi.core.config import Settings  # noqa: E402
from arzi.services.sarvam_voice import (  # noqa: E402
    VOICE_SAMPLE_RATE,
    _key,
    _request,
    sarvam_code,
)

DEMO = ROOT / "src" / "arzi" / "web" / "static" / "voice" / "demo"
VOICES = {
    "suno": "kavitha_te_conversation",
    "sandesh": "shubh_enhi_banking",
    "ramesh": "tarun_te_narration",
}


async def speak(text: str, lang: str, speaker: str, settings: Settings) -> bytes:
    """WAV bytes for one line in one speaker's voice."""
    reply = await _request(
        {
            "text": text,
            "language_code": sarvam_code(lang),
            "model": settings.tts_model,
            "speaker": VOICES[speaker],
            "pace": 1.0,
            "speech_sample_rate": VOICE_SAMPLE_RATE,
        },
        _key(settings),
    )
    audios = reply.get("audios")
    if not isinstance(audios, list) or not audios or not isinstance(audios[0], str):
        raise RuntimeError(f"no audio for {text[:40]!r}")
    return base64.b64decode(audios[0])


async def main() -> int:
    p = argparse.ArgumentParser(description="Record the landing page's demo call.")
    p.add_argument("--apply", action="store_true", help="record (costs Sarvam credits)")
    p.add_argument("--force", action="store_true", help="record every line again")
    args = p.parse_args()

    lines = json.loads((DEMO / "demo.json").read_text(encoding="utf-8"))
    todo = [ln for ln in lines if args.force or not (DEMO / ln["file"]).exists()]
    chars = sum(len(ln["text"]) for ln in todo)
    print(
        f"{len(lines)} lines, {len(todo)} to record, {chars} characters "
        f"(about ₹{chars * PRICE_PER_1K / 1000:.2f})."
    )
    for ln in todo:
        print(f"  {ln['file']} [{ln['speaker']}] {ln['text'][:60]}")
    if not args.apply:
        print("Dry run: nothing recorded. Add --apply to record them.")
        return 0
    if todo and not shutil.which("ffmpeg"):
        print("ffmpeg is not on the PATH.", file=sys.stderr)
        return 1

    settings = Settings()
    for ln in todo:
        wav = await speak(ln["text"], ln["lang"], ln["speaker"], settings)
        to_mp3(wav, DEMO / ln["file"])
        print(f"  recorded {ln['file']}")
    if chars:
        await count_spend(settings, chars)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
