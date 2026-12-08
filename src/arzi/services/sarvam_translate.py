"""Letter translation with Sarvam Translate (formal register).

Each paragraph is translated on its own, all at once, so a long letter takes about as long as
its longest paragraph. Numbers stay as digits, and a translation that lost any number of the
original (an amount, a phone number, a date) is rejected: a half-right letter is never shown
as if it were complete.
"""

import asyncio
import re

import aiohttp

from arzi.core.config import Settings
from arzi.core.exceptions import KeyNotSetError, ProviderError
from arzi.services.sarvam_voice import sarvam_code

TRANSLATE_URL = "https://api.sarvam.ai/translate"
# Longest input Sarvam accepts in one request, per model.
MAX_INPUT_CHARS = {"sarvam-translate:v1": 2000, "mayura:v1": 1000}
TIMEOUT = aiohttp.ClientTimeout(total=30)

_SENTENCE_END = re.compile(r"(?<=[.!?।])\s+")
_DIGITS = re.compile(r"\d+")


def split_for_request(text: str, limit: int) -> list[str]:
    """Split ``text`` at sentence ends into pieces no longer than ``limit``. A single
    sentence longer than the limit is cut at the limit as a last resort."""
    if len(text) <= limit:
        return [text]
    pieces: list[str] = []
    current = ""
    for sentence in _SENTENCE_END.split(text):
        while len(sentence) > limit:
            if current:
                pieces.append(current)
                current = ""
            pieces.append(sentence[:limit])
            sentence = sentence[limit:]
        candidate = f"{current} {sentence}".strip()
        if len(candidate) <= limit:
            current = candidate
        else:
            pieces.append(current)
            current = sentence
    if current:
        pieces.append(current)
    return pieces


def numbers_in(text: str) -> list[str]:
    """Every number in ``text``, ignoring the commas inside amounts such as 45,000."""
    return sorted(_DIGITS.findall(text.replace(",", "")))


def check_numbers_kept(source: str, translated: str) -> None:
    """Raise ``ProviderError`` if the translation lost or changed any number."""
    if numbers_in(source) != numbers_in(translated):
        raise ProviderError("translation changed a number in the letter")


async def _request(http: aiohttp.ClientSession, payload: dict[str, str], key: str) -> str:
    """One call to Sarvam Translate; returns the translated text."""
    headers = {"api-subscription-key": key, "Content-Type": "application/json"}
    async with http.post(TRANSLATE_URL, json=payload, headers=headers) as resp:
        if resp.status != 200:
            raise ProviderError(f"translation failed with status {resp.status}")
        body = await resp.json()
    text = body.get("translated_text") if isinstance(body, dict) else None
    if not isinstance(text, str) or not text.strip():
        raise ProviderError("translation came back empty")
    return text


async def _translate_one(
    http: aiohttp.ClientSession, text: str, source: str, target: str, settings: Settings, key: str
) -> str:
    if not text.strip():
        return text
    limit = MAX_INPUT_CHARS[settings.translate_model]
    parts = await asyncio.gather(
        *(
            _request(
                http,
                {
                    "input": piece,
                    "source_language_code": sarvam_code(source),
                    "target_language_code": sarvam_code(target),
                    "model": settings.translate_model,
                    "mode": "formal",
                    "numerals_format": "international",
                },
                key,
            )
            for piece in split_for_request(text, limit)
        )
    )
    translated = " ".join(parts)
    check_numbers_kept(text, translated)
    return translated


async def translate_paragraphs(
    paragraphs: list[str], target: str, settings: Settings, *, source: str = "en"
) -> list[str]:
    """Translate ``paragraphs`` from ``source`` into ``target`` (codes such as "en", "te")."""
    if not settings.sarvam_api_key or not settings.sarvam_api_key.get_secret_value():
        raise KeyNotSetError("SARVAM")
    if target == source:
        return list(paragraphs)
    key = settings.sarvam_api_key.get_secret_value()
    try:
        async with aiohttp.ClientSession(timeout=TIMEOUT) as http:
            return list(
                await asyncio.gather(
                    *(_translate_one(http, p, source, target, settings, key) for p in paragraphs)
                )
            )
    except ProviderError:
        raise
    except Exception as exc:  # network failure: report, never crash the agent
        raise ProviderError(f"translation failed: {exc}") from exc
