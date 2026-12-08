"""Routes the Sarvam agent and the website call use.

- ``POST /api/agent/{tool}``: the agent's tools (only from Sarvam's published addresses).
- ``POST /api/sarvam/webhook``: end of a phone call; makes the server read finished calls now.
- ``POST /api/web/start`` and ``/api/web/end``: a website call, filed under the typed number.
- ``GET /api/sarvam/orgs/.../url``: the Web SDK's only HTTP request, with our key added here so
  it never reaches the browser.
- ``GET /api/live/{phone}``: the open call's letter and facts, pushed as they change.
"""

import asyncio
import contextlib
import json
import logging
from collections.abc import AsyncIterator

import aiohttp
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel

from arzi.calls.phone import normalize_caller
from arzi.calls.service import (
    BadCallerError,
    BadToolInputError,
    CallInProgressError,
    UnknownToolError,
)
from arzi.web.deps import Services, Svc, client_ip

logger = logging.getLogger(__name__)
router = APIRouter()
RUNTIME_BASE = "https://apps.sarvam.ai/api/app-runtime/"
PING_SECONDS = 15


def _remote_ip(request: Request) -> str:
    """The address that connected to Lightsail: its load balancer appends it last to
    X-Forwarded-For, so earlier entries (which a client can forge) are ignored."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else ""


def _from_sarvam(request: Request, s: Services) -> bool:
    """Tool requests are accepted only from Sarvam's published addresses."""
    return _remote_ip(request) in s.settings.sarvam_tool_ips


@router.post("/api/agent/{tool}")
async def agent_tool(tool: str, request: Request, s: Svc) -> JSONResponse:
    if not _from_sarvam(request, s):
        logger.warning("tool request refused from %s", _remote_ip(request))
        raise HTTPException(status_code=401, detail="unauthorized")
    try:
        body = await request.json()
    except ValueError:
        body = {}
    if not isinstance(body, dict):
        body = {}
    try:
        reply = await s.calls.handle(tool, body)
    except UnknownToolError as exc:
        raise HTTPException(status_code=404, detail="unknown tool") from exc
    except (BadCallerError, BadToolInputError) as exc:
        raise HTTPException(status_code=422, detail=type(exc).__name__) from exc
    return JSONResponse(json.loads(json.dumps(reply, default=str)))


@router.post("/api/sarvam/webhook")
async def sarvam_webhook(s: Svc) -> dict[str, str]:
    """The body is not trusted: the server reads finished calls from Sarvam itself."""
    s.sync.poke()
    return {"status": "ok"}


class WebStartIn(BaseModel):
    phone: str


@router.post("/api/web/start")
async def web_start(body: WebStartIn, request: Request, s: Svc) -> dict[str, object]:
    live, reason = s.live_status()
    if not live:
        raise HTTPException(status_code=503, detail=reason)
    if not s.web_call_limiter.allow(client_ip(request)):
        raise HTTPException(status_code=429, detail="too many calls")
    try:
        rec = await s.calls.start_web(body.phone)
    except BadCallerError as exc:
        raise HTTPException(status_code=422, detail="invalid phone number") from exc
    except CallInProgressError as exc:
        raise HTTPException(status_code=409, detail="this number is on a call now") from exc
    st = s.settings
    return {
        "call_id": rec.call_id,
        "phone": rec.phone,
        "org_id": st.sarvam_org_id,
        "workspace_id": st.sarvam_workspace_id,
        "app_id": st.sarvam_app_id,
    }


@router.post("/api/web/end")
async def web_end(s: Svc) -> dict[str, str]:
    s.sync.poke()
    return {"status": "ok"}


@router.get("/api/sarvam/orgs/{org_id}/workspaces/{workspace_id}/apps/{app_id}/url")
async def sarvam_session_url(
    org_id: str, workspace_id: str, app_id: str, request: Request, s: Svc
) -> Response:
    st = s.settings
    if not st.web_call_ready:
        raise HTTPException(status_code=503, detail="not set up")
    if (org_id, workspace_id, app_id) != (
        st.sarvam_org_id,
        st.sarvam_workspace_id,
        st.sarvam_app_id,
    ):
        raise HTTPException(status_code=404, detail="unknown agent")
    url = f"{RUNTIME_BASE}orgs/{org_id}/workspaces/{workspace_id}/apps/{app_id}/url"
    key = st.sarvam_agents_api_key.get_secret_value() if st.sarvam_agents_api_key else ""
    try:
        async with (
            aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as http,
            http.get(url, params=dict(request.query_params), headers={"X-API-Key": key}) as resp,
        ):
            content = await resp.read()
            return Response(
                content=content,
                status_code=resp.status,
                media_type=resp.headers.get("content-type", "application/json"),
            )
    except (aiohttp.ClientError, TimeoutError) as exc:
        logger.warning("Sarvam session link failed: %s", exc)
        raise HTTPException(status_code=502, detail="voice service unavailable") from exc


def _phone_or_404(phone: str) -> str:
    normalized = normalize_caller(phone)
    if normalized is None:
        raise HTTPException(status_code=404, detail="invalid phone number")
    return normalized


@router.get("/api/live/{phone}/now")
async def live_now(phone: str, s: Svc) -> dict[str, object]:
    payload = await s.calls.payload(_phone_or_404(phone))
    return payload or {"ended": True}


@router.get("/api/live/{phone}")
async def live_stream(phone: str, request: Request, s: Svc) -> StreamingResponse:
    normalized = _phone_or_404(phone)

    async def events() -> AsyncIterator[str]:
        current = await s.calls.payload(normalized)
        if current:
            yield f"data: {json.dumps(current, default=str)}\n\n"
        updates = s.hub.subscribe(normalized)
        try:
            while not await request.is_disconnected():
                try:
                    payload = await asyncio.wait_for(anext(updates), timeout=PING_SECONDS)
                except TimeoutError:
                    yield ": ping\n\n"
                    continue
                yield f"data: {json.dumps(payload, default=str)}\n\n"
        finally:
            with contextlib.suppress(Exception):
                await updates.aclose()

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(events(), media_type="text/event-stream", headers=headers)
