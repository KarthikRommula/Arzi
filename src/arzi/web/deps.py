"""The app's long-lived pieces, built once from settings and shared by every route."""

import logging
from datetime import datetime
from typing import Annotated, Any

from fastapi import Depends, Request

from arzi.calls.analytics import INDIA
from arzi.calls.live import LiveHub
from arzi.calls.models import UsageKind
from arzi.calls.sarvam import SarvamAnalytics
from arzi.calls.service import CallService, Romanize
from arzi.calls.store import CallStore, create_local_table, make_store
from arzi.calls.sync import CallSync
from arzi.company.caller import Caller, SarvamCaller
from arzi.company.desk import CompanyDesk
from arzi.company.reviewer import AskJson
from arzi.company.runner import CompanyRunner
from arzi.company.store import make_complaint_store
from arzi.core.config import Settings
from arzi.services.aws_costs import AwsCostReader
from arzi.services.sarvam_chat import ask_json
from arzi.services.sarvam_text import romanize, script_language
from arzi.services.sms_costs import SmsCostReader
from arzi.web.ratelimit import RateLimiter

logger = logging.getLogger(__name__)


class Services:
    """Per-app singletons."""

    def __init__(
        self,
        settings: Settings,
        store: CallStore | None = None,
        caller: Caller | None = None,
        ask: AskJson | None = None,
    ) -> None:
        self.settings = settings
        # Behind Docker's proxy many local users can share one IP, so keep these generous.
        self.tts_limiter = RateLimiter(max_events=80, window_s=3600)
        self.web_call_limiter = RateLimiter(max_events=30, window_s=3600)
        # Portal sign-in attempts per address: enough for typos, too few to guess a password.
        self._login_limiters = {
            name: RateLimiter(max_events=10, window_s=900) for name in ("admin", "company")
        }
        self.aws_costs = AwsCostReader(settings)
        self.sms_costs = SmsCostReader(settings)
        self.tts_cache = settings.data_dir / "tts"
        if store is None and settings.dynamodb_endpoint:
            create_local_table(settings)
        self.store = store or make_store(settings)
        self.hub = LiveHub()
        self.company, self.company_runner = self._company_desk(caller, ask)
        self.calls = CallService(
            settings, self.store, self.hub, romanize=self._romanizer(), company=self.company
        )
        self.analytics = SarvamAnalytics(settings)
        self.sync = CallSync(self.calls, self.analytics)

    def _company_desk(
        self, caller: Caller | None, ask: AskJson | None
    ) -> tuple[CompanyDesk | None, CompanyRunner | None]:
        """The company's desk, unless its portal is switched off; then the phone line is an
        ordinary Arzi line."""
        settings = self.settings
        if not settings.company_portal:
            return None, None

        async def ask_sarvam(
            system: str, user: str, name: str, schema: dict[str, Any]
        ) -> dict[str, Any]:
            return await ask_json(system, user, name, schema, settings)

        desk = CompanyDesk(
            settings,
            make_complaint_store(settings),
            self.store,
            caller or SarvamCaller(settings),
            ask or ask_sarvam,
        )
        # the same list of finished calls, but of the agent that calls workers
        calls_out = settings.model_copy(update={"sarvam_app_id": settings.sarvam_caller_app_id})
        return desk, CompanyRunner(desk, SarvamAnalytics(calls_out))

    def _romanizer(self) -> Romanize | None:
        """Details in English letters through Sarvam, when a Sarvam API key is set. Text that
        reaches Sarvam is counted for the Admin portal's receipt (all-Latin text never does)."""
        settings = self.settings
        if not settings.sarvam_api_key or not settings.sarvam_api_key.get_secret_value():
            return None

        async def to_latin(text: str) -> str:
            latin = await romanize(text, settings)
            if script_language(text) is not None:
                await self.count_usage("transliterate", len(text))
            return latin

        return to_latin

    async def count_usage(self, kind: UsageKind, chars: int) -> None:
        """Count characters sent to a Sarvam model API today (India's day). A failure to count
        is logged and never fails the request that used the API."""
        try:
            await self.store.add_usage(datetime.now(INDIA).date(), kind, chars)
        except Exception as exc:  # the store is down: lose one count, keep serving
            logger.warning("could not count %s usage: %s", kind, exc)

    def login_limiter(self, portal: str) -> RateLimiter:
        """The sign-in attempts of one portal ("admin" or "company")."""
        return self._login_limiters[portal]

    def live_status(self) -> tuple[bool, str | None]:
        """Whether the website can start a call with the agent, and why not if it cannot."""
        if not self.settings.web_call_ready:
            return False, "not_set_up"
        return True, None


def get_services(request: Request) -> Services:
    return request.app.state.services


Svc = Annotated[Services, Depends(get_services)]


def client_ip(request: Request) -> str:
    """The caller's address: Lightsail's load balancer adds it last to X-Forwarded-For. Earlier
    entries are whatever the caller sent, and would let anyone dodge a rate limit."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"
