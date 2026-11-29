"""Letter translation with a LiveKit Inference LLM (the same LiveKit keys as the call).

The model gets the letter's paragraphs and must return a JSON array with exactly one
translation per paragraph. Anything else is rejected, so a half-translated letter is never
shown as if it were complete.
"""

import json
import re

from livekit.agents import inference, llm, utils

from arzi.core.config import Settings
from arzi.core.exceptions import KeyNotSetError, ProviderError
from arzi.domain.prompts import LANGUAGE_NAMES

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def build_translation_prompt(paragraphs: list[str], target: str) -> str:
    """The instruction sent to the model for one letter."""
    language = LANGUAGE_NAMES.get(target, target)
    return (
        f"Translate each paragraph of this formal complaint letter into {language}, in a "
        "formal but simple register that an ordinary person understands. Translate "
        "faithfully: do not add, remove or change any name, amount, number, date or fact; keep "
        "amounts and numbers exactly as written. Reply with ONLY a JSON array of strings, one "
        f"translated paragraph per input paragraph, in the same order ({len(paragraphs)} items)."
        "\n\nParagraphs:\n" + json.dumps(paragraphs, ensure_ascii=False)
    )


def parse_translation(raw: str, expected: int) -> list[str]:
    """Read the model's JSON array; raise ``ProviderError`` unless it is exactly right."""
    text = _FENCE.sub("", raw.strip()).strip()
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ProviderError("translation was not valid JSON") from exc
    if not isinstance(data, list) or len(data) != expected:
        raise ProviderError("translation had the wrong number of paragraphs")
    if not all(isinstance(item, str) and item.strip() for item in data):
        raise ProviderError("translation contained an empty or non-text paragraph")
    return data


async def translate_paragraphs(paragraphs: list[str], target: str, settings: Settings) -> list[str]:
    """Translate ``paragraphs`` into ``target`` (a language code such as "te")."""
    if not settings.livekit_ready:
        raise KeyNotSetError("LIVEKIT")
    assert settings.livekit_api_key and settings.livekit_api_secret
    chat = llm.ChatContext()
    chat.add_message(role="user", content=build_translation_prompt(paragraphs, target))
    try:
        # Inside the agent's job an HTTP session already exists; open one for standalone use.
        async with utils.http_context.open():
            model = inference.LLM(
                model=settings.llm_model,
                api_key=settings.livekit_api_key,
                api_secret=settings.livekit_api_secret.get_secret_value(),
            )
            reply = await model.chat(chat_ctx=chat).collect()
            await model.aclose()
    except Exception as exc:  # network or provider failure: report, never crash the agent
        raise ProviderError(f"translation failed: {exc}") from exc
    return parse_translation(reply.text or "", len(paragraphs))
