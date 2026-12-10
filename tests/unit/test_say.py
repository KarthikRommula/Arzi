"""What Arzi is told to say: amounts arrive in words, so the agent never converts digits."""

import pytest

from arzi.agent.say import read_back, rupees_in_words, say_status, spoken_value


@pytest.mark.parametrize(
    ("amount", "words"),
    [
        (0, "zero"),
        (7, "seven"),
        (15, "fifteen"),
        (40, "forty"),
        (99, "ninety-nine"),
        (500, "five hundred"),
        (5000, "five thousand"),
        (45000, "forty-five thousand"),
        (50000, "fifty thousand"),
        (100000, "one lakh"),
        (150000, "one lakh fifty thousand"),
        (1234567, "twelve lakh thirty-four thousand five hundred sixty-seven"),
        (25000000, "two crore fifty lakh"),
    ],
)
def test_rupees_in_words_uses_the_indian_system(amount: int, words: str) -> None:
    assert rupees_in_words(amount) == words


def test_an_amount_is_spoken_in_words_with_the_figure_alongside() -> None:
    assert spoken_value("amount", "₹50,000") == "fifty thousand rupees (₹50,000)"
    assert spoken_value("amount", "₹1,50,000") == "one lakh fifty thousand rupees (₹1,50,000)"


def test_an_amount_that_is_not_a_number_is_left_as_said() -> None:
    assert spoken_value("amount", "about half my salary") == "about half my salary"


def test_the_read_back_carries_the_amount_in_words() -> None:
    text = read_back([{"field": "amount", "value": "₹50,000"}])
    assert "fifty thousand rupees (₹50,000)" in text
    assert "five thousand" not in text


def test_after_the_yes_the_agent_is_told_to_write_the_letter_not_to_announce_it() -> None:
    """Saying "I'll write your letter now" made the agent talk and stop, and the letter was only
    written when the caller asked. The reply is now an instruction: call create_letter first."""
    reply = say_status({"complete": True, "letter_ready": False, "issue": "unpaid_wages"})
    assert "create_letter" in reply
    assert "write your letter now" not in reply.lower()
