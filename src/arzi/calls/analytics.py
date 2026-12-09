"""The admin dashboard's figures, worked out from the stored calls.

Pure: it takes the calls and the prices and returns numbers, so it is tested without a database
or a server. Test calls (the Sarvam console's test agent) are counted on their own and left out
of every headline figure, so testing never inflates traction or spend.
"""

from collections import Counter
from datetime import date, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from pydantic import BaseModel

from arzi.calls.models import CallRecord

# India has no daylight saving, so a fixed offset is exact (and needs no time-zone database).
INDIA = timezone(timedelta(hours=5, minutes=30))
PAISE = Decimal("0.01")


class Spend(BaseModel):
    """Rupees: Sarvam's agent minutes, the phone line, and both together."""

    agent: Decimal = Decimal(0)
    phone: Decimal = Decimal(0)
    total: Decimal = Decimal(0)


class ChannelStat(BaseModel):
    """Calls, seconds and spend for one channel."""

    calls: int = 0
    seconds: int = 0
    spend: Decimal = Decimal(0)


class Channels(BaseModel):
    """Web (the website), phone (telephony: the phone line) and test (the Sarvam console)."""

    web: ChannelStat = ChannelStat()
    phone: ChannelStat = ChannelStat()
    test: ChannelStat = ChannelStat()


class Outcomes(BaseModel):
    """How the finished calls ended."""

    letter_created: int = 0
    details_collected: int = 0
    dropped: int = 0


class DayCount(BaseModel):
    """Calls that started on one day (India time), per channel, and that day's spend (test calls
    left out, like every headline figure)."""

    day: date
    web: int = 0
    phone: int = 0
    test: int = 0
    spend: Decimal = Decimal(0)


class KeyCount(BaseModel):
    """Calls for one complaint kind or one language."""

    key: str
    calls: int


class Analytics(BaseModel):
    """Everything the dashboard shows. Headline figures leave test calls out."""

    calls: int
    in_progress: int
    callers: int
    letters: int
    letter_rate: float
    seconds: int
    avg_seconds: int | None
    spend: Spend
    uncosted: int  # finished calls Sarvam has given no cost for yet: left out of every total
    cost_per_call: Decimal | None
    cost_per_letter: Decimal | None
    test: ChannelStat
    channels: Channels
    outcomes: Outcomes
    by_day: list[DayCount]
    issues: list[KeyCount]
    languages: list[KeyCount]


def _paise(value: Decimal) -> Decimal:
    return value.quantize(PAISE, rounding=ROUND_HALF_UP)


def _ranked(counter: Counter[str]) -> list[KeyCount]:
    """Most calls first; ties in name order, so the list never reshuffles between loads."""
    return [
        KeyCount(key=k, calls=n) for k, n in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))
    ]


def summarize(calls: list[CallRecord]) -> Analytics:
    """The dashboard's figures for these calls."""
    real = [c for c in calls if c.channel != "test"]
    ended = [c for c in real if not c.is_open]

    spend = Spend()
    for c in ended:
        if c.cost is not None:
            spend.agent += c.cost.agent
            spend.phone += c.cost.phone
            spend.total += c.cost.total

    channels = Channels()
    for c in calls:
        stat: ChannelStat = getattr(channels, c.channel)
        stat.calls += 1
        stat.seconds += c.seconds or 0
        stat.spend += c.cost.total if c.cost is not None else Decimal(0)

    days: dict[date, DayCount] = {}
    for c in calls:
        day = c.started_at.astimezone(INDIA).date()
        bucket = days.setdefault(day, DayCount(day=day))
        setattr(bucket, c.channel, getattr(bucket, c.channel) + 1)
        if c.channel != "test" and c.cost is not None and not c.is_open:
            bucket.spend += c.cost.total

    outcomes = Outcomes()
    for c in ended:
        if c.outcome is not None:
            setattr(outcomes, c.outcome, getattr(outcomes, c.outcome) + 1)

    seconds = sum(c.seconds or 0 for c in real)
    letters = sum(1 for c in real if c.letter)
    costed = [c for c in ended if c.cost is not None]
    return Analytics(
        calls=len(real),
        in_progress=len(real) - len(ended),
        callers=len({c.phone for c in real}),
        letters=letters,
        letter_rate=round(letters / len(real), 4) if real else 0.0,
        seconds=seconds,
        avg_seconds=round(seconds / len(ended)) if ended else None,
        spend=spend,
        uncosted=len(ended) - len(costed),
        cost_per_call=_paise(spend.total / len(costed)) if costed else None,
        cost_per_letter=_paise(spend.total / letters) if letters else None,
        test=channels.test,
        channels=channels,
        outcomes=outcomes,
        by_day=[days[d] for d in sorted(days)],
        issues=_ranked(Counter(c.issue for c in real if c.issue)),
        languages=_ranked(Counter(c.language for c in real if c.language)),
    )
