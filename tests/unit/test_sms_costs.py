"""What the SMS cost, read from Fast2SMS's logs in 3-day windows, cached, never failing a page."""

from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest

from arzi.core.config import Settings
from arzi.services.sms_costs import Fast2SmsError, SmsCostReader, _windows

TODAY = date(2026, 12, 10)


def row(sent: str, amount: str, status: str = "Delivered") -> dict[str, Any]:
    return {
        "mobile": 9876543210,
        "sent_time": sent,
        "amount_debited": amount,
        "sms_count": 1,
        "status": status,
    }


# what Fast2SMS answered for 8-10 Dec 2026 (numbers made up)
LOG = [
    row("08-12-2026 04:28:20 PM", "7.0000"),
    row("09-12-2026 03:43:20 AM", "7.0000", "Failed"),
    row("09-12-2026 03:45:37 AM", "21.0000"),
]


class FakeFast2Sms:
    def __init__(self, rows: list[dict[str, Any]], per_page: int = 100) -> None:
        self.rows = rows
        self.per_page = per_page
        self.asked: list[tuple[date, date, int]] = []
        self.fail = False

    async def __call__(self, first: date, last: date, page: int) -> dict[str, Any]:
        self.asked.append((first, last, page))
        assert (last - first).days == 2  # never more than 3 days at a time
        if self.fail:
            raise Fast2SmsError("down")
        inside = [r for r in self.rows if first <= _day(r) <= last]
        chunk = inside[(page - 1) * self.per_page : page * self.per_page]
        pages = max(1, -(-len(inside) // self.per_page))
        return {
            "success": True,
            "data": [{"request_id": f"r{i}", "delivery_status": [r]} for i, r in enumerate(chunk)],
            "pagination": {"total_pages": pages},
        }


def _day(r: dict[str, Any]) -> date:
    d, m, y = r["sent_time"][:10].split("-")
    return date(int(y), int(m), int(d))


def reader(fake: FakeFast2Sms, clock: list[float] | None = None) -> SmsCostReader:
    settings = Settings(_env_file=None, FAST2SMS_API_KEY="f2s-test-key")
    t = clock if clock is not None else [0.0]
    return SmsCostReader(settings, fetch=fake, clock=lambda: t[0], today=lambda: TODAY)


def test_windows_sit_on_one_grid_and_cover_the_period() -> None:
    weeks = _windows(TODAY - timedelta(days=6), TODAY + timedelta(days=1))
    assert all((w - date(2020, 1, 1)).days % 3 == 0 for w in weeks)
    assert weeks[0] <= TODAY - timedelta(days=6) and weeks[-1] + timedelta(days=2) >= TODAY
    assert _windows(TODAY, TODAY) == []


async def test_the_period_adds_up_what_fast2sms_debited() -> None:
    costs = await reader(FakeFast2Sms(LOG)).costs(TODAY - timedelta(days=6), TODAY)
    assert costs is not None
    assert (costs.messages, costs.delivered, costs.inr) == (3, 2, Decimal("35"))
    assert [(d.day, d.inr, d.messages) for d in costs.by_day] == [
        (date(2026, 12, 8), Decimal("7"), 1),
        (date(2026, 12, 9), Decimal("28"), 2),
    ]


async def test_messages_outside_the_period_are_left_out() -> None:
    costs = await reader(FakeFast2Sms(LOG)).costs(date(2026, 12, 9), TODAY)
    assert costs is not None
    assert costs.inr == Decimal("28")


async def test_every_page_is_read() -> None:
    fake = FakeFast2Sms(LOG, per_page=1)
    costs = await reader(fake).costs(date(2026, 12, 8), TODAY)
    assert costs is not None and costs.messages == 3
    assert max(page for _, _, page in fake.asked) >= 2


async def test_windows_are_kept_settled_ones_longer() -> None:
    fake = FakeFast2Sms(LOG)
    clock = [0.0]
    r = reader(fake, clock)
    await r.costs(TODAY - timedelta(days=30), TODAY + timedelta(days=1))
    first = len(fake.asked)
    clock[0] = 11 * 60  # past the recent windows' 10 minutes, well inside a settled day
    await r.costs(TODAY - timedelta(days=30), TODAY + timedelta(days=1))
    asked_again = fake.asked[first:]
    assert asked_again  # the window with today in it is read again
    assert all(last >= TODAY - timedelta(days=1) for _, last, _ in asked_again)


async def test_a_failure_gives_no_figure_and_is_not_kept(caplog: pytest.LogCaptureFixture) -> None:
    fake = FakeFast2Sms(LOG)
    fake.fail = True
    r = reader(fake)
    assert await r.costs(date(2026, 12, 8), TODAY) is None
    assert "could not read SMS costs" in caplog.text
    fake.fail = False
    assert await r.costs(date(2026, 12, 8), TODAY) is not None


async def test_without_a_key_there_is_no_sms_line() -> None:
    fake = FakeFast2Sms(LOG)
    off = SmsCostReader(Settings(_env_file=None), fetch=fake)
    assert await off.costs(date(2026, 12, 8), TODAY) is None
    assert fake.asked == []
