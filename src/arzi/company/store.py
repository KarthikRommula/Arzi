"""Where complaints and a company's rules are kept.

They live in the calls table under their own partition, ``COMPANY#<id>``, so no new table is
needed: ``COMPLAINT#<number>`` for each complaint, ``COUNTER`` for the last number given, and
``RULES``. A complaint is saved only over the version it was read from, so two servers running at
once (during a deploy) can never both place the same call.
"""

import asyncio
from typing import Any, Protocol

from arzi.company.models import Complaint
from arzi.company.rules import Rules
from arzi.core.config import Settings
from arzi.core.exceptions import ArziError

FIRST_NUMBER = 101


class StaleComplaintError(ArziError):
    """The complaint changed since it was read."""


class ComplaintStore(Protocol):
    async def next_number(self, company: str) -> int:
        """The next complaint number, never given twice."""

    async def save(self, c: Complaint) -> None:
        """Store it as the next version; ``StaleComplaintError`` if another copy got there first."""

    async def get(self, company: str, number: int) -> Complaint | None: ...

    async def all(self, company: str) -> list[Complaint]:
        """Every complaint, the newest first."""

    async def rules(self, company: str) -> Rules | None: ...

    async def save_rules(self, company: str, rules: Rules) -> None: ...


class MemoryComplaintStore:
    """Kept in the process (lost on restart), like calls with no database."""

    def __init__(self) -> None:
        self._items: dict[tuple[str, int], Complaint] = {}
        self._counters: dict[str, int] = {}
        self._rules: dict[str, Rules] = {}

    async def next_number(self, company: str) -> int:
        self._counters[company] = self._counters.get(company, FIRST_NUMBER - 1) + 1
        return self._counters[company]

    async def save(self, c: Complaint) -> None:
        old = self._items.get((c.company, c.number))
        if (old.version if old else 0) != c.version:
            raise StaleComplaintError(c.complaint_id)
        c.version += 1
        self._items[(c.company, c.number)] = c.model_copy(deep=True)

    async def get(self, company: str, number: int) -> Complaint | None:
        found = self._items.get((company, number))
        return found.model_copy(deep=True) if found else None

    async def all(self, company: str) -> list[Complaint]:
        found = [c.model_copy(deep=True) for (co, _), c in self._items.items() if co == company]
        return sorted(found, key=lambda c: c.number, reverse=True)

    async def rules(self, company: str) -> Rules | None:
        found = self._rules.get(company)
        return found.model_copy(deep=True) if found else None

    async def save_rules(self, company: str, rules: Rules) -> None:
        self._rules[company] = rules.model_copy(deep=True)


class DynamoComplaintStore:
    """In the calls table. boto3 is synchronous, so each request runs in a thread."""

    def __init__(self, settings: Settings) -> None:
        import boto3  # imported here so the app starts without AWS libraries being touched

        resource = boto3.resource(
            "dynamodb",
            region_name=settings.aws_region,
            endpoint_url=settings.dynamodb_endpoint,
        )
        self._table = resource.Table(settings.dynamodb_table)

    @staticmethod
    def _pk(company: str) -> str:
        return f"COMPANY#{company}"

    @staticmethod
    def _sk(number: int) -> str:
        return f"COMPLAINT#{number:08d}"

    async def next_number(self, company: str) -> int:
        resp = await asyncio.to_thread(
            self._table.update_item,
            Key={"phone": self._pk(company), "sk": "COUNTER"},
            UpdateExpression="ADD given :one",  # atomic: two calls at once get two numbers
            ExpressionAttributeValues={":one": 1},
            ReturnValues="ALL_NEW",
        )
        return FIRST_NUMBER - 1 + int(resp["Attributes"]["given"])

    async def save(self, c: Complaint) -> None:
        from botocore.exceptions import ClientError

        read = c.version
        item = {
            "phone": self._pk(c.company),
            "sk": self._sk(c.number),
            "version": read + 1,
            "data": c.model_copy(update={"version": read + 1}).model_dump_json(),
        }
        if read == 0:
            condition: dict[str, Any] = {"ConditionExpression": "attribute_not_exists(sk)"}
        else:
            condition = {
                "ConditionExpression": "version = :read",
                "ExpressionAttributeValues": {":read": read},
            }
        try:
            await asyncio.to_thread(self._table.put_item, Item=item, **condition)
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise StaleComplaintError(c.complaint_id) from exc
            raise
        c.version = read + 1

    async def get(self, company: str, number: int) -> Complaint | None:
        resp = await asyncio.to_thread(
            self._table.get_item,
            Key={"phone": self._pk(company), "sk": self._sk(number)},
            ConsistentRead=True,
        )
        item = resp.get("Item")
        return Complaint.model_validate_json(item["data"]) if item else None

    async def all(self, company: str) -> list[Complaint]:
        from boto3.dynamodb.conditions import Key

        kwargs: dict[str, Any] = {
            "KeyConditionExpression": Key("phone").eq(self._pk(company))
            & Key("sk").begins_with("COMPLAINT#"),
            "ScanIndexForward": False,
        }
        found: list[Complaint] = []
        while True:
            resp = await asyncio.to_thread(self._table.query, **kwargs)
            found.extend(Complaint.model_validate_json(i["data"]) for i in resp.get("Items", []))
            last = resp.get("LastEvaluatedKey")
            if not last:
                return found
            kwargs["ExclusiveStartKey"] = last

    async def rules(self, company: str) -> Rules | None:
        resp = await asyncio.to_thread(
            self._table.get_item, Key={"phone": self._pk(company), "sk": "RULES"}
        )
        item = resp.get("Item")
        return Rules.model_validate_json(item["data"]) if item else None

    async def save_rules(self, company: str, rules: Rules) -> None:
        await asyncio.to_thread(
            self._table.put_item,
            Item={"phone": self._pk(company), "sk": "RULES", "data": rules.model_dump_json()},
        )


def make_complaint_store(settings: Settings) -> ComplaintStore:
    if settings.dynamodb_endpoint or settings.use_dynamodb:
        return DynamoComplaintStore(settings)
    return MemoryComplaintStore()
