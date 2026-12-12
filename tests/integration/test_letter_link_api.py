"""A letter opened from its SMS link: a helpline letter by its complaint's number (``/UP-101``)
with the complaint's status, any other letter by its call's id; nothing for an id nobody has."""

import asyncio
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from arzi.calls.models import CallRecord
from arzi.calls.store import MemoryCallStore
from arzi.core.config import Settings
from arzi.web.app import create_app
from arzi.web.deps import Services

PHONE = "+919000000000"
AT = datetime(2026, 12, 12, 18, 25, tzinfo=UTC)
LETTER = {
    "language": "en",
    "to_lines": ["To,", "The Concerned Officer"],
    "date": "12 December 2026",
    "subject": "Subject: Complaint regarding non-payment of wages",
    "salutation": "Respected Sir/Madam,",
    "paragraphs": [{"id": "p1", "text": "I have not been paid for two months."}],
    "closing": ["Yours faithfully,", "Ramesh", "Phone: 9000000000"],
}


async def no_model(system: str, user: str, name: str, schema: dict) -> dict[str, Any]:
    return {}


class Site:
    def __init__(self, helpline: bool) -> None:
        settings = Settings(_env_file=None, ARZI_COMPANY_PORTAL=True)
        self.calls = MemoryCallStore()
        self.services = Services(settings, store=self.calls, ask=no_model)
        self.http = TestClient(create_app(settings, services=self.services))
        self.rec = CallRecord(
            phone=PHONE,
            channel="phone" if helpline else "web",
            company="sitara" if helpline else None,
            started_at=AT,
            updated_at=AT,
            ended_at=AT,
            issue="unpaid_wages",
            letter=LETTER,
        )
        asyncio.run(self.calls.add_call(self.rec))
        self.ref = self.rec.call_id
        if helpline and self.services.company is not None:
            self.ref = asyncio.run(self.services.company.register(self.rec)).complaint_id


@pytest.fixture
def site() -> Site:
    return Site(helpline=True)


def test_a_helpline_letter_opens_by_its_complaint_number_with_the_status(site: Site) -> None:
    assert site.ref.startswith("UP-")
    body = site.http.get(f"/api/letters/{site.ref}").json()
    assert body["letter"]["subject"] == LETTER["subject"]
    assert body["complaint"]["id"] == site.ref
    assert body["complaint"]["status"] == "Review"
    assert body["complaint"]["says"]


def test_the_letter_never_carries_the_whole_number(site: Site) -> None:
    assert "9000000000" not in site.http.get(f"/api/letters/{site.ref}").text


def test_a_helpline_letter_does_not_open_by_its_call_id(site: Site) -> None:
    assert site.http.get(f"/api/letters/{site.rec.call_id}").status_code == 404


def test_a_letter_without_a_complaint_opens_by_its_call_id() -> None:
    site = Site(helpline=False)
    body = site.http.get(f"/api/letters/{site.ref}").json()
    assert body["complaint"] is None
    assert body["letter"]["subject"] == LETTER["subject"]


@pytest.mark.parametrize("ref", ["UP-999", "XX-101", "c_000000000000", "index.html"])
def test_an_id_nobody_has_opens_nothing(site: Site, ref: str) -> None:
    assert site.http.get(f"/api/letters/{ref}").status_code == 404


@pytest.mark.parametrize("path", ["/UP-101", "/OT-7", "/c_3f9a1b2c4d5e"])
def test_the_link_is_the_letter_page(site: Site, path: str) -> None:
    page = site.http.get(path)
    assert page.status_code == 200
    assert "letter-link.js" in page.text
    assert page.headers["cache-control"] == "no-cache"


def test_the_site_files_still_open(site: Site) -> None:
    assert site.http.get("/tokens.css").status_code == 200
    assert site.http.get("/UP-abc").status_code == 404
