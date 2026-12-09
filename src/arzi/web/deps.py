"""The app's long-lived pieces, built once from settings and shared by every route."""

from typing import Annotated

from fastapi import Depends, Request

from arzi.calls.live import LiveHub
from arzi.calls.sarvam import SarvamAnalytics
from arzi.calls.service import CallService, Romanize
from arzi.calls.store import CallStore, create_local_table, make_store
from arzi.calls.sync import CallSync
from arzi.core.config import Settings
from arzi.services.sarvam_text import romanize
from arzi.web.ratelimit import RateLimiter


class Services:
    """Per-app singletons."""

    def __init__(self, settings: Settings, store: CallStore | None = None) -> None:
        self.settings = settings
        # Behind Docker's proxy many local users can share one IP, so keep these generous.
        self.tts_limiter = RateLimiter(max_events=80, window_s=3600)
        self.web_call_limiter = RateLimiter(max_events=30, window_s=3600)
        self.tts_cache = settings.data_dir / "tts"
        if store is None and settings.dynamodb_endpoint:
            create_local_table(settings)
        self.store = store or make_store(settings)
        self.hub = LiveHub()
        self.calls = CallService(settings, self.store, self.hub, romanize=self._romanizer(settings))
        self.analytics = SarvamAnalytics(settings)
        self.sync = CallSync(self.calls, self.analytics)

    @staticmethod
    def _romanizer(settings: Settings) -> Romanize | None:
        """Details in English letters through Sarvam, when a Sarvam API key is set."""
        if not settings.sarvam_api_key or not settings.sarvam_api_key.get_secret_value():
            return None

        async def to_latin(text: str) -> str:
            return await romanize(text, settings)

        return to_latin

    def live_status(self) -> tuple[bool, str | None]:
        """Whether the website can start a call with the agent, and why not if it cannot."""
        if not self.settings.web_call_ready:
            return False, "not_set_up"
        return True, None


def get_services(request: Request) -> Services:
    return request.app.state.services


Svc = Annotated[Services, Depends(get_services)]


def client_ip(request: Request) -> str:
    """The caller's address (Lightsail's load balancer puts it first in X-Forwarded-For)."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
