"""The admin dashboard: its page, and the figures behind it.

No login, by the owner's decision: anyone with the link can read it. Every figure is aggregated; no
caller's number, transcript or letter is shown here.
"""

import asyncio
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

from fastapi import APIRouter
from fastapi.responses import FileResponse
from pydantic import BaseModel

from arzi.calls.analytics import INDIA, Analytics, summarize
from arzi.core.config import Settings
from arzi.services.aws_costs import AwsCosts
from arzi.services.extra_costs import ExtraCosts, extra_costs
from arzi.services.sms_costs import SmsCosts
from arzi.web.deps import Services, Svc

router = APIRouter()
ADMIN_PAGE = Path(__file__).parent / "static" / "admin.html"


class StackItem(BaseModel):
    """One piece of what Arzi runs on."""

    area: Literal[
        "AI models", "Voice platform", "Phone line", "SMS", "Cloud", "Delivery", "Website"
    ]
    name: str
    role: str


class ClientOut(BaseModel):
    """A company that uses Arzi as its complaint line."""

    name: str
    helpline: str
    portal: str


class DashboardOut(BaseModel):
    analytics: Analytics  # everything so far, not a period
    since: date  # the first day counted
    aws: AwsCosts | None  # Arzi's AWS bill for the period (None when off or unreadable)
    extras: ExtraCosts  # the number's rent, the domain and Sarvam API use outside calls
    sms: SmsCosts | None  # read from Fast2SMS (None when off or unreadable)
    clients: list[ClientOut]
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


def clients(s: Services) -> list[ClientOut]:
    """The companies whose complaint line Arzi is: one for now, unless its portal is off."""
    if s.company is None:
        return []
    return [ClientOut(name=s.company.name, helpline=s.settings.helpline, portal="/company")]


@router.get("/admin", include_in_schema=False)
@router.get("/admin/{section}", include_in_schema=False)
async def admin_page(section: str = "") -> FileResponse:
    """Overview (/admin), Costs, Clients and System (/admin/…): one page, read by its JS."""
    return FileResponse(ADMIN_PAGE)


@router.get("/api/admin/analytics")
async def dashboard(s: Svc) -> DashboardOut:
    """Everything Arzi has spent so far: the calls, the fees, API use, SMS and AWS."""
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
        clients=clients(s),
        website="https://arzi.online",
        stack=stack(st),
    )
