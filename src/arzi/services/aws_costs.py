"""Arzi's AWS bill, read from Cost Explorer for the resources tagged ``project=arzi``.

Lightsail (the website and server), ECR (the container images) and DynamoDB (the calls) carry
the tag; it is an active cost-allocation tag, so Cost Explorer can filter by it. Cost Explorer
answers in US dollars, up to a day late, and charges $0.01 per request, so each period is read
once and kept for a few hours. A failure (no permission, no network) gives no figure rather than
an error: the dashboard then says the AWS cost could not be read.
"""

import asyncio
import logging
import time
from collections.abc import Callable
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from pydantic import BaseModel

from arzi.core.config import Settings

logger = logging.getLogger(__name__)
CACHE_S = 6 * 60 * 60
CENTS = Decimal("0.01")


class ServiceCost(BaseModel):
    """One AWS service's cost in the period, in dollars and in rupees (both rounded)."""

    service: str
    usd: Decimal
    inr: Decimal


class DayCost(BaseModel):
    """The AWS cost of one day (Cost Explorer's day, UTC), in rupees."""

    day: date
    inr: Decimal


class AwsCosts(BaseModel):
    """The AWS bill for one period: in dollars, in rupees at ``rate``, and per service."""

    start: date
    end: date  # exclusive, as Cost Explorer takes it
    usd: Decimal
    inr: Decimal
    rate: Decimal
    services: list[ServiceCost]
    by_day: list[DayCost]  # for the spend-per-day chart


class AwsCostReader:
    """Reads and caches Arzi's AWS costs. ``client_factory`` makes a Cost Explorer client."""

    def __init__(
        self,
        settings: Settings,
        client_factory: Callable[[], Any] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._settings = settings
        self._client_factory = client_factory or self._boto_client
        self._clock = clock
        self._cache: dict[tuple[date, date], tuple[float, AwsCosts]] = {}

    def _boto_client(self) -> Any:
        # the same sign-in as the database: the AWS profile on a laptop, the key pair in the cloud
        session = self._settings.aws_session()
        return session.client("ce", region_name="us-east-1")  # Cost Explorer lives in us-east-1

    async def costs(self, start: date, end: date) -> AwsCosts | None:
        """The bill from ``start`` up to (not including) ``end``; None when off or unreadable."""
        if not self._settings.aws_costs:
            return None
        key = (start, end)
        cached = self._cache.get(key)
        if cached and self._clock() - cached[0] < CACHE_S:
            return cached[1]
        try:
            result = await asyncio.to_thread(self._read, start, end)
        except Exception as exc:  # any AWS or network failure: report no figure, keep serving
            logger.warning("could not read AWS costs: %s", exc)
            return None
        self._cache[key] = (self._clock(), result)
        return result

    def _read(self, start: date, end: date) -> AwsCosts:
        client = self._client_factory()
        s = self._settings
        request: dict[str, Any] = {
            "TimePeriod": {"Start": start.isoformat(), "End": end.isoformat()},
            "Granularity": "DAILY",  # by day for the chart; summed per service for the receipt
            "Metrics": ["UnblendedCost"],
            "Filter": {"Tags": {"Key": s.aws_cost_tag_key, "Values": [s.aws_cost_tag_value]}},
            "GroupBy": [{"Type": "DIMENSION", "Key": "SERVICE"}],
        }
        per_service: dict[str, Decimal] = {}
        per_day: dict[date, Decimal] = {}
        while True:
            page = client.get_cost_and_usage(**request)
            for period in page.get("ResultsByTime", []):
                day = date.fromisoformat(
                    period.get("TimePeriod", {}).get("Start", start.isoformat())
                )
                for group in period.get("Groups", []):
                    name = group["Keys"][0]
                    amount = Decimal(group["Metrics"]["UnblendedCost"]["Amount"])
                    per_service[name] = per_service.get(name, Decimal(0)) + amount
                    per_day[day] = per_day.get(day, Decimal(0)) + amount
            token = page.get("NextPageToken")
            if not token:
                break
            request["NextPageToken"] = token
        rate = s.usd_inr
        # every service with any cost is listed, and the totals are the sums of the listed lines,
        # so the receipt always adds up (a service under a cent shows as $0.00)
        services = [
            ServiceCost(
                service=name,
                usd=usd.quantize(CENTS, rounding=ROUND_HALF_UP),
                inr=(usd * rate).quantize(CENTS, rounding=ROUND_HALF_UP),
            )
            for name, usd in sorted(per_service.items(), key=lambda kv: -kv[1])
            if usd > 0
        ]
        return AwsCosts(
            start=start,
            end=end,
            usd=sum((x.usd for x in services), Decimal(0)),
            inr=sum((x.inr for x in services), Decimal(0)),
            rate=rate,
            services=services,
            by_day=[
                DayCost(day=d, inr=(usd * rate).quantize(CENTS, rounding=ROUND_HALF_UP))
                for d, usd in sorted(per_day.items())
                if usd > 0
            ],
        )
