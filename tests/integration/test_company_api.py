"""The company portal over HTTP: what staff see, what they can do, and what stays hidden."""

import asyncio
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from arzi.calls.models import CallRecord, TranscriptLine
from arzi.calls.store import MemoryCallStore
from arzi.company.employees import EmployeeIn
from arzi.company.models import CallTask, Complaint
from arzi.core.config import Settings
from arzi.domain.intake import FieldValue, IntakeState
from arzi.web.app import create_app
from arzi.web.deps import Services

PHONE = "+919000000000"
PASSWORD = "test-company-pass"
AT = datetime(2026, 12, 10, 8, 30, tzinfo=UTC)


class Phone:
    ready = True

    def __init__(self) -> None:
        self.calls: list[CallTask] = []

    async def dial(self, c: Complaint, task: CallTask) -> str:
        self.calls.append(task)
        return "a"


async def model(system: str, user: str, name: str, schema: dict) -> dict[str, Any]:
    details = [k for k in schema["properties"] if k.startswith("D")]
    return {
        "summary": "Not paid.",
        **{k: {"found": k != "D1", "question": "Which site?"} for k in details},
    }


class Portal:
    def __init__(self, on: bool = True, listed: bool = True) -> None:
        self.phone = Phone()
        settings = Settings(_env_file=None, ARZI_COMPANY_PORTAL=on, ARZI_COMPANY_PASSWORD=PASSWORD)
        calls = MemoryCallStore()
        self.services = Services(settings, store=calls, caller=self.phone, ask=model)
        self.http = TestClient(create_app(settings, services=self.services))
        self.rec = CallRecord(
            phone=PHONE,
            channel="phone",
            company="sitara",
            started_at=AT,
            updated_at=AT,
            ended_at=AT,
            issue="unpaid_wages",
            state=IntakeState(fields={"name": FieldValue(value="Ramesh", status="confirmed")}),
            letter={"subject": "Unpaid wages", "closing": ["Ramesh", "Phone: 9000000000"]},
            transcript=[TranscriptLine(role="user", text="I am on 90000 00000", text_en=None)],
        )
        asyncio.run(calls.add_call(self.rec))
        if self.services.company is not None:
            asyncio.run(self.services.company.register(self.rec))
            if listed:  # Sandesh calls only numbers on the employee list
                asyncio.run(
                    self.services.company.add_employee(
                        EmployeeIn(employee_id="SC-1", name="Ramesh", phone=PHONE)
                    )
                )
        assert self.http.post("/api/company/login", json={"password": PASSWORD}).status_code == 200

    def review(self) -> Portal:
        assert self.services.company is not None
        asyncio.run(self.services.company.review_due())
        return self

    def dial(self) -> CallTask:
        assert self.services.company is not None
        asyncio.run(self.services.company.dial_due())
        return self.phone.calls[-1]

    def detail(self) -> dict[str, Any]:
        return self.http.get("/api/company/complaints/UP-101").json()

    def post(self, path: str, **body: Any) -> Any:
        return self.http.post(f"/api/company/complaints/UP-101/{path}", json=body)


@pytest.fixture
def portal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Portal:
    monkeypatch.setenv("ARZI_DATA_DIR", str(tmp_path))
    for name in ("ARZI_USE_DYNAMODB", "ARZI_COMPANY_PORTAL"):
        monkeypatch.delenv(name, raising=False)
    return Portal()


# ---------- opening it ----------


def test_the_portal_opens_with_its_password(portal: Portal) -> None:
    assert portal.http.get("/api/company/about").json() == {"company": "Sitara Constructions"}
    assert portal.http.get("/api/company/complaints").status_code == 200


def test_nothing_is_shown_without_signing_in(portal: Portal) -> None:
    stranger = TestClient(portal.http.app)
    for path in ("complaints", "complaints/UP-101", "employees", "rules"):
        assert stranger.get(f"/api/company/{path}").status_code == 401
    assert stranger.post("/api/company/employees", json={}).status_code == 401
    assert stranger.get("/api/company/about").status_code == 200  # the name on the card
    assert stranger.post("/api/company/calls/webhook", json={}).status_code == 200
    assert stranger.get("/api/company/session").json() == {"signed_in": False, "set_up": True}


def test_a_wrong_password_opens_nothing(portal: Portal) -> None:
    stranger = TestClient(portal.http.app)
    assert stranger.post("/api/company/login", json={"password": "guess"}).status_code == 401
    assert stranger.get("/api/company/complaints").status_code == 401


def test_the_admin_password_does_not_open_the_company_portal(portal: Portal) -> None:
    other = Settings(_env_file=None, ARZI_ADMIN_PASSWORD=PASSWORD)
    app = TestClient(create_app(other, services=Services(other, store=MemoryCallStore())))
    assert app.post("/api/admin/login", json={"password": PASSWORD}).status_code == 200
    assert app.get("/api/company/complaints").status_code in (401, 503)


def test_signing_out_closes_it(portal: Portal) -> None:
    portal.http.post("/api/company/logout")
    assert portal.http.get("/api/company/complaints").status_code == 401


def test_calls_go_only_to_the_employee_list(portal: Portal) -> None:
    off = Portal(listed=False).review()
    task = off.detail()["tasks"][0]["task_id"]
    said = off.post(f"calls/{task}/approve", questions=["Which site?"])
    assert said.status_code == 409 and "employee list" in said.json()["detail"]
    assert off.detail()["on_list"] is False


def test_the_portal_can_be_switched_off(portal: Portal) -> None:
    off = Portal(on=False)
    for path in ("about", "complaints", "complaints/UP-101", "rules"):
        assert off.http.get(f"/api/company/{path}").status_code == 503
    assert off.http.post("/api/company/calls/webhook", json={}).status_code == 200


@pytest.mark.parametrize("path", ["/company", "/company/UP-101", "/company/settings"])
def test_the_page_opens_at_every_address(portal: Portal, path: str) -> None:
    page = portal.http.get(path)
    assert page.status_code == 200 and "text/html" in page.headers["content-type"]
    assert "Ramesh" not in page.text


# ---------- what staff see ----------


def test_phone_numbers_are_never_shown_whole(portal: Portal) -> None:
    portal.review()
    for path in ("complaints", "complaints/UP-101"):
        text = portal.http.get(f"/api/company/{path}").text
        assert "9000000000" not in text and "90000 00000" not in text
        assert "0000" in text


def test_a_number_someone_said_is_hidden_wherever_it_shows(portal: Portal) -> None:
    portal.review()
    desk = portal.services.company
    assert desk is not None

    async def mention() -> None:
        async with desk._editing("UP-101") as c:
            c.facts["problem"] = "call me on 987 654 3210"
            c.log(AT, "worker", "Said 98765-43210.")
            assert c.review is not None
            c.review.summary = "Reach them on +91 9876543210."
            c.tasks[0].questions = ["Is 98765 43210 right?"]
            c.tasks[0].summary = "Gave 9876543210."

    asyncio.run(mention())
    text = portal.http.get("/api/company/complaints/UP-101").text
    assert text.count("******3210") == 5
    assert "987 654" not in text and "98765" not in text


def test_the_calls_secret_token_is_never_sent_to_the_page(portal: Portal) -> None:
    portal.review()
    portal.post("calls/" + portal.detail()["tasks"][0]["task_id"] + "/reject")
    portal.post("resolve", message="Paid.")
    task = portal.dial()
    assert task.token not in portal.http.get("/api/company/complaints/UP-101").text


def test_an_unknown_complaint_is_not_found(portal: Portal) -> None:
    for path in ("complaints/UP-999", "complaints/FN-101", "complaints/nonsense"):
        assert portal.http.get(f"/api/company/{path}").status_code == 404


def test_opening_a_complaint_marks_it_read(portal: Portal) -> None:
    assert portal.detail()["unread"]
    assert portal.post("seen").status_code == 204
    assert not portal.detail()["unread"]


# ---------- what staff do ----------


def test_a_complaint_from_review_to_a_call(portal: Portal) -> None:
    portal.review()
    found = portal.detail()
    assert found["status"] == "approval"
    (draft,) = found["tasks"]
    assert draft["questions"] == ["Which site?"]
    done = portal.post(f"calls/{draft['task_id']}/approve", questions=["Which site, please?"])
    assert done.status_code == 200 and done.json()["status"] == "calling"
    assert portal.dial().questions == ["Which site, please?"]


def test_staff_cannot_set_a_status_or_close_one_themselves(portal: Portal) -> None:
    portal.review()
    for body in ({"status": "closed"}, {"message": "Paid.", "status": "closed"}):
        portal.post("resolve", **body)
        assert portal.detail()["status"] not in ("closed", "not_valid")
    for method in ("PUT", "PATCH", "DELETE"):
        answer = portal.http.request(method, "/api/company/complaints/UP-101")
        assert answer.status_code == 405


@pytest.mark.parametrize("action", ["resolve", "decline"])
def test_the_employee_must_be_told_why(portal: Portal, action: str) -> None:
    portal.review()
    portal.post("calls/" + portal.detail()["tasks"][0]["task_id"] + "/reject")
    assert portal.post(action).status_code == 409


def test_a_call_cannot_be_approved_twice(portal: Portal) -> None:
    portal.review()
    path = f"calls/{portal.detail()['tasks'][0]['task_id']}/approve"
    assert portal.post(path, questions=["Which site?"]).status_code == 200
    assert portal.post(path, questions=["Which site?"]).status_code == 409
    assert portal.post("calls/t_none/approve", questions=["x"]).status_code == 404


def test_rules_can_be_changed(portal: Portal) -> None:
    rules = portal.http.get("/api/company/rules").json()
    assert rules["laws"] and rules["rules"]["policies"]
    portal.http.put("/api/company/rules", json={"policies": ["Be kind."], "details": {}})
    assert portal.http.get("/api/company/rules").json()["rules"]["policies"] == ["Be kind."]
    too_many = {"policies": ["x"] * 31, "details": {}}
    assert portal.http.put("/api/company/rules", json=too_many).status_code == 422


# ---------- the phone platform ----------


def a_ringing_call(portal: Portal) -> CallTask:
    portal.review()
    portal.post("calls/" + portal.detail()["tasks"][0]["task_id"] + "/reject")
    portal.post("resolve", message="Paid.")
    return portal.dial()


@pytest.mark.parametrize("shape", ["instant", "campaign"])
def test_a_missed_call_comes_back_to_staff(portal: Portal, shape: str) -> None:
    task = a_ringing_call(portal)
    sent = {"complaint": 101, "task": task.task_id, "token": task.token}
    body: dict[str, Any] = {"status": "no_answer", "webhook_config": {"metadata": sent}}
    if shape == "campaign":
        body = {"connectivity_status": "no_answer", "metadata": sent}
    assert portal.http.post("/api/company/calls/webhook", json=body).status_code == 200
    found = portal.detail()
    assert (found["status"], found["unreached"], found["missed"]) == ("ready", "no_answer", 1)


@pytest.mark.parametrize(
    "sent",
    [
        {"token": "forged"},
        {"token": None},
        {"complaint": 999},
        {"complaint": "101"},
        {"task": "t_none"},
    ],
)
def test_a_forged_webhook_changes_nothing(portal: Portal, sent: dict[str, Any]) -> None:
    task = a_ringing_call(portal)
    real = {"complaint": 101, "task": task.task_id, "token": task.token}
    body = {"status": "no_answer", "webhook_config": {"metadata": {**real, **sent}}}
    portal.http.post("/api/company/calls/webhook", json=body)
    assert portal.detail()["status"] == "confirming"


@pytest.mark.parametrize("body", [{}, {"metadata": None}, {"status": None, "extra": [1]}])
def test_a_strange_webhook_is_harmless(portal: Portal, body: dict[str, Any]) -> None:
    assert portal.http.post("/api/company/calls/webhook", json=body).status_code == 200


# ---------- everyone else ----------


def test_a_complaints_letter_is_in_my_letters_and_history(portal: Portal) -> None:
    """A letter is the complaint, and the owner chose to show it like any other letter."""
    call_id = portal.rec.call_id
    (user,) = portal.http.get("/api/users").json()
    assert user["phone"].endswith(PHONE[-4:]) and PHONE not in str(user)
    assert [c["call_id"] for c in portal.http.get(f"/api/users/{PHONE}/calls").json()] == [call_id]
    assert portal.http.get(f"/api/users/{PHONE}/calls/{call_id}").status_code == 200
    detail = portal.http.get(f"/api/calls/{call_id}")
    assert detail.status_code == 200 and PHONE not in detail.text


def test_a_tool_is_answered_only_for_sarvam(portal: Portal) -> None:
    answer = portal.http.post("/api/agent/check_status", json={"user_identifier": PHONE})
    assert answer.status_code == 401


# ---------- the employee list ----------


def test_staff_build_the_list_and_numbers_stay_masked(portal: Portal) -> None:
    added = portal.http.post(
        "/api/company/employees",
        json={"employee_id": "sc-1", "name": "Asha", "phone": "9876543210", "role": "Mason"},
    )
    assert added.status_code == 200 and added.json()["employee_id"] == "SC-1"
    upload = portal.http.post(
        "/api/company/employees/upload",
        json={"csv": "employee_id,name,phone,joined\nSC-2,Ravi,9876543211,2024-01-05\nSC-3,,1,\n"},
    ).json()
    assert upload["kept"] == 1 and upload["problems"] == ["Row 3: Add the employee's name."]
    text = portal.http.get("/api/company/employees").text
    assert "Asha" in text and "Ravi" in text and "987654321" not in text
    assert portal.http.delete("/api/company/employees/SC-1").status_code == 204
    names = [e["name"] for e in portal.http.get("/api/company/employees").json()["employees"]]
    assert names == ["Ravi"]


def test_a_bad_employee_is_refused_with_the_reason(portal: Portal) -> None:
    said = portal.http.post("/api/company/employees", json={"employee_id": "SC-1", "name": "A"})
    assert said.status_code == 422 and said.json()["detail"] == "Add a 10-digit mobile number."


def test_staff_add_an_unidentified_caller_from_their_complaint(portal: Portal) -> None:
    portal = Portal(listed=False)
    assert portal.detail()["identity"] == "unidentified"
    linked = portal.post("employee", employee_id="SC-9", name="Ramesh", phone="9123456789").json()
    assert linked["identity"] == "verified" and linked["verified_by"] == "staff"
    assert linked["employee"]["employee_id"] == "SC-9"
    assert linked["employee"]["phone"].endswith("0000")  # the number they called from
    assert portal.post("employee", employee_id="SC-10", name="Ramesh").status_code == 409


def test_the_privacy_choice_is_shown(portal: Portal) -> None:
    (row,) = portal.http.get("/api/company/complaints").json()["complaints"]
    assert row["privacy"] == "private"  # never asked on this call: private


@pytest.mark.parametrize("path", ["/company/employees"])
def test_the_employee_page_opens(portal: Portal, path: str) -> None:
    assert portal.http.get(path).status_code == 200
