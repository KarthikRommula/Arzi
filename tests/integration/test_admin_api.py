"""The admin dashboard: its page, the password login, and the figures behind it."""

import asyncio
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from arzi.calls.analytics import INDIA
from arzi.calls.models import CallRecord
from arzi.core.config import Settings
from arzi.web.app import create_app

PASSWORD = "test-admin-password"


def client_for(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, password: str | None) -> TestClient:
    monkeypatch.setenv("ARZI_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("ARZI_USE_DYNAMODB", raising=False)
    if password is None:
        monkeypatch.delenv("ARZI_ADMIN_PASSWORD", raising=False)
    else:
        monkeypatch.setenv("ARZI_ADMIN_PASSWORD", password)
    app = create_app(Settings(_env_file=None))
    started = datetime(2025, 1, 6, 8, 30, tzinfo=UTC)  # long ago
    rec = CallRecord(phone="+919876543210", channel="web", started_at=started, updated_at=started)
    asyncio.run(app.state.services.store.close_call(rec.model_copy(update={"ended_at": started})))
    return TestClient(app)


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    return client_for(tmp_path, monkeypatch, PASSWORD)


def test_the_admin_page_is_served_and_not_cached(client: TestClient) -> None:
    r = client.get("/admin")
    assert r.status_code == 200
    assert 'id="admin"' in r.text
    assert r.headers["cache-control"] == "no-cache"


def test_figures_need_a_login(client: TestClient) -> None:
    assert client.get("/api/admin/analytics").status_code == 401
    assert client.get("/api/admin/session").json() == {"signed_in": False, "set_up": True}


def test_a_wrong_password_is_refused(client: TestClient) -> None:
    r = client.post("/api/admin/login", json={"password": "wrong"})
    assert r.status_code == 401
    assert client.get("/api/admin/analytics").status_code == 401


def test_the_right_password_opens_the_figures_until_sign_out(client: TestClient) -> None:
    r = client.post("/api/admin/login", json={"password": PASSWORD})
    assert r.status_code == 200
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert "path=/api/admin" in cookie
    body = client.get("/api/admin/analytics").json()
    assert body["analytics"]["calls"] == 1  # everything so far, however long ago
    assert body["since"] == "2025-01-06"  # counted from the first day anything cost money
    assert "period" not in body and "previous" not in body  # no period, no comparison
    assert body["helpline"] == "+918064274500"
    assert any(item["name"].startswith("Bulbul") for item in body["stack"])
    assert body["aws"] is None  # AWS costs are off unless ARZI_AWS_COSTS is set
    client.post("/api/admin/logout")
    assert client.get("/api/admin/analytics").status_code == 401


def test_a_forged_cookie_is_refused(client: TestClient) -> None:
    client.cookies.set("arzi_admin", "9999999999.deadbeef", path="/api/admin")
    assert client.get("/api/admin/analytics").status_code == 401


def test_without_a_password_set_the_admin_is_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = client_for(tmp_path, monkeypatch, None)
    assert client.get("/api/admin/session").json() == {"signed_in": False, "set_up": False}
    assert client.post("/api/admin/login", json={"password": ""}).status_code == 503
    assert client.get("/api/admin/analytics").status_code == 401


def test_repeated_wrong_passwords_are_slowed_down(client: TestClient) -> None:
    codes = [
        client.post("/api/admin/login", json={"password": f"guess-{i}"}).status_code
        for i in range(12)
    ]
    assert codes[-1] == 429
    assert client.post("/api/admin/login", json={"password": PASSWORD}).status_code == 429


@pytest.mark.parametrize("path", ["/admin/costs", "/admin/system"])
def test_every_admin_section_has_its_own_address(client: TestClient, path: str) -> None:
    r = client.get(path)
    assert r.status_code == 200
    assert 'id="admin"' in r.text


def test_the_figures_cover_every_call_so_far_and_take_no_period(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import timedelta

    client = client_for(tmp_path, monkeypatch, PASSWORD)
    store = client.app.state.services.store  # type: ignore[attr-defined]
    now = datetime.now(UTC)
    for started, phone in [
        (now - timedelta(days=2), "+919000000001"),
        (now - timedelta(days=100), "+919000000002"),
    ]:
        rec = CallRecord(phone=phone, channel="web", started_at=started, updated_at=started)
        asyncio.run(store.close_call(rec.model_copy(update={"ended_at": started})))
    client.post("/api/admin/login", json={"password": PASSWORD})
    everything = client.get("/api/admin/analytics").json()
    assert everything["analytics"]["calls"] == 3  # with the fixture's call from January 2025
    # a leftover ?days= from an old link changes nothing
    assert client.get("/api/admin/analytics?days=7").json()["analytics"]["calls"] == 3


def test_the_figures_carry_the_fees_and_the_api_use_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    today = datetime.now(INDIA).date().isoformat()  # both fees are charged today
    monkeypatch.setenv("ARZI_NUMBER_SINCE", today)
    monkeypatch.setenv("ARZI_DOMAIN_SINCE", today)
    client = client_for(tmp_path, monkeypatch, PASSWORD)
    services = client.app.state.services  # type: ignore[attr-defined]
    asyncio.run(services.count_usage("tts", 1500))
    asyncio.run(services.count_usage("transliterate", 500))

    client.post("/api/admin/login", json={"password": PASSWORD})
    body = client.get("/api/admin/analytics").json()
    extras = body["extras"]
    lines = {x["key"]: x for x in extras["lines"]}
    assert (lines["number"]["inr"], lines["number"]["charged"]) == ("59.00", [today])
    assert (lines["domain"]["inr"], lines["domain"]["charged"]) == ("109.19", [today])
    assert (lines["tts"]["count"], lines["tts"]["inr"]) == (1500, "3.00")
    assert (lines["transliterate"]["count"], lines["transliterate"]["inr"]) == (500, "1.00")
    assert extras["other"] == "109.19"
    assert body["sms"] is None  # no Fast2SMS key in tests
    assert extras["sarvam"] == "63.00"  # the rent, ₹3.00 of voice and ₹1.00 of Transliterate
    assert len(extras["by_day"]) == extras["days"]
