"""Sarvam speech for the website: the spoken guide and reading the letter aloud.

The voice agent itself runs on Sarvam's hosted platform; this module only turns short texts
into audio with Bulbul v4 Flash, one persona voice per language.
"""

import base64

import aiohttp

from arzi.core.config import Settings
from arzi.core.exceptions import KeyNotSetError, ProviderError

TTS_URL = "https://api.sarvam.ai/text-to-speech"
TIMEOUT = aiohttp.ClientTimeout(total=30)

# Arzi's language codes to the BCP-47 codes Sarvam expects.
SARVAM_CODES: dict[str, str] = {
    "en": "en-IN",
    "hi": "hi-IN",
    "te": "te-IN",
    "ta": "ta-IN",
    "kn": "kn-IN",
    "mr": "mr-IN",
    "bn": "bn-IN",
}

# High enough for a browser; the REST API returns WAV at this rate.
VOICE_SAMPLE_RATE = 24000


def sarvam_code(lang: str) -> str:
    """BCP-47 code for an Arzi language code (English for anything unknown)."""
    return SARVAM_CODES.get(lang, "en-IN")


def _key(settings: Settings) -> str:
    if not settings.sarvam_api_key or not settings.sarvam_api_key.get_secret_value():
        raise KeyNotSetError("SARVAM")
    return settings.sarvam_api_key.get_secret_value()


async def _request(payload: dict[str, object], key: str) -> dict[str, object]:
    """One call to Sarvam text-to-speech; returns the JSON reply."""
    headers = {"api-subscription-key": key, "Content-Type": "application/json"}
    try:
        async with (
            aiohttp.ClientSession(timeout=TIMEOUT) as http,
            http.post(TTS_URL, json=payload, headers=headers) as resp,
        ):
            if resp.status != 200:
                raise ProviderError(f"speech failed with status {resp.status}")
            return await resp.json()
    except (aiohttp.ClientError, TimeoutError) as exc:
        raise ProviderError(f"speech failed: {exc}") from exc


async def synthesize(text: str, lang: str, settings: Settings) -> bytes:
    """WAV bytes for ``text`` spoken in ``lang`` with that language's voice."""
    payload: dict[str, object] = {
        "text": text,
        "language_code": sarvam_code(lang),
        "model": settings.tts_model,
        "speaker": settings.voice_for(lang),
        "pace": settings.tts_pace,
        "speech_sample_rate": VOICE_SAMPLE_RATE,
    }
    reply = await _request(payload, _key(settings))
    audios = reply.get("audios")
    if not isinstance(audios, list) or not audios or not isinstance(audios[0], str):
        raise ProviderError("speech returned no audio")
    return base64.b64decode(audios[0])
