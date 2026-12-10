"""Sarvam's text model: a question in, an answer in a fixed JSON shape out."""

import json
from typing import Any

import aiohttp

from arzi.core.config import Settings
from arzi.core.exceptions import KeyNotSetError, ProviderError

CHAT_URL = "https://api.sarvam.ai/v1/chat/completions"
TIMEOUT = aiohttp.ClientTimeout(total=60)


async def ask_json(
    system: str, user: str, name: str, schema: dict[str, Any], settings: Settings
) -> dict[str, Any]:
    """The model's answer as a dict of ``schema``'s shape. Raises ``ProviderError`` when Sarvam
    fails or answers with something that is not JSON, ``KeyNotSetError`` without a key."""
    if not settings.sarvam_api_key or not settings.sarvam_api_key.get_secret_value():
        raise KeyNotSetError("SARVAM")
    body = {
        "model": settings.review_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.1,
        "max_tokens": 2500,
        "reasoning_effort": None,  # off: quicker, and steadier at filling a fixed shape
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": name, "schema": schema, "strict": True},
        },
    }
    headers = {"api-subscription-key": settings.sarvam_api_key.get_secret_value()}
    try:
        async with (
            aiohttp.ClientSession(timeout=TIMEOUT) as http,
            http.post(CHAT_URL, json=body, headers=headers) as resp,
        ):
            if resp.status != 200:
                raise ProviderError(f"the text model failed with status {resp.status}")
            data = await resp.json()
        answer = json.loads(data["choices"][0]["message"]["content"])
    except (aiohttp.ClientError, TimeoutError) as exc:
        raise ProviderError(f"the text model could not be reached: {exc!r}") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise ProviderError("the text model's answer could not be read") from exc
    if not isinstance(answer, dict):
        raise ProviderError("the text model's answer could not be read")
    return answer
