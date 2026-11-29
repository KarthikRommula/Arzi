"""Speech through LiveKit Inference (Gemini TTS by default), using the LiveKit Cloud keys.

Used for the picture guide and for reading the letter after a call, when the browser has no
natural voice for a language (Telugu on Windows, for example). Gemini's voices speak Telugu,
Hindi and the other Indian languages natively. Billed to the LiveKit Inference credit.
"""

import aiohttp
from livekit import rtc
from livekit.agents import inference

from arzi.core.config import Settings
from arzi.core.exceptions import KeyNotSetError, ProviderError


async def synthesize_with_livekit(text: str, lang: str, settings: Settings) -> bytes:
    """Return WAV bytes for ``text`` spoken in ``lang``."""
    if not settings.livekit_ready:
        raise KeyNotSetError("LIVEKIT")
    assert settings.livekit_api_key and settings.livekit_api_secret
    try:
        async with aiohttp.ClientSession() as http:
            tts = inference.TTS(
                model=settings.guide_tts_model,
                voice=settings.guide_tts_voice,
                language=lang,
                api_key=settings.livekit_api_key,
                api_secret=settings.livekit_api_secret.get_secret_value(),
                http_session=http,
            )
            frames = [ev.frame async for ev in tts.synthesize(text)]
            await tts.aclose()
    except Exception as exc:  # network or provider failure: report, never crash the request
        raise ProviderError(f"speech failed: {exc}") from exc
    if not frames:
        raise ProviderError("speech returned no audio")
    return rtc.combine_audio_frames(frames).to_wav_bytes()
