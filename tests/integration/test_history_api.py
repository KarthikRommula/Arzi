"""History's API: a caller is named by an opaque id, never by their phone number."""

import asyncio
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from arzi.calls.models import CallRecord
from arzi.core.config import Settings
from arzi.web.app import create_app

PHONE = "+919876543210"
CALLER_ID = re.compile(r"u_[0-9a-f]{12}")


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("ARZI_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("ARZI_USE_DYNAMODB", raising=False)
    app = create_app(Settings(_env_file=None))
    started = datetime(2026, 12, 9, 8, 30, tzinfo=UTC)
    rec = CallRecord(
        call_id="c_3f9a1b2c4d5e",
        phone=PHONE,
        channel="web",
        started_at=started,
        updated_at=started,
        ended_at=started,
    )
    asyncio.run(app.state.services.store.close_call(rec))
    return TestClient(app)


def test_every_caller_has_an_opaque_id_that_stays_the_same(client: TestClient) -> None:
    first = client.get("/api/users").json()
    again = client.get("/api/users").json()
    assert CALLER_ID.fullmatch(first[0]["caller_id"])
    assert first[0]["caller_id"] == again[0]["caller_id"]
    assert "9876543210" not in first[0]["caller_id"]


def test_a_caller_is_opened_by_their_id(client: TestClient) -> None:
    caller_id = client.get("/api/users").json()[0]["caller_id"]
    body = client.get(f"/api/callers/{caller_id}/calls").json()
    assert body["phone"] == PHONE
    assert [c["call_id"] for c in body["calls"]] == ["c_3f9a1b2c4d5e"]


def test_an_unknown_caller_id_is_not_found(client: TestClient) -> None:
    assert client.get("/api/callers/u_000000000000/calls").status_code == 404


def test_a_call_names_its_caller_id(client: TestClient) -> None:
    caller_id = client.get("/api/users").json()[0]["caller_id"]
    assert client.get("/api/calls/c_3f9a1b2c4d5e").json()["caller_id"] == caller_id
