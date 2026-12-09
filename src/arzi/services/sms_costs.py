"""What Arzi's SMS cost, read from Fast2SMS's own records (its SMS Logs API).

Fast2SMS lists each SMS it sent with the amount it took from the wallet (``amount_debited``),
but answers for at most 3 days per request. So a period is read as fixed 3-day windows on one
grid (every period then shares windows), several at once, and each window is kept for a while:
a finished window never changes, so it is kept a day; one that reaches into the last two days
only a few minutes. Any failure gives no figure rather than an error: the receipt then says the
SMS cost could not be read. No phone number is kept or returned.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

import aiohttp
from pydantic import BaseModel

from arzi.core.config import Settings

logger = logging.getLogger(__name__)
LOGS_URL = "https://www.fast2sms.com/dev/sms_logs"
TIMEOUT = aiohttp.ClientTimeout(total=10)
GRID_START = date(2020, 1, 1)  # windows are [GRID_START + 3k, GRID_START + 3k + 2], inclusive
WINDOW_DAYS = 3  # Fast2SMS: "You can fetch only 3 days of analytics at a time"
PAGE_SIZE = 100
AT_ONCE = 5
SETTLED_S = 24 * 60 * 60  # a window that ended two days ago or more
RECENT_S = 10 * 60  # a window that reaches into the last two days

# fetch(from, to, page) -> Fast2SMS's JSON reply for that page of that window
Fetch = Callable[[date, date, int], Awaitable[dict[str, Any]]]


class SmsMessage(BaseModel):
    """One SMS as Fast2SMS charged it (India's day it was sent)."""

    day: date
    inr: Decimal
    delivered: bool


class SmsDay(BaseModel):
    day: date
    inr: Decimal
    messages: int


class SmsCosts(BaseModel):
    """The SMS sent from ``start`` up to (not including) ``end`` and what they cost."""

    start: date
    end: date
    messages: int
    delivered: int
    inr: Decimal
    by_day: list[SmsDay]


class Fast2SmsError(RuntimeError):
    """Fast2SMS refused the request or answered with something unreadable."""


def _windows(start: date, end: date) -> list[date]:
    """The first day of every grid window that overlaps [start, end)."""
    if end <= start:
        return []
    first = (start - GRID_START).days // WINDOW_DAYS
    last = (end - timedelta(days=1) - GRID_START).days // WINDOW_DAYS
    return [GRID_START + timedelta(days=WINDOW_DAYS * k) for k in range(first, last + 1)]


def _message(row: dict[str, Any]) -> SmsMessage:
    # "08-12-2026 04:28:20 PM": day first, India time
    sent = datetime.strptime(str(row["sent_time"]), "%d-%m-%Y %I:%M:%S %p")
    return SmsMessage(
        day=sent.date(),
        inr=Decimal(str(row.get("amount_debited") or 0)),
        delivered=str(row.get("status", "")).lower() == "delivered",
    )


class SmsCostReader:
    """Reads and caches what Arzi's SMS cost. Off (None) without a Fast2SMS key."""

    def __init__(
        self,
        settings: Settings,
        fetch: Fetch | None = None,
        clock: Callable[[], float] = time.monotonic,
        today: Callable[[], date] = date.today,
    ) -> None:
        self._settings = settings
        self._fetch = fetch or self._http_fetch
        self._clock = clock
        self._today = today
        self._cache: dict[date, tuple[float, list[SmsMessage]]] = {}

    @property
    def enabled(self) -> bool:
        key = self._settings.fast2sms_api_key
        return bool(key and key.get_secret_value())

    async def _http_fetch(self, first: date, last: date, page: int) -> dict[str, Any]:
        key = self._settings.fast2sms_api_key
        assert key is not None  # costs() checks enabled first
        params = {
            "from": first.isoformat(),
            "to": last.isoformat(),
            "limit": str(PAGE_SIZE),
            "page": str(page),
        }
        try:
            async with (
                aiohttp.ClientSession(timeout=TIMEOUT) as http,
                http.get(
                    LOGS_URL, params=params, headers={"authorization": key.get_secret_value()}
                ) as resp,
            ):
                body = await resp.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
            raise Fast2SmsError(f"could not read Fast2SMS logs: {exc!r}") from exc
        if resp.status != 200 or not isinstance(body, dict) or not body.get("success"):
            message = body.get("message") if isinstance(body, dict) else None
            raise Fast2SmsError(f"Fast2SMS logs refused (HTTP {resp.status}): {message}")
        return body

    async def _window(self, first: date) -> list[SmsMessage]:
        cached = self._cache.get(first)
        last = first + timedelta(days=WINDOW_DAYS - 1)
        keep = SETTLED_S if last < self._today() - timedelta(days=1) else RECENT_S
        if cached and self._clock() - cached[0] < keep:
            return cached[1]
        found: list[SmsMessage] = []
        page = 1
        while True:
            body = await self._fetch(first, last, page)
            for request in body.get("data") or []:
                found.extend(_message(row) for row in request.get("delivery_status") or [])
            pages = (body.get("pagination") or {}).get("total_pages") or 1
            if page >= int(pages):
                break
            page += 1
        self._cache[first] = (self._clock(), found)
        return found

    async def costs(self, start: date, end: date) -> SmsCosts | None:
        """The SMS from ``start`` up to (not including) ``end``; None when off or unreadable."""
        if not self.enabled:
            return None
        gate = asyncio.Semaphore(AT_ONCE)

        async def one(first: date) -> list[SmsMessage]:
            async with gate:
                return await self._window(first)

        try:
            windows = await asyncio.gather(*(one(w) for w in _windows(start, end)))
        except (Fast2SmsError, KeyError, ValueError) as exc:
            logger.warning("could not read SMS costs: %s", exc)
            return None
        sent = [m for w in windows for m in w if start <= m.day < end]
        per_day: dict[date, list[SmsMessage]] = {}
        for m in sent:
            per_day.setdefault(m.day, []).append(m)
        return SmsCosts(
            start=start,
            end=end,
            messages=len(sent),
            delivered=sum(m.delivered for m in sent),
            inr=sum((m.inr for m in sent), Decimal(0)),
            by_day=[
                SmsDay(day=d, inr=sum((m.inr for m in ms), Decimal(0)), messages=len(ms))
                for d, ms in sorted(per_day.items())
            ],
        )
