"""The admin dashboard's figures, worked out from stored calls."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from arzi.calls.analytics import summarize
from arzi.calls.models import CallCost, CallRecord, Channel, Outcome
from arzi.core.config import Settings

SETTINGS = Settings(_env_file=None)
DAY1 = datetime(2026, 12, 8, 15, 22, tzinfo=UTC)  # 8 Dec, 8:52 PM in India
DAY2 = datetime(2026, 12, 9, 8, 30, tzinfo=UTC)


def call(
    phone: str,
    channel: Channel,
    seconds: int,
    started: datetime,
    outcome: Outcome = "dropped",
    *,
    letter: bool = False,
    issue: str | None = None,
    language: str | None = "en",
    ended: bool = True,
) -> CallRecord:
    agent = Decimal("3.50") * ((seconds + 59) // 60)
    phone_fee = Decimal("0.20") * ((seconds + 29) // 30) if channel == "phone" else Decimal(0)
    return CallRecord(
        phone=phone,
        channel=channel,
        started_at=started,
        updated_at=started,
        ended_at=started + timedelta(seconds=seconds) if ended else None,
        seconds=seconds if ended else None,
        cost=CallCost(agent=agent, phone=phone_fee, total=agent + phone_fee) if ended else None,
        outcome=outcome if ended else None,
        letter={"subject": "Unpaid wages"} if letter else None,
        issue=issue,
        language=language,
    )


CALLS = [
    call("+919000000000", "phone", 39, DAY1),
    call("+919000000000", "web", 199, DAY2, "letter_created", letter=True, issue="unpaid_wages"),
    call(
        "+919000000000", "web", 51, DAY2, "details_collected", issue="unpaid_wages", language="te"
    ),
    call("+919000000001", "web", 16, DAY2),
    call("+919000000000", "test", 41, DAY2, "letter_created", letter=True, issue="underpaid"),
]


def test_headline_figures_leave_test_calls_out() -> None:
    a = summarize(CALLS)
    assert a.calls == 4
    assert a.callers == 2
    assert a.letters == 1
    assert a.letter_rate == 0.25
    assert a.seconds == 39 + 199 + 51 + 16
    assert a.spend.total == Decimal("3.90") + Decimal("14.00") + Decimal("3.50") + Decimal("3.50")
    assert a.spend.phone == Decimal("0.40")
    assert a.cost_per_call == Decimal("6.23")  # 24.90 / 4, rounded to paise
    assert a.cost_per_letter == Decimal("24.90")
    assert a.test.calls == 1
    assert a.test.spend == Decimal("3.50")


def test_channels_outcomes_kinds_and_languages() -> None:
    a = summarize(CALLS)
    assert (a.channels.web.calls, a.channels.phone.calls, a.channels.test.calls) == (3, 1, 1)
    assert a.channels.phone.spend == Decimal("3.90")
    assert a.outcomes.model_dump() == {"letter_created": 1, "details_collected": 1, "dropped": 2}
    assert [(c.key, c.calls) for c in a.issues] == [("unpaid_wages", 2)]
    assert [(c.key, c.calls) for c in a.languages] == [("en", 3), ("te", 1)]


def test_calls_per_day_follow_india_time_and_include_test_calls() -> None:
    a = summarize(CALLS)
    assert [(d.day, d.web, d.phone, d.test) for d in a.by_day] == [
        (date(2026, 12, 8), 0, 1, 0),
        (date(2026, 12, 9), 3, 0, 1),
    ]


def test_spend_per_day_leaves_test_calls_out() -> None:
    a = summarize(CALLS)
    assert [d.spend for d in a.by_day] == [Decimal("3.90"), Decimal("21.00")]


def test_a_call_in_progress_is_counted_but_not_costed() -> None:
    a = summarize([call("+919000000000", "web", 30, DAY2, ended=False)])
    assert a.calls == 1
    assert a.in_progress == 1
    assert a.spend.total == Decimal(0)
    assert a.cost_per_call is None
    assert a.uncosted == 0  # it is still on, so it is not "waiting for a cost"


def test_a_finished_call_without_a_sarvam_cost_is_counted_as_waiting() -> None:
    waiting = call("+919000000000", "web", 30, DAY2).model_copy(update={"cost": None})
    a = summarize([call("+919000000000", "web", 60, DAY2), waiting])
    assert (a.calls, a.uncosted) == (2, 1)
    assert a.spend.total == Decimal("3.50")  # never guessed: only the costed call counts
    assert a.cost_per_call == Decimal("3.50")


def test_no_calls_gives_zeros_not_errors() -> None:
    a = summarize([])
    assert (a.calls, a.letters, a.letter_rate) == (0, 0, 0.0)
    assert a.cost_per_letter is None
    assert a.by_day == []
