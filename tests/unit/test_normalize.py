"""Parsing of spoken amounts, phone numbers and counts. Uncertain input must return None."""

import pytest

from arzi.domain.normalize import parse_amount, parse_count, parse_phone


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("45,000", 45000),
        ("45000", 45000),
        ("₹45k", 45000),
        ("Rs. 45,000", 45000),
        ("45 thousand rupees", 45000),
        ("forty five thousand", 45000),
        ("1.5 lakh", 150000),
        ("2 lakh", 200000),
        ("pachis hazaar", 25000),
        ("pachaas hazar rupaye", 50000),
        ("₹ 60,000 only", 60000),
        ("12 hazaar", 12000),
    ],
)
def test_parse_amount_understands_spoken_forms(text: str, expected: int) -> None:
    assert parse_amount(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("since March 2025, they owe me 45000 rupees", 45000),
        ("my number is 90000 00000 and salary 45000", 45000),
        ("in 2024 they paid nothing, 30000 is pending", 30000),
    ],
)
def test_parse_amount_ignores_years_and_phone_numbers(text: str, expected: int) -> None:
    assert parse_amount(text) == expected


@pytest.mark.parametrize(
    "text",
    ["45 000 rupees", "saadhe teen hazaar", "one point five lakh", "dedh lakh", "2024 and 2025"],
)
def test_parse_amount_refuses_ambiguous_forms(text: str) -> None:
    assert parse_amount(text) is None


@pytest.mark.parametrize("text", ["some money", "", "a lot", "three months"])
def test_parse_amount_returns_none_when_unsure(text: str) -> None:
    assert parse_amount(text) is None


def test_parse_phone_accepts_indian_mobile() -> None:
    assert parse_phone("90000 00000") == "9000000000"
    assert parse_phone("+91 90000-00000") == "9000000000"


@pytest.mark.parametrize("text", ["12345", "1234567890", "call me"])
def test_parse_phone_rejects_invalid(text: str) -> None:
    assert parse_phone(text) is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [("3", 3), ("three months", 3), ("teen mahine", 3), ("moodu nelalu", 3), ("12", 12)],
)
def test_parse_count(text: str, expected: int) -> None:
    assert parse_count(text) == expected


def test_parse_count_none_when_missing() -> None:
    assert parse_count("many months") is None
