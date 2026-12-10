"""Places one call to a worker, through Sarvam's instant outbound API.

The call is made by a second Sarvam agent, which only makes these calls; what to say
comes with each call as its variables. Nothing is called unless staff approved it (``CompanyDesk``).
"""

from typing import Protocol

import aiohttp

from arzi.company.models import CallTask, Complaint
from arzi.core.config import Settings
from arzi.core.exceptions import ProviderError

TIMEOUT = aiohttp.ClientTimeout(total=20)
LANGUAGES = {"en": "English", "hi": "Hindi", "te": "Telugu", "ta": "Tamil", "kn": "Kannada"}
WEBHOOK_PATH = "/api/company/calls/webhook"


class Caller(Protocol):
    @property
    def ready(self) -> bool: ...

    async def dial(self, c: Complaint, task: CallTask) -> str:
        """Place the call; returns Sarvam's id for the attempt."""


def call_variables(c: Complaint, task: CallTask, company_name: str) -> dict[str, str]:
    """What the calling agent knows about this call (its variables must have these names)."""
    if task.kind == "ask":
        details = " ".join(f"Question {i}: {q}" for i, q in enumerate(task.questions, 1))
    else:
        details = task.message
    return {
        "company_name": company_name,
        "worker_name": c.name or "the person who called us",
        "complaint_number": c.spoken_id,
        "call_kind": task.kind,
        "call_details": details,
        "task_id": task.task_id,
    }


class SarvamCaller:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def ready(self) -> bool:
        return self._settings.caller_ready

    async def dial(self, c: Complaint, task: CallTask) -> str:
        s = self._settings
        if not s.caller_ready or s.sarvam_agents_api_key is None:
            raise ProviderError("calls to workers are not set up")
        url = (
            f"{s.sarvam_analytics_base}/api/outbounds/v1/orgs/{s.sarvam_org_id}"
            f"/workspaces/{s.sarvam_workspace_id}/outbounds"
        )
        body = {
            "app_config": {
                "app_id": s.sarvam_caller_app_id,
                "app_version": s.sarvam_caller_version,
                "connection_config": {
                    "connection_id": s.sarvam_connection_id,
                    "agent_phone_number": s.helpline,
                },
                "agent_variables": call_variables(c, task, s.company_name),
                "app_overrides": {
                    "initial_language_name": LANGUAGES.get(c.language or "en", "English")
                },
            },
            "user_config": {"user_phone_number": c.phone},
            "webhook_config": {
                "url": f"{s.public_url}{WEBHOOK_PATH}",
                "metadata": {"complaint": c.number, "task": task.task_id, "token": task.token},
            },
        }
        headers = {"X-API-Key": s.sarvam_agents_api_key.get_secret_value()}
        try:
            async with (
                aiohttp.ClientSession(timeout=TIMEOUT) as http,
                http.post(url, json=body, headers=headers) as resp,
            ):
                if resp.status != 200:
                    raise ProviderError(f"the call was refused with status {resp.status}")
                data = await resp.json()
        except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
            raise ProviderError(f"the call could not be placed: {exc!r}") from exc
        return str(data.get("attempt_id") or "") if isinstance(data, dict) else ""
