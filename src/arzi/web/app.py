"""FastAPI service: the web app, room tokens for the voice agent, and speech for the guide.

The app starts with no keys. ``/api/config`` tells the page whether the voice agent is
available; without LiveKit keys the page shows a clear "voice assistant not set up" notice.
Everything runs on LiveKit: the call, the guide's voice and the letter translation.
"""

import hashlib
import logging
from pathlib import Path
from typing import Annotated, Literal

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from arzi.core.config import Settings, get_settings
from arzi.core.exceptions import KeyNotSetError, ProviderError
from arzi.core.logging import setup_logging
from arzi.domain.intake import IntakeState
from arzi.services.livekit_tts import synthesize_with_livekit
from arzi.web.livekit_token import create_session_token
from arzi.web.ratelimit import RateLimiter

logger = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).parent / "static"
TTS_MAX_CHARS = 2500
LANGUAGES = [
    {"code": "en", "label": "English"},
    {"code": "te", "label": "తెలుగు"},
    {"code": "hi", "label": "हिन्दी"},
    {"code": "ta", "label": "தமிழ்"},
    {"code": "kn", "label": "ಕನ್ನಡ"},
    {"code": "mr", "label": "मराठी"},
    {"code": "bn", "label": "বাংলা"},
]


class ConfigOut(BaseModel):
    live: bool
    reason: str | None
    tts: bool
    languages: list[dict[str, str]]


class SessionIn(BaseModel):
    language: str = "en"
    # True when the person tapped a language chip; Arzi still asks, but greets in it first.
    chosen: bool = False
    resume: IntakeState | None = None


class SessionOut(BaseModel):
    mode: Literal["live", "unavailable"]
    reason: str | None = None
    url: str | None = None
    token: str | None = None
    room: str | None = None


class TtsIn(BaseModel):
    text: str = Field(min_length=1, max_length=TTS_MAX_CHARS)
    lang: str = "en"


class Services:
    """Per-app singletons, built from settings once."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        # Behind Docker's proxy many local users can share one IP, so keep these generous;
        # the per-call time limit is what caps the model cost.
        self.session_limiter = RateLimiter(max_events=30, window_s=3600)
        self.tts_limiter = RateLimiter(max_events=80, window_s=3600)
        self.tts_cache = settings.data_dir / "tts"

    def live_status(self) -> tuple[bool, str | None]:
        """Whether the live voice agent can be offered, and why not if it cannot."""
        if not self.settings.livekit_ready:
            return False, "keys_not_set"
        return True, None


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI app. Tests pass their own ``Settings``."""
    services = Services(settings or get_settings())
    app = FastAPI(title="Arzi", docs_url=None, redoc_url=None)

    def svc() -> Services:
        return services

    Svc = Annotated[Services, Depends(svc)]

    @app.exception_handler(KeyNotSetError)
    async def _key_not_set(_: Request, exc: KeyNotSetError) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": "key not set"})

    @app.exception_handler(ProviderError)
    async def _provider(_: Request, exc: ProviderError) -> JSONResponse:
        return JSONResponse(status_code=502, content={"detail": str(exc)})

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/config")
    async def config(s: Svc) -> ConfigOut:
        live, reason = s.live_status()
        return ConfigOut(
            live=live, reason=reason, tts=s.settings.livekit_ready, languages=LANGUAGES
        )

    @app.post("/api/session", response_model_exclude_none=True)
    async def session(body: SessionIn, request: Request, s: Svc) -> SessionOut:
        live, reason = s.live_status()
        if not live:
            return SessionOut(mode="unavailable", reason=reason)
        if not s.session_limiter.allow(_client(request)):
            return SessionOut(mode="unavailable", reason="rate_limited")
        metadata: dict[str, object] = {"language": body.language, "chosen": body.chosen}
        if body.resume is not None:
            metadata["resume"] = body.resume.model_dump(mode="json")
        room, token = create_session_token(s.settings, metadata)
        return SessionOut(mode="live", url=s.settings.livekit_url, token=token, room=room)

    @app.post("/api/tts")
    async def tts(body: TtsIn, request: Request, s: Svc) -> Response:
        """Speech for the guide and for reading the letter after a call (Gemini via LiveKit).

        Each phrase is synthesised once and cached on disk, so fixed prompts and the guide
        cost nothing after the first play.
        """
        if not s.settings.livekit_ready:
            raise KeyNotSetError("LIVEKIT")
        digest = hashlib.sha256(
            f"{s.settings.guide_tts_model}|{s.settings.guide_tts_voice}|{body.lang}|{body.text}".encode()
        ).hexdigest()
        cached = s.tts_cache / f"{digest}.wav"
        if cached.exists():
            return Response(content=cached.read_bytes(), media_type="audio/wav")
        if not s.tts_limiter.allow(_client(request)):
            raise HTTPException(status_code=429, detail="too many requests")
        audio = await synthesize_with_livekit(body.text, body.lang, s.settings)
        try:
            s.tts_cache.mkdir(parents=True, exist_ok=True)
            cached.write_bytes(audio)
        except OSError as exc:
            logger.warning("could not cache speech: %s", exc)
        return Response(content=audio, media_type="audio/wav")

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app


def run() -> None:
    """Entry point: ``arzi-web`` (also used by Docker)."""
    setup_logging()
    uvicorn.run(create_app(), host="0.0.0.0", port=8000)
