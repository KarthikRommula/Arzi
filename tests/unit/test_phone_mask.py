"""A caller's number is shown as its last four digits only."""

import pytest

from arzi.calls.phone import mask_numbers_in, mask_phone


def test_a_number_shows_only_its_last_four_digits() -> None:
    assert mask_phone("+919000000000") == "+91 ******0000"


def test_something_that_is_not_a_number_shows_nothing() -> None:
    assert mask_phone("") == "******"
    assert mask_phone("abc") == "******"


@pytest.mark.parametrize(
    "written",
    ["9000000000", "90000 00000", "+91 90000 00000", "+919000000000", "91-90000-00000"],
)
def test_a_number_written_in_text_is_hidden(written: str) -> None:
    masked = mask_numbers_in(f"Phone: {written}.")
    assert masked == "Phone: ******0000."
    assert "98765" not in masked


def test_amounts_and_dates_are_left_alone() -> None:
    text = "owed 40000 rupees for 4 months since 10/12/2026, employee ID 12345678"
    assert mask_numbers_in(text) == text


def test_two_numbers_in_one_line_are_both_hidden() -> None:
    assert mask_numbers_in("90000 00000 or 9111111111") == "******0000 or ******1111"
