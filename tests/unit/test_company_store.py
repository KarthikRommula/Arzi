"""Where complaints are kept: in the process, and in DynamoDB (mocked by moto)."""

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from moto import mock_aws

from arzi.calls.models import CallRecord
from arzi.calls.store import DynamoCallStore, create_local_table
from arzi.company.models import Complaint
from arzi.company.rules import Rules
from arzi.company.store import (
    ComplaintStore,
    DynamoComplaintStore,
    MemoryComplaintStore,
    StaleComplaintError,
)
from arzi.core.config import Settings

NOW = datetime(2026, 12, 10, tzinfo=UTC)


@pytest.fixture(params=["memory", "dynamodb"])
def store(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> Iterator:
    if request.param == "memory":
        yield MemoryComplaintStore()
        return
    for key in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
        monkeypatch.setenv(key, "testing")
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    with mock_aws():
        create_local_table(Settings(_env_file=None))
        yield DynamoComplaintStore(Settings(_env_file=None))


def a_complaint(number: int = 101, company: str = "sitara") -> Complaint:
    return Complaint(
        number=number,
        complaint_id=f"UP-{number}",
        company=company,
        phone="+919000000000",
        call_id="c_1",
        created_at=NOW,
        updated_at=NOW,
    )


async def test_numbers_start_at_101_and_never_repeat(store: ComplaintStore) -> None:
    assert [await store.next_number("sitara") for _ in range(3)] == [101, 102, 103]
    assert await store.next_number("other") == 101


async def test_a_complaint_comes_back_as_it_was_saved(store: ComplaintStore) -> None:
    c = a_complaint()
    c.log(NOW, "staff", "Approved a call.")
    await store.save(c)
    assert await store.get("sitara", 101) == c
    assert await store.get("sitara", 102) is None
    assert await store.get("other", 101) is None


async def test_the_newest_is_listed_first_and_companies_stay_apart(store: ComplaintStore) -> None:
    for number in (101, 102, 110):
        await store.save(a_complaint(number))
    await store.save(a_complaint(101, "other"))
    assert [c.number for c in await store.all("sitara")] == [110, 102, 101]


async def test_an_older_copy_never_overwrites_a_newer_one(store: ComplaintStore) -> None:
    await store.save(a_complaint())
    mine, theirs = await store.get("sitara", 101), await store.get("sitara", 101)
    assert mine is not None and theirs is not None
    theirs.name = "theirs"
    await store.save(theirs)
    mine.name = "mine"
    with pytest.raises(StaleComplaintError):
        await store.save(mine)
    saved = await store.get("sitara", 101)
    assert saved is not None and saved.name == "theirs"


async def test_a_number_already_used_is_not_taken_over(store: ComplaintStore) -> None:
    await store.save(a_complaint())
    with pytest.raises(StaleComplaintError):
        await store.save(a_complaint())


async def test_rules_are_kept(store: ComplaintStore) -> None:
    assert await store.rules("sitara") is None
    await store.save_rules("sitara", Rules(policies=["Paid by the 7th."]))
    saved = await store.rules("sitara")
    assert saved is not None and saved.policies == ["Paid by the 7th."]


async def test_complaints_do_not_appear_among_callers_or_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for key in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
        monkeypatch.setenv(key, "testing")
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    with mock_aws():
        settings = Settings(_env_file=None)
        create_local_table(settings)
        complaints, calls = DynamoComplaintStore(settings), DynamoCallStore(settings)
        await complaints.next_number("sitara")
        await complaints.save(a_complaint())
        await complaints.save_rules("sitara", Rules())
        rec = CallRecord(phone="+919000000000", channel="web", started_at=NOW, updated_at=NOW)
        await calls.add_call(rec)
        assert [u.phone for u in await calls.users()] == ["+919000000000"]
        assert [r.call_id for r in await calls.all_calls()] == [rec.call_id]
