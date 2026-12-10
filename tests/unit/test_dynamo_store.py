"""The DynamoDB store's caller ids, against a mocked DynamoDB (moto)."""

import re
from collections.abc import Iterator
from datetime import UTC, date, datetime

import boto3
import pytest
from moto import mock_aws

from arzi.calls.models import CallRecord
from arzi.calls.store import DynamoCallStore, create_local_table
from arzi.core.config import Settings

PHONE = "+919000000000"
CALLER_ID = re.compile(r"u_[0-9a-f]{12}")


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> Iterator[DynamoCallStore]:
    for key in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
        monkeypatch.setenv(key, "testing")
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    with mock_aws():
        settings = Settings(_env_file=None)
        create_local_table(settings)
        yield DynamoCallStore(settings)


def a_call(phone: str = PHONE) -> CallRecord:
    started = datetime(2026, 12, 9, 8, 30, tzinfo=UTC)
    return CallRecord(phone=phone, channel="web", started_at=started, updated_at=started)


async def test_a_new_caller_gets_an_opaque_id_both_ways(store: DynamoCallStore) -> None:
    await store.add_call(a_call())
    await store.add_call(a_call())  # a second call keeps the same id
    (user,) = await store.users()
    assert CALLER_ID.fullmatch(user.caller_id)
    assert user.calls == 2
    assert await store.caller_id_for(PHONE) == user.caller_id
    assert await store.phone_for(user.caller_id) == PHONE


async def test_a_caller_stored_before_ids_gets_one_that_stays(store: DynamoCallStore) -> None:
    table = boto3.resource("dynamodb", region_name="ap-south-1").Table("arzi-calls")
    table.put_item(
        Item={
            "phone": PHONE,
            "sk": "USER",
            "first_call_at": "2026-12-08T15:22:24+00:00",
            "last_call_at": "2026-12-09T13:59:43+00:00",
            "calls": 6,
        }
    )
    (first,) = await store.users()
    (again,) = await store.users()
    assert CALLER_ID.fullmatch(first.caller_id)
    assert again.caller_id == first.caller_id
    assert await store.caller_id_for(PHONE) == first.caller_id


async def test_unknown_numbers_and_ids_find_nothing(store: DynamoCallStore) -> None:
    assert await store.caller_id_for(PHONE) is None
    assert await store.phone_for("u_000000000000") is None
    assert await store.users() == []  # looking did not create a caller


async def test_sarvam_api_use_adds_up_per_day_apart_from_callers(store: DynamoCallStore) -> None:
    d1, d2, d3 = date(2026, 12, 9), date(2026, 12, 10), date(2026, 12, 11)
    await store.add_usage(d1, "tts", 120)
    await store.add_usage(d1, "tts", 30)
    await store.add_usage(d1, "transliterate", 18)
    await store.add_usage(d2, "transliterate", 7)

    await store.add_usage(d3, "tts", 999)  # outside the range asked for
    days = await store.usage(d1, d3)
    assert [(u.day, u.tts, u.transliterate) for u in days] == [(d1, 150, 18), (d2, 0, 7)]
    assert await store.usage(d2, d2) == []
    assert await store.users() == []  # the counts are not callers
    assert await store.all_calls() == []  # nor calls
