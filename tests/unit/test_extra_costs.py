"""The costs outside calls: each fee in full on the day it is charged, API use priced."""

from datetime import date, timedelta
from decimal import Decimal

from arzi.calls.models import DayUsage
from arzi.core.config import Settings
from arzi.services.extra_costs import (
    ExtraCosts,
    ExtraLine,
    charge_days,
    every_days,
    every_months,
    extra_costs,
)

START = date(2026, 12, 7)  # the day the number was rented and the domain bought


def settings(**values: str) -> Settings:
    """Settings given by field name (set through their ARZI_ variables); the fees begin on START
    unless a test says otherwise."""
    aliases = {k: str(f.validation_alias) for k, f in Settings.model_fields.items()}
    values = {"number_since": START.isoformat(), "domain_since": START.isoformat(), **values}
    return Settings(_env_file=None, **{aliases[k]: v for k, v in values.items()})


def line(costs: ExtraCosts, key: str) -> ExtraLine:
    return next(x for x in costs.lines if x.key == key)


def test_the_rent_is_charged_every_30_days_and_the_domain_yearly() -> None:
    assert charge_days(START, every_days(30), START, date(2027, 3, 1)) == [
        date(2026, 12, 7),
        date(2027, 1, 6),
        date(2027, 2, 5),
    ]
    assert charge_days(START, every_months(12), START, date(2028, 12, 8)) == [
        date(2026, 12, 7),
        date(2027, 12, 7),
        date(2028, 12, 7),
    ]
    # a yearly fee first charged on 29 Feb is charged on 28 Feb in a common year
    assert charge_days(date(2028, 2, 29), every_months(12), date(2029, 1, 1), date(2030, 1, 1)) == [
        date(2029, 2, 28)
    ]


def test_a_period_holding_the_charge_day_carries_the_whole_fee() -> None:
    costs = extra_costs(START - timedelta(days=3), START + timedelta(days=4), [], settings())
    number, domain = line(costs, "number"), line(costs, "domain")
    assert (number.inr, number.charged) == (Decimal("59.00"), [START])
    assert (domain.inr, domain.charged) == (Decimal("109.19"), [START])
    assert number.next_charge == date(2027, 1, 6)
    assert costs.sarvam == Decimal("59.00")
    assert costs.other == Decimal("109.19")
    by_day = {d.day: d for d in costs.by_day}
    assert by_day[START].sarvam == Decimal("59.00")  # the whole rent on its day, none on others
    assert by_day[START + timedelta(days=1)].sarvam == Decimal("0.00")


def test_a_period_without_a_charge_day_carries_none() -> None:
    later = START + timedelta(days=5)
    costs = extra_costs(later, later + timedelta(days=7), [], settings())
    number = line(costs, "number")
    assert (number.inr, number.charged) == (Decimal("0.00"), [])
    assert number.next_charge == date(2027, 1, 6)
    before = extra_costs(START - timedelta(days=30), START, [], settings())
    assert before.sarvam == before.other == Decimal("0.00")  # nothing before the first charge
    assert line(before, "number").next_charge == START


def test_api_use_is_priced_per_thousand_characters_inside_the_period_only() -> None:
    usage = [
        DayUsage(day=START, tts=1500, transliterate=200),
        DayUsage(day=START + timedelta(days=1), tts=500),
        DayUsage(day=START + timedelta(days=7), tts=100_000),  # the day after the period
    ]
    costs = extra_costs(START, START + timedelta(days=7), usage, settings())
    tts = line(costs, "tts")
    assert (tts.inr, tts.count, tts.price) == (Decimal("4.00"), 2000, Decimal("2.00"))
    assert line(costs, "transliterate").inr == Decimal("0.40")
    assert costs.by_day[1].sarvam == Decimal("1.00")  # 500 characters, no rent that day


def test_the_totals_are_the_sums_of_the_rounded_lines() -> None:
    usage = [DayUsage(day=START, tts=333, transliterate=777)]
    costs = extra_costs(START, START + timedelta(days=30), usage, settings())
    sarvam = sum((x.inr for x in costs.lines if x.source == "sarvam"), Decimal(0))
    assert costs.sarvam == sarvam


def test_free_settings_and_an_empty_period_cost_nothing() -> None:
    free = settings(number_rent_month="0", domain_year="0", price_tts_1k_chars="0")
    costs = extra_costs(START, START + timedelta(days=30), [DayUsage(day=START, tts=9)], free)
    assert costs.sarvam == costs.other == Decimal(0)
    empty = extra_costs(START, START, [], settings())
    assert (empty.days, empty.by_day, empty.sarvam) == (0, [], Decimal(0))
