"""Arzi's costs outside the calls: the number's rent, Sarvam API use and the domain.

Each call carries its own cost (agent minutes and phone pulses). These keep Arzi running too,
and are worked out here so the Admin portal's receipt is the whole bill:

- Sarvam: the phone number's rent, taken in full from the Sarvam credits every 30 days from
  the day it was rented (Sarvam rents numbers for 30 calendar days, then renews), and the APIs used
  outside a call (Bulbul speech for the website's guide and Listen, Transliterate for names in
  letters): the server counts the characters it sends, per day, priced per 1,000 characters;
- other: the arzi.online domain, paid in full once a year on the day it was bought. The SMS
  sent through Fast2SMS are read from Fast2SMS itself (``sms_costs``).

A fee counts in a period when its charge day falls inside it, as the money actually left.

Pure: it takes the days, the counted usage and the prices, so it is tested without a store.
"""

import calendar
from collections.abc import Callable
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from pydantic import BaseModel

from arzi.calls.models import DayUsage
from arzi.core.config import Settings

PAISE = Decimal("0.01")
THOUSAND = Decimal(1000)
RENT_DAYS = 30


def _paise(value: Decimal) -> Decimal:
    return value.quantize(PAISE, rounding=ROUND_HALF_UP)


def _months_on(first: date, months: int) -> date:
    """``first`` moved on by whole months, on the same day (the month's last day if shorter)."""
    total = first.month - 1 + months
    year, month = first.year + total // 12, total % 12 + 1
    return date(year, month, min(first.day, calendar.monthrange(year, month)[1]))


Nth = Callable[[date, int], date]  # the day a fee first charged on a date is charged the k-th time


def every_months(months: int) -> Nth:
    """A fee charged every ``months`` months on the same day (a yearly fee: 12)."""
    return lambda first, k: _months_on(first, k * months)


def every_days(days: int) -> Nth:
    """A fee charged every ``days`` days (Sarvam's number rental: 30)."""
    return lambda first, k: first + timedelta(days=k * days)


def charge_days(first: date, nth: Nth, start: date, end: date) -> list[date]:
    """The days in [start, end) a fee first charged on ``first`` is charged."""
    days: list[date] = []
    k = 0
    while (day := nth(first, k)) < end:
        if day >= start:
            days.append(day)
        k += 1
    return days


class ExtraLine(BaseModel):
    """One line of the receipt. ``price`` is a month (number), a year (domain) or 1,000
    characters (the APIs); ``charged`` lists the fee's charge days in the period, ``count`` the
    characters sent to an API, and ``next_charge`` is a fee's next charge day after the period."""

    key: Literal["number", "tts", "transliterate", "domain"]
    source: Literal["sarvam", "other"]
    inr: Decimal
    price: Decimal
    charged: list[date] | None = None
    next_charge: date | None = None
    count: int | None = None


class ExtraDay(BaseModel):
    """One day's costs outside calls, for the spend-per-day chart."""

    day: date
    sarvam: Decimal
    other: Decimal


class ExtraCosts(BaseModel):
    """The costs outside calls from ``start`` up to (not including) ``end``. The totals are the
    sums of the rounded lines, so the receipt always adds up."""

    start: date
    end: date
    days: int
    lines: list[ExtraLine]
    sarvam: Decimal
    other: Decimal
    by_day: list[ExtraDay]


def _fee(
    key: Literal["number", "domain"],
    source: Literal["sarvam", "other"],
    price: Decimal,
    first: date,
    nth: Nth,
    start: date,
    end: date,
) -> ExtraLine:
    charged = charge_days(first, nth, start, end)
    k = 0
    while (upcoming := nth(first, k)) < end:
        k += 1
    return ExtraLine(
        key=key,
        source=source,
        inr=_paise(price * len(charged)),
        price=price,
        charged=charged,
        next_charge=upcoming,
    )


def extra_costs(start: date, end: date, usage: list[DayUsage], settings: Settings) -> ExtraCosts:
    """The fees charged in the period, and the API use counted in it."""
    s = settings
    days = max(0, (end - start).days)
    used = [u for u in usage if start <= u.day < end]
    tts = sum(u.tts for u in used)
    translit = sum(u.transliterate for u in used)
    number = _fee(
        "number", "sarvam", s.number_rent_month, s.number_since, every_days(RENT_DAYS), start, end
    )
    domain = _fee("domain", "other", s.domain_year, s.domain_since, every_months(12), start, end)
    lines = [
        number,
        ExtraLine(
            key="tts",
            source="sarvam",
            inr=_paise(s.price_tts_1k_chars * tts / THOUSAND),
            price=s.price_tts_1k_chars,
            count=tts,
        ),
        ExtraLine(
            key="transliterate",
            source="sarvam",
            inr=_paise(s.price_transliterate_1k_chars * translit / THOUSAND),
            price=s.price_transliterate_1k_chars,
            count=translit,
        ),
        domain,
    ]
    by_usage = {u.day: u for u in used}
    by_day: list[ExtraDay] = []
    for i in range(days):
        day = start + timedelta(days=i)
        u = by_usage.get(day, DayUsage(day=day))
        api = (
            s.price_tts_1k_chars * u.tts + s.price_transliterate_1k_chars * u.transliterate
        ) / THOUSAND
        rent = s.number_rent_month if day in (number.charged or []) else Decimal(0)
        fee = s.domain_year if day in (domain.charged or []) else Decimal(0)
        by_day.append(ExtraDay(day=day, sarvam=_paise(rent + api), other=_paise(fee)))
    return ExtraCosts(
        start=start,
        end=end,
        days=days,
        lines=lines,
        sarvam=sum((x.inr for x in lines if x.source == "sarvam"), Decimal(0)),
        other=sum((x.inr for x in lines if x.source == "other"), Decimal(0)),
        by_day=by_day,
    )
