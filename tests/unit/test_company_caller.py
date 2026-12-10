"""What is sent to Sarvam to place a call, and what the calling agent must declare."""

import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import aiohttp
import pytest
from pydantic import SecretStr

from arzi.company.caller import SarvamCaller, call_variables
from arzi.company.models import CallTask, Complaint
from arzi.core.config import Settings
from arzi.core.exceptions import ProviderError

NOW = datetime(2026, 12, 10, tzinfo=UTC)
SANDESH = Path(__file__).parents[2] / "sarvam" / "sandesh"


def a_complaint(name: str = "Ramesh Kumar") -> Complaint:
    return Complaint(
        number=101,
        complaint_id="UP-101",
        company="sitara",
        phone="+919000000000",
        call_id="c",
        created_at=NOW,
        updated_at=NOW,
        name=name,
        language="te",
    )


def a_task(kind: str = "ask") -> CallTask:
    return CallTask(
        kind=kind,  # type: ignore[arg-type]
        drafted_by="staff",
        questions=["Which site?", "Who is your supervisor?"],
        message="Your wages were paid.",
        created_at=NOW,
    )


def settings(**more: Any) -> Settings:
    ready = {
        "sarvam_agents_api_key": SecretStr("key"),
        "sarvam_org_id": "org",
        "sarvam_workspace_id": "ws",
        "sarvam_caller_app_id": "Sandesh-1",
        "sarvam_caller_version": 3,
        "sarvam_connection_id": "line",
    }
    return Settings(_env_file=None, **{**ready, **more})


class Sarvam:
    """Stands in for aiohttp's session."""

    status = 200
    reply: Any = {"attempt_id": "a-1"}  # noqa: RUF012
    sent: dict[str, Any] = {}  # noqa: RUF012

    def __init__(self, **_: Any) -> None: ...
    async def __aenter__(self) -> Sarvam:
        return self

    async def __aexit__(self, *_: object) -> None: ...
    async def json(self) -> Any:
        return self.reply

    def post(self, url: str, **sent: Any) -> Sarvam:
        Sarvam.sent = {"url": url, **sent}
        return self


async def test_the_call_carries_everything_the_agent_needs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(aiohttp, "ClientSession", Sarvam)
    task = a_task("confirm")
    assert await SarvamCaller(settings()).dial(a_complaint(), task) == "a-1"
    body = Sarvam.sent["json"]
    assert body["app_config"]["app_id"] == "Sandesh-1"
    assert body["app_config"]["app_version"] == 3
    assert body["app_config"]["app_overrides"] == {"initial_language_name": "Telugu"}
    assert body["app_config"]["agent_variables"]["call_details"] == "Your wages were paid."
    assert body["user_config"] == {"user_phone_number": "+919000000000"}
    assert body["webhook_config"]["metadata"] == {
        "complaint": 101,
        "task": task.task_id,
        "token": task.token,
    }
    assert Sarvam.sent["headers"] == {"X-API-Key": "key"}


async def test_a_refused_call_is_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(aiohttp, "ClientSession", Sarvam)
    monkeypatch.setattr(Sarvam, "status", 402)
    with pytest.raises(ProviderError):
        await SarvamCaller(settings()).dial(a_complaint(), a_task())


@pytest.mark.parametrize(
    "missing", ["sarvam_caller_app_id", "sarvam_caller_version", "sarvam_connection_id"]
)
async def test_nobody_is_called_until_calling_is_set_up(missing: str) -> None:
    caller = SarvamCaller(settings(**{missing: None}))
    assert not caller.ready
    with pytest.raises(ProviderError):
        await caller.dial(a_complaint(), a_task())


def test_questions_are_numbered_for_the_agent() -> None:
    said = call_variables(a_complaint(), a_task(), "Sitara")["call_details"]
    assert said == "Question 1: Which site? Question 2: Who is your supervisor?"


def test_an_employee_without_a_name_is_still_greeted() -> None:
    sent = call_variables(a_complaint(name=""), a_task(), "Sitara")
    assert sent["worker_name"] == "the person who called us"


def test_the_agents_words_use_only_what_each_call_sends() -> None:
    sent = set(call_variables(a_complaint(), a_task(), "Sitara"))
    sent.add("farewell")  # farewell.txt, written into the prompt when it is shipped
    for name in ("prompt.txt", "greeting.txt"):
        used = re.findall(r"{{(\w+)}}", (SANDESH / name).read_text(encoding="utf-8"))
        assert used and set(used) <= sent
