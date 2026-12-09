"""Names and places in English letters, so an English letter never carries Telugu or Hindi script.

The agent passes details to the tools as it heard them, often in the caller's script
("బిర్లా కన్స్ట్రక్షన్స్"). Sarvam's transliteration API writes them in Latin letters
("Birla Constructions"), which reads correctly in the letter and is still spoken naturally.
"""

import aiohttp

from arzi.core.config import Settings
from arzi.core.exceptions import KeyNotSetError, ProviderError

TRANSLITERATE_URL = "https://api.sarvam.ai/transliterate"
# Inside a tool request: the agent waits for the reply, so keep this short.
TIMEOUT = aiohttp.ClientTimeout(total=5)

# Unicode blocks of the scripts Arzi's callers speak, to their Sarvam language codes.
SCRIPTS: tuple[tuple[int, int, str], ...] = (
    (0x0900, 0x097F, "hi-IN"),  # Devanagari
    (0x0B80, 0x0BFF, "ta-IN"),  # Tamil
    (0x0C00, 0x0C7F, "te-IN"),  # Telugu
    (0x0C80, 0x0CFF, "kn-IN"),  # Kannada
)


def script_language(text: str) -> str | None:
    """The Sarvam code of the first Indic script in ``text``; None when it is all Latin."""
    for ch in text:
        point = ord(ch)
        for low, high, code in SCRIPTS:
            if low <= point <= high:
                return code
    return None


def _capitalised(text: str) -> str:
    """ "manager" -> "Manager": names and places start with a capital in a letter."""
    return " ".join(w[:1].upper() + w[1:] for w in text.split())


async def romanize(text: str, settings: Settings) -> str:
    """``text`` in Latin letters; returned unchanged when it has no Indic script.

    Raises ``ProviderError`` when Sarvam cannot be reached or answers with an error, and
    ``KeyNotSetError`` without a Sarvam API key. The caller decides how to fall back.
    """
    source = script_language(text)
    if source is None:
        return text
    if not settings.sarvam_api_key or not settings.sarvam_api_key.get_secret_value():
        raise KeyNotSetError("SARVAM")
    payload = {"input": text, "source_language_code": source, "target_language_code": "en-IN"}
    headers = {"api-subscription-key": settings.sarvam_api_key.get_secret_value()}
    try:
        async with (
            aiohttp.ClientSession(timeout=TIMEOUT) as http,
            http.post(TRANSLITERATE_URL, json=payload, headers=headers) as resp,
        ):
            if resp.status != 200:
                raise ProviderError(f"transliteration failed with status {resp.status}")
            body = await resp.json()
    except (aiohttp.ClientError, TimeoutError) as exc:
        raise ProviderError(f"transliteration failed: {exc}") from exc
    latin = str(body.get("transliterated_text") or "").strip()
    if not latin:
        raise ProviderError("transliteration returned no text")
    return _capitalised(latin)
