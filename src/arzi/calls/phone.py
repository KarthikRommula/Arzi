"""The caller's phone number: the key every call and letter is filed under."""

from arzi.domain.normalize import parse_phone


def normalize_caller(raw: str | None) -> str | None:
    """``+91`` plus 10 digits, or ``None`` for an empty, unbound (``{{...}}``) or invalid value."""
    if not raw or "{{" in raw:
        return None
    digits = parse_phone(raw)
    return f"+91{digits}" if digits else None


def local_digits(phone: str) -> str:
    """The 10-digit form used inside the letter (``+919876543210`` -> ``9876543210``)."""
    return phone[-10:]
