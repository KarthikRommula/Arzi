"""The caller's phone number: the key every call and letter is filed under."""

import re

from arzi.domain.normalize import parse_phone


def normalize_caller(raw: str | None) -> str | None:
    """``+91`` plus 10 digits, or ``None`` for an empty, unbound (``{{...}}``) or invalid value."""
    if not raw or "{{" in raw:
        return None
    digits = parse_phone(raw)
    return f"+91{digits}" if digits else None


def local_digits(phone: str) -> str:
    """The 10-digit form used inside the letter (``+919000000000`` -> ``9000000000``)."""
    return phone[-10:]


def mask_phone(phone: str) -> str:
    """A number for display, only its last four digits showing: ``+91 ******0000``.

    Every page and API that shows a caller's number shows this form, never the whole number.
    """
    digits = phone[-10:]
    return f"+91 ******{digits[-4:]}" if len(digits) == 10 else "******"


# A mobile number written out in text: 10 digits, with +91 or 91 in front and a space or dash
# between any two allowed. The last four digits survive, so a masked number can be told apart.
_NUMBER_IN_TEXT = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9](?:[\s-]?\d){9}(?!\d)")


def mask_numbers_in(text: str) -> str:
    """Hide any phone number written inside a line of text (a spoken number, a letter's closing)."""

    def hidden(m: re.Match[str]) -> str:
        return "******" + re.sub(r"\D", "", m.group())[-4:]

    return _NUMBER_IN_TEXT.sub(hidden, text)
