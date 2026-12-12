"""Signing in to the two portals: the Admin portal (/admin) and the company portal (/company).

Each portal has its own password. Signing in sets a signed, expiring token in an HttpOnly cookie
that goes only to that portal's API: ``<expiry>.<signature>``, where the signature is an
HMAC-SHA256 of the expiry keyed with the password. Nothing is stored on the server, changing the
password signs everyone out, and a token cannot be made or stretched without the password.

The pages themselves are public (they hold no data); every API request of a portal needs its
cookie, except signing in and the few addresses that must stay open (the company's name on the
sign-in card, and the phone platform's end-of-call webhook, which checks its own token).
"""

import hashlib
import hmac
import time
from dataclasses import dataclass

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from arzi.core.config import Settings
from arzi.web.deps import Svc, client_ip

SESSION_TTL_S = 12 * 60 * 60  # one working day: a demo never gets signed out halfway


def _sign(password: str, expiry: int) -> str:
    return hmac.new(password.encode(), str(expiry).encode(), hashlib.sha256).hexdigest()


def make_token(password: str, now: float, ttl_s: int = SESSION_TTL_S) -> str:
    """A session token that is valid until ``now + ttl_s``."""
    expiry = int(now) + ttl_s
    return f"{expiry}.{_sign(password, expiry)}"


def token_is_valid(token: str, password: str, now: float) -> bool:
    """True when the token was made with this password and has not expired."""
    expiry_text, dot, signature = token.partition(".")
    if not dot or not expiry_text.isdigit() or not signature:
        return False
    expiry = int(expiry_text)
    return expiry > now and hmac.compare_digest(signature, _sign(password, expiry))


def password_matches(given: str, password: str) -> bool:
    """A constant-time comparison, so the time taken says nothing about the password."""
    return bool(given) and hmac.compare_digest(given.encode(), password.encode())


@dataclass(frozen=True)
class Gate:
    """One portal's sign-in: its API's address, its cookie, and what stays open without it."""

    name: str  # "admin" or "company": the setting ARZI_<NAME>_PASSWORD and the limiter's key
    api: str  # "/api/admin"
    cookie: str
    open_paths: frozenset[str]

    def password(self, settings: Settings) -> str:
        secret = settings.admin_password if self.name == "admin" else settings.company_password
        return secret.get_secret_value() if secret else ""

    def guards(self, path: str) -> bool:
        """True for an address of this portal's API that needs signing in."""
        return path.startswith(self.api + "/") and path not in self.open_paths

    def signed_in(self, request: Request, settings: Settings) -> bool:
        secret = self.password(settings)
        token = request.cookies.get(self.cookie, "")
        return bool(secret and token) and token_is_valid(token, secret, time.time())


def _open(api: str, *more: str) -> frozenset[str]:
    return frozenset(f"{api}/{p}" for p in ("session", "login", "logout", *more))


ADMIN = Gate("admin", "/api/admin", "arzi_admin", _open("/api/admin"))
COMPANY = Gate(
    "company", "/api/company", "arzi_company", _open("/api/company", "about", "calls/webhook")
)
GATES = (ADMIN, COMPANY)


def gate_for(path: str) -> Gate | None:
    """The portal whose sign-in this address needs, if any."""
    return next((g for g in GATES if g.guards(path)), None)


class LoginIn(BaseModel):
    password: str = ""


class SessionOut(BaseModel):
    signed_in: bool
    set_up: bool  # False while the portal has no password: it stays closed


def routes(gate: Gate) -> APIRouter:
    """Session, sign in and sign out for one portal."""
    router = APIRouter()

    @router.get(f"{gate.api}/session")
    async def session(request: Request, s: Svc) -> SessionOut:
        return SessionOut(
            signed_in=gate.signed_in(request, s.settings), set_up=bool(gate.password(s.settings))
        )

    @router.post(f"{gate.api}/login")
    async def login(body: LoginIn, request: Request, response: Response, s: Svc) -> SessionOut:
        if not s.login_limiter(gate.name).allow(client_ip(request)):
            raise HTTPException(status_code=429, detail="Too many tries. Wait 15 minutes.")
        secret = gate.password(s.settings)
        if not secret:
            raise HTTPException(status_code=503, detail="This portal has no password yet.")
        if not password_matches(body.password, secret):
            raise HTTPException(status_code=401, detail="That password is not right.")
        https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
        response.set_cookie(
            gate.cookie,
            make_token(secret, time.time()),
            max_age=SESSION_TTL_S,
            path=gate.api,  # the cookie goes only to this portal's API
            httponly=True,
            secure=https,
            samesite="strict",
        )
        return SessionOut(signed_in=True, set_up=True)

    @router.post(f"{gate.api}/logout")
    async def logout(response: Response) -> SessionOut:
        response.delete_cookie(gate.cookie, path=gate.api)
        return SessionOut(signed_in=False, set_up=True)

    return router
