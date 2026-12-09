"""Where calls are kept: DynamoDB in the cloud and in docker compose, memory with no setup.

DynamoDB layout (one table): partition key ``phone``; sort key ``USER`` for the caller's summary
or ``CALL#<started ISO time>#<call id>`` for each call. A ``call_id-index`` finds a call by id.
Sarvam API use outside calls is counted per day under ``USAGE`` / ``DAY#<date>``.
"""

import asyncio
import logging
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Protocol

from arzi.calls.models import CallRecord, DayUsage, UsageKind, UserSummary, new_caller_id
from arzi.core.config import Settings

logger = logging.getLogger(__name__)
USAGE_PK = "USAGE"  # the partition that holds the daily usage counts, apart from callers


class CallStore(Protocol):
    """Everything the app needs from storage."""

    async def add_call(self, rec: CallRecord) -> None:
        """Store a new call and count it on the caller's summary."""

    async def save_call(self, rec: CallRecord) -> None:
        """Store the latest state of a call in progress."""

    async def close_call(self, rec: CallRecord) -> bool:
        """Store a finished call and add its cost to the caller once. False if already closed."""

    async def get_call(self, call_id: str) -> CallRecord | None: ...

    async def open_call_for(self, phone: str, since: datetime) -> CallRecord | None:
        """The caller's newest unfinished call updated at or after ``since``."""

    async def calls_for(self, phone: str) -> list[CallRecord]:
        """The caller's calls, newest first."""

    async def users(self) -> list[UserSummary]:
        """Every caller, the most recent caller first."""

    async def all_calls(self) -> list[CallRecord]:
        """Every call of every caller (for the admin dashboard's figures)."""

    async def caller_id_for(self, phone: str) -> str | None:
        """The caller's opaque id (used in History's addresses), or None for an unknown number."""

    async def phone_for(self, caller_id: str) -> str | None:
        """The phone number behind a caller id, or None when no caller has it."""

    async def add_usage(self, day: date, kind: UsageKind, chars: int) -> None:
        """Count ``chars`` characters sent to a Sarvam model API on ``day``."""

    async def usage(self, start: date, end: date) -> list[DayUsage]:
        """The days from ``start`` up to (not including) ``end`` that used any, in date order."""


def _sort_key(rec: CallRecord) -> str:
    return f"CALL#{rec.started_at.isoformat()}#{rec.call_id}"


class MemoryCallStore:
    """Calls kept in the process (lost on restart). Used when no database is configured."""

    def __init__(self) -> None:
        self._calls: dict[str, CallRecord] = {}
        self._users: dict[str, UserSummary] = {}
        self._usage: dict[date, DayUsage] = {}

    async def add_call(self, rec: CallRecord) -> None:
        self._calls[rec.call_id] = rec.model_copy(deep=True)
        user = self._users.get(rec.phone)
        if user is None:
            user = UserSummary(
                phone=rec.phone, first_call_at=rec.started_at, last_call_at=rec.started_at
            )
            self._users[rec.phone] = user
        user.calls += 1
        user.last_call_at = max(user.last_call_at, rec.started_at)

    async def save_call(self, rec: CallRecord) -> None:
        self._calls[rec.call_id] = rec.model_copy(deep=True)

    async def close_call(self, rec: CallRecord) -> bool:
        old = self._calls.get(rec.call_id)
        if old is not None and not old.is_open:
            return False
        if old is None:
            await self.add_call(rec)
        self._calls[rec.call_id] = rec.model_copy(deep=True)
        if rec.cost is not None:
            self._users[rec.phone].total_cost += rec.cost.total
        return True

    async def get_call(self, call_id: str) -> CallRecord | None:
        rec = self._calls.get(call_id)
        return rec.model_copy(deep=True) if rec else None

    async def open_call_for(self, phone: str, since: datetime) -> CallRecord | None:
        for rec in await self.calls_for(phone):
            if rec.is_open and rec.updated_at >= since:
                return rec
        return None

    async def calls_for(self, phone: str) -> list[CallRecord]:
        found = [r.model_copy(deep=True) for r in self._calls.values() if r.phone == phone]
        return sorted(found, key=lambda r: r.started_at, reverse=True)

    async def users(self) -> list[UserSummary]:
        return sorted(
            (u.model_copy() for u in self._users.values()),
            key=lambda u: u.last_call_at,
            reverse=True,
        )

    async def all_calls(self) -> list[CallRecord]:
        return [r.model_copy(deep=True) for r in self._calls.values()]

    async def caller_id_for(self, phone: str) -> str | None:
        user = self._users.get(phone)
        return user.caller_id if user else None

    async def phone_for(self, caller_id: str) -> str | None:
        return next((u.phone for u in self._users.values() if u.caller_id == caller_id), None)

    async def add_usage(self, day: date, kind: UsageKind, chars: int) -> None:
        row = self._usage.setdefault(day, DayUsage(day=day))
        setattr(row, kind, getattr(row, kind) + chars)

    async def usage(self, start: date, end: date) -> list[DayUsage]:
        return [u.model_copy() for d, u in sorted(self._usage.items()) if start <= d < end]


class DynamoCallStore:
    """Calls in a DynamoDB table. boto3 is synchronous, so each request runs in a thread."""

    def __init__(self, settings: Settings) -> None:
        import boto3  # imported here so the app starts without AWS libraries being touched

        resource = boto3.resource(
            "dynamodb",
            region_name=settings.aws_region,
            endpoint_url=settings.dynamodb_endpoint,
        )
        self._table = resource.Table(settings.dynamodb_table)

    @staticmethod
    def _item(rec: CallRecord) -> dict[str, Any]:
        return {
            "phone": rec.phone,
            "sk": _sort_key(rec),
            "call_id": rec.call_id,
            "ended": not rec.is_open,
            "data": rec.model_dump_json(),
        }

    @staticmethod
    def _record(item: dict[str, Any]) -> CallRecord:
        return CallRecord.model_validate_json(item["data"])

    async def add_call(self, rec: CallRecord) -> None:
        await asyncio.to_thread(self._table.put_item, Item=self._item(rec))
        started = rec.started_at.isoformat()
        await asyncio.to_thread(
            self._table.update_item,
            Key={"phone": rec.phone, "sk": "USER"},
            UpdateExpression=(
                "SET first_call_at = if_not_exists(first_call_at, :t), last_call_at = :t, "
                "caller_id = if_not_exists(caller_id, :cid) "
                "ADD calls :one, total_cost :zero"
            ),
            ExpressionAttributeValues={
                ":t": started,
                ":one": 1,
                ":zero": Decimal(0),
                ":cid": new_caller_id(),
            },
        )

    async def save_call(self, rec: CallRecord) -> None:
        await asyncio.to_thread(self._table.put_item, Item=self._item(rec))

    async def close_call(self, rec: CallRecord) -> bool:
        from botocore.exceptions import ClientError

        existing = await self.get_call(rec.call_id)
        if existing is None:
            await self.add_call(rec.model_copy(update={"ended_at": None}))
        try:
            await asyncio.to_thread(
                self._table.put_item,
                Item=self._item(rec),
                ConditionExpression="attribute_not_exists(ended) OR ended = :no",
                ExpressionAttributeValues={":no": False},
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return False
            raise
        if rec.cost is not None:
            await asyncio.to_thread(
                self._table.update_item,
                Key={"phone": rec.phone, "sk": "USER"},
                UpdateExpression="ADD total_cost :c",
                ExpressionAttributeValues={":c": rec.cost.total},
            )
        return True

    async def get_call(self, call_id: str) -> CallRecord | None:
        from boto3.dynamodb.conditions import Key

        resp = await asyncio.to_thread(
            self._table.query,
            IndexName="call_id-index",
            KeyConditionExpression=Key("call_id").eq(call_id),
        )
        items = resp.get("Items", [])
        return self._record(items[0]) if items else None

    async def _query_calls(self, phone: str, limit: int | None = None) -> list[CallRecord]:
        from boto3.dynamodb.conditions import Key

        kwargs: dict[str, Any] = {
            "KeyConditionExpression": Key("phone").eq(phone) & Key("sk").begins_with("CALL#"),
            "ScanIndexForward": False,
        }
        if limit:
            kwargs["Limit"] = limit
        records: list[CallRecord] = []
        while True:
            resp = await asyncio.to_thread(self._table.query, **kwargs)
            records.extend(self._record(i) for i in resp.get("Items", []))
            last = resp.get("LastEvaluatedKey")
            if not last or (limit and len(records) >= limit):
                return records
            kwargs["ExclusiveStartKey"] = last

    async def open_call_for(self, phone: str, since: datetime) -> CallRecord | None:
        for rec in await self._query_calls(phone, limit=5):
            if rec.is_open and rec.updated_at >= since:
                return rec
        return None

    async def calls_for(self, phone: str) -> list[CallRecord]:
        return await self._query_calls(phone)

    async def users(self) -> list[UserSummary]:
        from boto3.dynamodb.conditions import Attr

        kwargs: dict[str, Any] = {"FilterExpression": Attr("sk").eq("USER")}
        users: list[UserSummary] = []
        while True:
            resp = await asyncio.to_thread(self._table.scan, **kwargs)
            for item in resp.get("Items", []):
                caller_id = item.get("caller_id") or await self._give_caller_id(item["phone"])
                users.append(
                    UserSummary(
                        phone=item["phone"],
                        caller_id=caller_id or new_caller_id(),
                        first_call_at=datetime.fromisoformat(item["first_call_at"]),
                        last_call_at=datetime.fromisoformat(item["last_call_at"]),
                        calls=int(item.get("calls", 0)),
                        total_cost=Decimal(str(item.get("total_cost", 0))),
                    )
                )
            last = resp.get("LastEvaluatedKey")
            if not last:
                break
            kwargs["ExclusiveStartKey"] = last
        return sorted(users, key=lambda u: u.last_call_at, reverse=True)

    async def all_calls(self) -> list[CallRecord]:
        """One paginated scan of the call items (not one query per caller)."""
        from boto3.dynamodb.conditions import Attr

        kwargs: dict[str, Any] = {"FilterExpression": Attr("sk").begins_with("CALL#")}
        records: list[CallRecord] = []
        while True:
            resp = await asyncio.to_thread(self._table.scan, **kwargs)
            records.extend(self._record(i) for i in resp.get("Items", []))
            last = resp.get("LastEvaluatedKey")
            if not last:
                return records
            kwargs["ExclusiveStartKey"] = last

    async def _give_caller_id(self, phone: str) -> str | None:
        """A caller stored before caller ids existed gets one now (once: a stored id is kept)."""
        from botocore.exceptions import ClientError

        try:
            resp = await asyncio.to_thread(
                self._table.update_item,
                Key={"phone": phone, "sk": "USER"},
                UpdateExpression="SET caller_id = if_not_exists(caller_id, :cid)",
                ConditionExpression="attribute_exists(sk)",
                ExpressionAttributeValues={":cid": new_caller_id()},
                ReturnValues="ALL_NEW",
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return None  # no such caller
            raise
        return str(resp["Attributes"]["caller_id"])

    async def caller_id_for(self, phone: str) -> str | None:
        resp = await asyncio.to_thread(self._table.get_item, Key={"phone": phone, "sk": "USER"})
        item = resp.get("Item")
        if item is None:
            return None
        return (
            str(item["caller_id"]) if item.get("caller_id") else await self._give_caller_id(phone)
        )

    async def phone_for(self, caller_id: str) -> str | None:
        from boto3.dynamodb.conditions import Attr

        kwargs: dict[str, Any] = {
            "FilterExpression": Attr("sk").eq("USER") & Attr("caller_id").eq(caller_id)
        }
        while True:
            resp = await asyncio.to_thread(self._table.scan, **kwargs)
            for item in resp.get("Items", []):
                return str(item["phone"])
            last = resp.get("LastEvaluatedKey")
            if not last:
                return None
            kwargs["ExclusiveStartKey"] = last

    async def add_usage(self, day: date, kind: UsageKind, chars: int) -> None:
        await asyncio.to_thread(
            self._table.update_item,
            Key={"phone": USAGE_PK, "sk": f"DAY#{day.isoformat()}"},
            UpdateExpression="ADD #kind :n",  # atomic: two servers counting at once both count
            ExpressionAttributeNames={"#kind": kind},
            ExpressionAttributeValues={":n": chars},
        )

    async def usage(self, start: date, end: date) -> list[DayUsage]:
        from boto3.dynamodb.conditions import Key

        if end <= start:
            return []
        last = end - timedelta(days=1)
        kwargs: dict[str, Any] = {
            "KeyConditionExpression": Key("phone").eq(USAGE_PK)
            & Key("sk").between(f"DAY#{start.isoformat()}", f"DAY#{last.isoformat()}")
        }
        days: list[DayUsage] = []
        while True:
            resp = await asyncio.to_thread(self._table.query, **kwargs)
            days.extend(
                DayUsage(
                    day=date.fromisoformat(str(i["sk"]).removeprefix("DAY#")),
                    tts=int(i.get("tts", 0)),
                    transliterate=int(i.get("transliterate", 0)),
                )
                for i in resp.get("Items", [])
            )
            more = resp.get("LastEvaluatedKey")
            if not more:
                return days
            kwargs["ExclusiveStartKey"] = more


def create_local_table(settings: Settings) -> None:
    """Create the table in DynamoDB Local (docker compose) if it is not there yet. In AWS the
    table comes from ``infra/arzi-calls.yaml``."""
    import boto3

    client = boto3.client(
        "dynamodb", region_name=settings.aws_region, endpoint_url=settings.dynamodb_endpoint
    )
    if settings.dynamodb_table in client.list_tables()["TableNames"]:
        return
    client.create_table(
        TableName=settings.dynamodb_table,
        BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[
            {"AttributeName": "phone", "AttributeType": "S"},
            {"AttributeName": "sk", "AttributeType": "S"},
            {"AttributeName": "call_id", "AttributeType": "S"},
        ],
        KeySchema=[
            {"AttributeName": "phone", "KeyType": "HASH"},
            {"AttributeName": "sk", "KeyType": "RANGE"},
        ],
        GlobalSecondaryIndexes=[
            {
                "IndexName": "call_id-index",
                "KeySchema": [{"AttributeName": "call_id", "KeyType": "HASH"}],
                "Projection": {"ProjectionType": "ALL"},
            }
        ],
    )
    logger.info("created local DynamoDB table %s", settings.dynamodb_table)


def make_store(settings: Settings) -> CallStore:
    """DynamoDB when it is configured (a local endpoint, or ``ARZI_USE_DYNAMODB`` in the cloud),
    otherwise memory, so the app always starts."""
    if settings.dynamodb_endpoint or settings.use_dynamodb:
        logger.info("calls are kept in DynamoDB table %s", settings.dynamodb_table)
        return DynamoCallStore(settings)
    logger.warning("no database configured: calls are kept in memory until restart")
    return MemoryCallStore()
