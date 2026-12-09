"""The admin session: a signed, expiring token in an HttpOnly cookie.

The token is ``<expiry>.<signature>``, where the signature is an HMAC-SHA256 of the expiry keyed
with the admin password. Nothing is stored on the server, changing the password signs everyone
out, and a token cannot be made or stretched without the password.
"""

import hashlib
import hmac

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
