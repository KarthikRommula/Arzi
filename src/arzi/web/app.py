"""FastAPI service: the website, the Sarvam agent's tools, the call history, and the guide's voice.

The app starts with no keys. ``/api/config`` tells the page whether a website call can start;
without the Sarvam settings the page shows a clear "voice assistant not set up" notice.
"""

import hashlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from arzi.core.config import Settings, get_settings
from arzi.core.exceptions import KeyNotSetError, ProviderError
from arzi.core.logging import setup_logging
from arzi.services.sarvam_voice import synthesize
from arzi.web import (
    portal_auth,
    routes_admin,
    routes_agent,
    routes_company,
    routes_history,
    routes_letters,
)
from arzi.web.deps import Services, Svc, client_ip

logger = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).parent / "static"
TTS_MAX_CHARS = 2500
LANGUAGES = [
    {"code": "en", "label": "English"},
    {"code": "te", "label": "తెలుగు"},
    {"code": "hi", "label": "हिन्दी"},
    {"code": "ta", "label": "தமிழ்"},
    {"code": "kn", "label": "ಕನ್ನಡ"},
]


class ConfigOut(BaseModel):
    live: bool
    reason: str | None
    tts: bool
    languages: list[dict[str, str]]


class TtsIn(BaseModel):
    text: str = Field(min_length=1, max_length=TTS_MAX_CHARS)
    lang: str = "en"


def create_app(settings: Settings | None = None, services: Services | None = None) -> FastAPI:
    """Build the FastAPI app. Tests pass their own ``Settings`` (or ``Services``)."""
    services = services or Services(settings or get_settings())

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        services.sync.start()
        if services.company_runner is not None:
            services.company_runner.start()
        yield
        if services.company_runner is not None:
            await services.company_runner.stop()
        await services.sync.stop()

    app = FastAPI(title="Arzi", docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.services = services
    app.include_router(routes_agent.router)
    app.include_router(routes_history.router)
    app.include_router(routes_letters.router)
    app.include_router(routes_admin.router)
    app.include_router(routes_company.router)
    for gate in portal_auth.GATES:
        app.include_router(portal_auth.routes(gate))

    @app.middleware("http")
    async def _signed_in_only(request: Request, call_next):  # type: ignore[no-untyped-def]
        """A portal's API answers only a browser signed in to that portal."""
        gate = portal_auth.gate_for(request.url.path)
        if gate is not None and not gate.signed_in(request, services.settings):
            return JSONResponse(status_code=401, content={"detail": "Sign in first."})
        return await call_next(request)

    @app.middleware("http")
    async def _revalidate_pages(request: Request, call_next):  # type: ignore[no-untyped-def]
        """Pages, scripts and styles are checked for a newer copy on every visit (a cheap 304
        when unchanged), so a deploy never leaves a visitor with old HTML and new JavaScript."""
        response = await call_next(request)
        path = request.url.path
        if (
            path in ("/", "/app", "/admin", "/company")
            or path.startswith(("/app/", "/company/"))
            or path.endswith((".html", ".js", ".css"))
        ):
            response.headers["Cache-Control"] = "no-cache"
        return response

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
        return ConfigOut(live=live, reason=reason, tts=s.settings.sarvam_ready, languages=LANGUAGES)

    @app.post("/api/tts")
    async def tts(body: TtsIn, request: Request, s: Svc) -> Response:
        """Speech for the guide and for reading the letter after a call (Sarvam Bulbul).

        Each phrase is synthesised once and cached on disk, so fixed prompts and the guide
        cost nothing after the first play.
        """
        if not s.settings.sarvam_ready:
            raise KeyNotSetError("SARVAM")
        voice = s.settings.voice_for(body.lang)
        digest = hashlib.sha256(
            f"{s.settings.tts_model}|{voice}|{s.settings.tts_pace}|{body.lang}|{body.text}".encode()
        ).hexdigest()
        cached = s.tts_cache / f"{digest}.wav"
        if cached.exists():
            return Response(content=cached.read_bytes(), media_type="audio/wav")
        if not s.tts_limiter.allow(client_ip(request)):
            raise HTTPException(status_code=429, detail="too many requests")
        audio = await synthesize(body.text, body.lang, s.settings)
        await s.count_usage("tts", len(body.text))  # a cached replay above costs nothing
        try:
            s.tts_cache.mkdir(parents=True, exist_ok=True)
            cached.write_bytes(audio)
        except OSError as exc:
            logger.warning("could not cache speech: %s", exc)
        return Response(content=audio, media_type="audio/wav")

    @app.get("/app.html", include_in_schema=False)
    async def old_app_address(request: Request) -> RedirectResponse:
        """The app moved to ``/app``; the browser keeps any ``#…`` and the app maps it."""
        query = f"?{request.url.query}" if request.url.query else ""
        return RedirectResponse(f"/app{query}", status_code=301)

    @app.get("/app", include_in_schema=False)
    @app.get("/app/{screen:path}", include_in_schema=False)
    async def app_page(screen: str = "") -> FileResponse:
        """Every app address (``/app/letters``, ``/app/history/calls/c_…``) is the one app page;
        the app reads the address and shows that screen."""
        return FileResponse(STATIC_DIR / "app.html")

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app


def run() -> None:
    """Entry point: ``arzi-web`` (also used by Docker)."""
    setup_logging()
    uvicorn.run(create_app(), host="0.0.0.0", port=8000)
