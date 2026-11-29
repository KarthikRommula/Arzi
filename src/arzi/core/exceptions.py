"""Domain errors, translated to HTTP responses in one place (``arzi.web.app``)."""


class ArziError(Exception):
    """Base class for expected, user-facing failures."""


class KeyNotSetError(ArziError):
    """A feature needs an API key that is not configured."""


class ProviderError(ArziError):
    """An external provider (LiveKit) failed or rejected the request."""
