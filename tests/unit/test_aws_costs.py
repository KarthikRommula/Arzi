"""Arzi's AWS bill from Cost Explorer: summed per service, converted to rupees, cached."""

from datetime import date
from decimal import Decimal
from typing import Any

from arzi.core.config import Settings
from arzi.services.aws_costs import AwsCostReader

START, END = date(2026, 12, 1), date(2026, 12, 10)


class FakeCostExplorer:
    """Answers get_cost_and_usage like Cost Explorer, in two pages, and counts the calls."""

    def __init__(self, fail: bool = False) -> None:
        self.calls: list[dict[str, Any]] = []
        self.fail = fail

    def get_cost_and_usage(self, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(kwargs)
        if self.fail:
            raise RuntimeError("AccessDenied")

        def group(service: str, amount: str) -> dict[str, Any]:
            return {
                "Keys": [service],
                "Metrics": {"UnblendedCost": {"Amount": amount, "Unit": "USD"}},
            }

        if "NextPageToken" not in kwargs:
            groups = [group("Amazon Lightsail", "1.00"), group("Amazon ECR", "0.01")]
            day1 = {"TimePeriod": {"Start": "2026-12-01"}, "Groups": groups}
            return {"ResultsByTime": [day1], "NextPageToken": "page-2"}
        day2 = {
            "TimePeriod": {"Start": "2026-12-02"},
            "Groups": [group("Amazon Lightsail", "0.50")],
        }
        return {"ResultsByTime": [day2]}


def reader(client: FakeCostExplorer) -> AwsCostReader:
    settings = Settings(_env_file=None, ARZI_AWS_COSTS=True, ARZI_USD_INR="95")
    return AwsCostReader(settings, client_factory=lambda: client)


async def test_costs_are_summed_per_service_and_converted_to_rupees() -> None:
    client = FakeCostExplorer()
    costs = await reader(client).costs(START, END)
    assert costs is not None
    assert costs.usd == Decimal("1.51")
    assert costs.inr == Decimal("143.45")  # 142.50 + 0.95: the sum of the listed lines
    assert costs.rate == Decimal("95")
    assert [(s.service, s.usd) for s in costs.services] == [
        ("Amazon Lightsail", Decimal("1.50")),
        ("Amazon ECR", Decimal("0.01")),
    ]
    first = client.calls[0]
    assert first["Filter"] == {"Tags": {"Key": "project", "Values": ["arzi"]}}
    assert first["TimePeriod"] == {"Start": "2026-12-01", "End": "2026-12-10"}


async def test_the_bill_is_read_once_per_period_then_cached() -> None:
    client = FakeCostExplorer()
    r = reader(client)
    await r.costs(START, END)
    await r.costs(START, END)
    assert len(client.calls) == 2  # two pages, one read


async def test_a_failure_gives_no_figure_instead_of_an_error() -> None:
    assert await reader(FakeCostExplorer(fail=True)).costs(START, END) is None


async def test_switched_off_it_reads_nothing() -> None:
    client = FakeCostExplorer()
    r = AwsCostReader(Settings(_env_file=None, ARZI_AWS_COSTS=False), client_factory=lambda: client)
    assert await r.costs(START, END) is None
    assert client.calls == []


async def test_the_lines_add_up_even_with_a_service_under_a_cent() -> None:
    class Tiny(FakeCostExplorer):
        def get_cost_and_usage(self, **kwargs: Any) -> dict[str, Any]:
            def group(service: str, amount: str) -> dict[str, Any]:
                metric = {"UnblendedCost": {"Amount": amount, "Unit": "USD"}}
                return {"Keys": [service], "Metrics": metric}

            groups = [group("Amazon Lightsail", "0.2574"), group("Amazon ECR", "0.0041")]
            return {"ResultsByTime": [{"Groups": groups}]}

    costs = await reader(Tiny()).costs(START, END)
    assert costs is not None
    assert [s.service for s in costs.services] == ["Amazon Lightsail", "Amazon ECR"]
    assert costs.inr == sum(s.inr for s in costs.services)


async def test_the_bill_is_also_given_day_by_day() -> None:
    costs = await reader(FakeCostExplorer()).costs(START, END)
    assert costs is not None
    assert [(d.day, d.inr) for d in costs.by_day] == [
        (date(2026, 12, 1), Decimal("95.95")),
        (date(2026, 12, 2), Decimal("47.50")),
    ]
