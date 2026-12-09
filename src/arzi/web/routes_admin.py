"""The admin dashboard: its page, the password sign-in, and the figures behind it.

Every figure is aggregated; no caller's number, transcript or letter is shown here. The page
itself is public (it holds no data); the figures need the session cookie that signing in sets.
"""

import asyncio
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel

from arzi.calls.analytics import INDIA, Analytics, summarize
from arzi.core.config import Settings
from arzi.services.aws_costs import AwsCosts
from arzi.services.extra_costs import ExtraCosts, extra_costs
from arzi.services.sms_costs import SmsCosts
from arzi.web.admin_auth import SESSION_TTL_S, make_token, password_matches, token_is_valid
from arzi.web.deps import Svc, client_ip

router = APIRouter()
ADMIN_PAGE = Path(__file__).parent / "static" / "admin.html"
COOKIE = "arzi_admin"
COOKIE_PATH = "/api/admin"  # the cookie goes only to the admin API, never to the rest of the site


class LoginIn(BaseModel):
    password: str = ""


class SessionOut(BaseModel):
    signed_in: bool
    set_up: bool


class StackItem(BaseModel):
    """One piece of what Arzi runs on."""

    area: Literal[
        "AI models", "Voice platform", "Phone line", "SMS", "Cloud", "Delivery", "Website"
    ]
    name: str
    role: str


class DashboardOut(BaseModel):
    analytics: Analytics  # everything so far, not a period
    since: date  # the first day counted
    aws: AwsCosts | None  # Arzi's AWS bill for the period (None when off or unreadable)
    extras: ExtraCosts  # the number's rent, the domain and Sarvam API use outside calls
    sms: SmsCosts | None  # read from Fast2SMS (None when off or unreadable)
    helpline: str
    website: str
    stack: list[StackItem]


def stack(settings: Settings) -> list[StackItem]:
    """What Arzi runs on, in the order a call passes through it."""
    return [
        StackItem(
            area="AI models",
            name="Saaras v4",
            role="Speech to text: hears the caller in five languages",
        ),
        StackItem(
            area="AI models",
            name="Sarvam-105B",
            role="The language model that holds the conversation",
        ),
        StackItem(
            area="AI models",
            name="Bulbul v4",
            role="Text to speech: Arzi's voice on calls (Kavitha)",
        ),
        StackItem(
            area="AI models",
            name="Bulbul v4 Flash",
            role="Reads the guide and letters aloud on the website",
        ),
        StackItem(
            area="AI models",
            name="Sarvam Transliterate",
            role="Writes names and places in English letters",
        ),
        StackItem(
            area="Voice platform",
            name="Sarvam Voice Agents",
            role="Runs the agent: turn-taking, tools, call records",
        ),
        StackItem(
            area="Phone line",
            name="Sarvam number (Vobiz)",
            role="The inbound line any phone can call",
        ),
        StackItem(area="SMS", name="Fast2SMS", role="Texts the caller when their letter is ready"),
        StackItem(
            area="Cloud",
            name="AWS Lightsail containers",
            role="Runs the website and the server (Mumbai)",
        ),
        StackItem(
            area="Cloud", name="AWS DynamoDB", role="Keeps every call, transcript and letter"
        ),
        StackItem(area="Cloud", name="AWS ECR", role="Stores each release's container image"),
        StackItem(
            area="Delivery", name="GitHub Actions", role="Tests, builds and deploys every change"
        ),
        StackItem(
            area="Website", name="Python 3.14 + FastAPI", role="The server the agent's tools call"
        ),
        StackItem(
            area="Website",
            name="HTML, CSS, JavaScript",
            role="The app and this dashboard, no framework",
        ),
    ]


def _signed_in(request: Request, settings: Settings) -> bool:
    secret = settings.admin_password.get_secret_value() if settings.admin_password else ""
    token = request.cookies.get(COOKIE, "")
    return bool(secret and token) and token_is_valid(token, secret, time.time())


@router.get("/admin", include_in_schema=False)
@router.get("/admin/{section}", include_in_schema=False)
async def admin_page(section: str = "") -> FileResponse:
    """Overview (/admin), Costs (/admin/costs), System (/admin/system): one page, read by its JS."""
    return FileResponse(ADMIN_PAGE)


@router.get("/api/admin/session")
async def session(request: Request, s: Svc) -> SessionOut:
    return SessionOut(signed_in=_signed_in(request, s.settings), set_up=s.settings.admin_ready)


@router.post("/api/admin/login")
async def login(body: LoginIn, request: Request, response: Response, s: Svc) -> SessionOut:
    if not s.admin_login_limiter.allow(client_ip(request)):
        raise HTTPException(status_code=429, detail="too many attempts; try again later")
    if not s.settings.admin_ready or s.settings.admin_password is None:
        raise HTTPException(status_code=503, detail="admin not set up")
    secret = s.settings.admin_password.get_secret_value()
    if not password_matches(body.password, secret):
        raise HTTPException(status_code=401, detail="wrong password")
    https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    response.set_cookie(
        COOKIE,
        make_token(secret, time.time()),
        max_age=SESSION_TTL_S,
        path=COOKIE_PATH,
        httponly=True,
        secure=https,
        samesite="strict",
    )
    return SessionOut(signed_in=True, set_up=True)


@router.post("/api/admin/logout")
async def logout(response: Response) -> SessionOut:
    response.delete_cookie(COOKIE, path=COOKIE_PATH)
    return SessionOut(signed_in=False, set_up=True)


@router.get("/api/admin/analytics")
async def dashboard(request: Request, s: Svc) -> DashboardOut:
    """Everything Arzi has spent so far: the calls, the fees, API use, SMS and AWS."""
    if not _signed_in(request, s.settings):
        raise HTTPException(status_code=401, detail="sign in first")
    calls = await s.store.all_calls()
    # the bills (AWS, SMS, the fees, API use) run by whole days (India time), up to and
    # including today, from the first day anything cost money
    tomorrow = datetime.now(INDIA).date() + timedelta(days=1)
    st = s.settings
    first_call = min((c.started_at.astimezone(INDIA).date() for c in calls), default=tomorrow)
    since = min(st.spending_since, first_call, st.number_since, st.domain_since, tomorrow)
    aws, sms, usage = await asyncio.gather(
        s.aws_costs.costs(since, tomorrow),
        s.sms_costs.costs(since, tomorrow),
        s.store.usage(since, tomorrow),
    )
    return DashboardOut(
        analytics=summarize(calls),
        since=since,
        aws=aws,
        extras=extra_costs(since, tomorrow, usage, st),
        sms=sms,
        helpline=st.helpline,
        website="https://arzi.online",
        stack=stack(st),
    )
