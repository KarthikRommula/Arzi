"""Record the website's fixed spoken phrases once, so the site plays files instead of paying
Sarvam every time a phrase is spoken.

Which phrases: the guide's steps and the app's two spoken error lines (read by
`scripts/export_voice_phrases.mjs`), and the language names
and the language names on the language chips. A letter is not recorded: it differs for every
caller and is still read aloud live through ``/api/tts``.

Each phrase becomes ``static/voice/ui/<key>.mp3``, where ``<key>`` is the first 16 hex digits of
SHA-256 of ``"<lang>|<text>"`` (the browser computes the same, in sound.js). ``index.json`` lists
the keys on disk so the browser only asks for a file that exists, and ``phrases.json`` says which
text each key is, for reading.

    uv run python scripts/generate_ui_voice.py            # dry run: list what is missing, no cost
    uv run python scripts/generate_ui_voice.py --apply    # record the missing ones (Sarvam charges
                                                          # ₹2 per 1,000 characters, once)
    uv run python scripts/generate_ui_voice.py --apply --force   # record every phrase again

Recording costs Sarvam credits, so with a database configured (ARZI_USE_DYNAMODB) the characters are
added to today's speech count and appear in the Admin portal's "Website voice" line.

Re-run it whenever a guide step, an error line or a language name changes. Needs ``node`` (to read
the texts) and ``ffmpeg`` (WAV to MP3) on the PATH, and SARVAM_API_KEY from ``.env``.
"""

import argparse
import asyncio
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from arzi.calls.analytics import INDIA  # noqa: E402
from arzi.calls.store import make_store  # noqa: E402
from arzi.core.config import Settings  # noqa: E402
from arzi.services.sarvam_voice import synthesize  # noqa: E402
from arzi.web.app import LANGUAGES  # noqa: E402

OUT = ROOT / "src" / "arzi" / "web" / "static" / "voice" / "ui"
PRICE_PER_1K = 2  # rupees per 1,000 characters (Sarvam, before GST)


def phrase_key(lang: str, text: str) -> str:
    """The file name's stem: must match ``phraseKey`` in sound.js."""
    return hashlib.sha256(f"{lang}|{text}".encode()).hexdigest()[:16]


def collect() -> list[tuple[str, str]]:
    """Every (language, text) to record: the guide, the spoken errors, the language names."""
    raw = subprocess.run(
        ["node", str(ROOT / "scripts" / "export_voice_phrases.mjs")],
        capture_output=True,
        text=True,
        check=True,
        encoding="utf-8",
    ).stdout
    found: dict[str, list[str]] = json.loads(raw)
    phrases = [(lang, text) for lang, texts in found.items() for text in texts]
    # a language's chip speaks its own name, in its own voice
    phrases += [(item["code"], item["label"]) for item in LANGUAGES]
    return list(dict.fromkeys(phrases))


def to_mp3(wav: bytes, target: Path) -> None:
    """Mono MP3 at 48 kbit/s: plenty for speech, about 25 KB for a sentence."""
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "speech.wav"
        source.write_bytes(wav)
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(source),
                "-ac",
                "1",
                "-b:a",
                "48k",
                str(target),
            ],
            check=True,
        )


async def count_spend(settings: Settings, chars: int) -> None:
    """Add the characters just recorded to today's speech count, so the Admin portal's
    "Website voice" line includes what recording cost (Sarvam charges per character)."""
    if not (settings.use_dynamodb or settings.dynamodb_endpoint):
        print(
            f"{chars} characters recorded but NOT counted: no database is configured here "
            "(set ARZI_USE_DYNAMODB=true and the AWS profile to count them)."
        )
        return
    await make_store(settings).add_usage(datetime.now(INDIA).date(), "tts", chars)
    rupees = chars * PRICE_PER_1K / 1000
    print(f"Counted {chars} characters in today's speech use (about ₹{rupees:.2f}).")


async def main() -> int:
    p = argparse.ArgumentParser(description="Record the website's fixed spoken phrases.")
    p.add_argument(
        "--apply", action="store_true", help="record the missing phrases (costs Sarvam credits)"
    )
    p.add_argument(
        "--force", action="store_true", help="record every phrase again, not only the missing"
    )
    args = p.parse_args()

    phrases = collect()
    todo = [
        (lang, text)
        for lang, text in phrases
        if args.force or not (OUT / f"{phrase_key(lang, text)}.mp3").exists()
    ]
    chars = sum(len(text) for _, text in todo)
    print(
        f"{len(phrases)} phrases, {len(todo)} to record, {chars} characters "
        f"(about ₹{chars * PRICE_PER_1K / 1000:.2f})."
    )
    for lang, text in todo:
        print(f"  [{lang}] {text[:70]}")
    if not args.apply:
        print("Dry run: nothing recorded. Add --apply to record them.")
        return 0
    if todo and not (shutil.which("ffmpeg")):
        print("ffmpeg is not on the PATH.", file=sys.stderr)
        return 1

    OUT.mkdir(parents=True, exist_ok=True)
    settings = Settings()
    for lang, text in todo:
        wav = await synthesize(text, lang, settings)
        to_mp3(wav, OUT / f"{phrase_key(lang, text)}.mp3")
        print(f"  recorded [{lang}] {text[:50]}")

    if todo:
        await count_spend(settings, chars)
    keys = {phrase_key(lang, text): {"lang": lang, "text": text} for lang, text in phrases}
    on_disk = sorted(k for k in keys if (OUT / f"{k}.mp3").exists())
    (OUT / "index.json").write_text(json.dumps(on_disk), encoding="utf-8")
    (OUT / "phrases.json").write_text(
        json.dumps({k: keys[k] for k in on_disk}, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    stale = sorted(f.stem for f in OUT.glob("*.mp3") if f.stem not in keys)
    print(
        f"{len(on_disk)} recordings in index.json."
        + (f" Unused files: {', '.join(stale)}" if stale else "")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
