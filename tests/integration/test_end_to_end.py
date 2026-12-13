"""Whole calls, end to end, over HTTP: what Sarvam sends to the agent tools, what staff do in the
portal, and the calls Sandesh makes, with a made-up phone line and a scripted reviewer (so no
call is placed and no model is paid for).

Each test is one story a judge could try on the phone: a registered employee, a stranger, a
relative on the employee's phone, a website visitor.
"""

import asyncio
import re
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from arzi.calls.sarvam import Interaction
from arzi.calls.store import MemoryCallStore
from arzi.company.models import CallTask, Complaint
from arzi.core.config import Settings
from arzi.web.app import create_app
from arzi.web.deps import Services

MINE, MINE_DIALLED = "+919876543210", "09876543210"  # as kept, and as the phone line sends it
STRANGER = "09123456780"
COMPANY_PASSWORD, ADMIN_PASSWORD = "e2e-company", "e2e-admin"


class Line:
    """Sandesh's phone line: notes each call instead of placing it."""

    ready = True

    def __init__(self) -> None:
        self.calls: list[tuple[Complaint, CallTask]] = []

    async def dial(self, c: Complaint, task: CallTask) -> str:
        self.calls.append((c, task))
        return f"attempt-{len(self.calls)}"


class Dharma:
    """The reviewer, scripted: the supervisor's name is missing until the employee gives it."""

    def __init__(self) -> None:
        self.reviews = 0

    async def __call__(self, system: str, user: str, name: str, schema: dict) -> dict[str, Any]:
        if name == "answers":
            return {"A1": "Suresh Reddy"}
        self.reviews += 1
        answered = "ASKED LATER BY PHONE" in user
        details = dict(re.findall(r"^(D\d+): (.+)$", user, re.MULTILINE))
        form: dict[str, Any] = {"summary": "Salary not paid for four months."}
        for key in schema["properties"]:
            if key.startswith("D"):
                missing = "supervisor" in details.get(key, "").lower() and not answered
                form[key] = {"found": not missing, "question": "What is your supervisor's name?"}
            elif key != "summary":
                late = key == "L1"
                form[key] = {
                    "worker_said": "not paid for four months" if late else "",
                    "may_break": late,
                    "view": "Wages are four months late." if late else "",
                }
        return form


class Arzi:
    """The server, the portal signed in, and the scripted phone line and reviewer."""

    def __init__(self) -> None:
        settings = Settings(
            _env_file=None,
            ARZI_SARVAM_TOOL_IPS=["testclient"],  # TestClient's address stands in for Sarvam's
            ARZI_COMPANY_PASSWORD=COMPANY_PASSWORD,
            ARZI_ADMIN_PASSWORD=ADMIN_PASSWORD,
            SARVAM_APP_ID="suno",
            SARVAM_AGENTS_API_KEY="not-a-real-key",
        )
        self.line, self.dharma = Line(), Dharma()
        self.services = Services(
            settings, store=MemoryCallStore(), caller=self.line, ask=self.dharma
        )
        self.http = TestClient(create_app(settings, services=self.services))
        login = self.http.post("/api/company/login", json={"password": COMPANY_PASSWORD})
        assert login.status_code == 200

    # ----- the phone line (what Sarvam sends) -----

    def say(self, tool: str, caller: str = MINE_DIALLED, web: str = "", **body: Any) -> str:
        reply = self.http.post(
            f"/api/agent/{tool}", json={"caller_phone": web, "user_identifier": caller, **body}
        )
        assert reply.status_code == 200, (tool, reply.text)
        return str(reply.json()["say"])

    def starts(self, caller: str = MINE_DIALLED, web: str = "") -> str:
        """Sarvam's start tool, before anyone speaks: the name the number belongs to."""
        reply = self.http.post(
            "/api/agent/identify_caller", json={"caller_phone": web, "user_identifier": caller}
        )
        assert reply.status_code == 200
        return str(reply.json()["caller_name"])

    def hangs_up(self, caller: str = MINE) -> None:
        """Sarvam reports the helpline call as finished."""
        ended = Interaction(
            interaction_id=f"in-{caller}",
            user_contact=caller,
            channel_provider="vobiz",
            end_datetime=datetime.now(UTC),
            duration_in_seconds=180,
            usage_cost=Decimal("12.50"),
            language_name="Hindi",
            original_transcript=[{"role": "user", "text": "Salary nahi mili"}],
        )
        assert asyncio.run(self.services.calls.finish(ended))

    # ----- the company desk (what runs every few seconds) -----

    @property
    def desk(self) -> Any:
        assert self.services.company is not None
        return self.services.company

    def tick(self) -> None:
        asyncio.run(self.desk.review_due())
        asyncio.run(self.desk.dial_due())

    def sandesh_call_ends(self, agrees: str = "", said: str = "Suresh Reddy") -> None:
        _, task = self.line.calls[-1]
        ended = Interaction(
            interaction_id=f"out-{task.task_id}",
            agent_variables={
                "task_id": task.task_id,
                "call_result": "answered",
                "worker_agrees": agrees,
            },
            end_datetime=datetime.now(UTC),
            duration_in_seconds=60,
            original_transcript=[
                {"role": "agent", "text": "Hello"},
                {"role": "user", "text": said},
            ],
        )
        asyncio.run(self.desk.finish_calls([ended]))

    # ----- the portal -----

    def complaint(self, cid: str) -> dict[str, Any]:
        got = self.http.get(f"/api/company/complaints/{cid}")
        assert got.status_code == 200, got.text
        return got.json()

    def act(self, cid: str, path: str, **body: Any) -> Any:
        return self.http.post(f"/api/company/complaints/{cid}/{path}", json=body)

    def add_me(self, address: str = "Miyapur, Hyderabad") -> None:
        added = self.http.post(
            "/api/company/employees",
            json={
                "employee_id": "SC-1042",
                "name": "Karthik Rommula",
                "phone": "98765 43210",
                "role": "Site engineer",
                "site": "Kukatpally",
                "address": address,
                "joined": "2023-06-12",
            },
        )
        assert added.status_code == 200, added.text


@pytest.fixture
def arzi(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> Arzi:
    monkeypatch.setenv("ARZI_DATA_DIR", str(tmp_path))
    for name in ("ARZI_USE_DYNAMODB", "AWS_PROFILE", "ARZI_COMPANY_PORTAL"):
        monkeypatch.delenv(name, raising=False)
    return Arzi()


# ---------- a registered employee, from the first ring to the closed complaint ----------


def test_a_registered_employee_from_the_call_to_the_fix(arzi: Arzi) -> None:
    arzi.add_me()
    assert arzi.starts() == "Karthik Rommula"

    # The agent saves the problem first (as on the live call of 12 December): the reply asks
    # who is speaking, never for the name.
    said = arzi.say("record_facts", issue="unpaid_wages", period="4", story="Salary not paid.")
    assert "am I speaking with Karthik Rommula?" in said
    said = arzi.say("confirm_identity", is_them="true")
    assert said.startswith("Thank you, Karthik.") and "name" not in said.lower()
    said = arzi.say("record_facts", amount="54000")
    assert said.startswith("Let me check")  # name, ID, address, company: all known
    assert "fifty-four thousand" in said and "4 months" in said
    assert "Karthik" not in said and "Miyapur" not in said and "SC-1042" not in said
    assert "Call create_letter" in arzi.say("confirm_details", correct="true")
    assert arzi.say("create_letter") == (
        "Your letter is ready. I have sent the letter to your number via SMS. "
        "Your complaint number is U P 101."
    )
    assert "kept private" in arzi.say("set_privacy", share="false")
    letter = arzi.say("read_letter")
    for part in ("Karthik Rommula", "SC-1042", "Miyapur", "Sitara Constructions", "54,000"):
        assert part in letter
    assert "has been received" in arzi.say("check_status")
    arzi.hangs_up()

    # Dharma reads it: the supervisor's name is missing, so a call is drafted for staff.
    arzi.tick()
    c = arzi.complaint("UP-101")
    assert (c["status"], c["identity"], c["privacy"], c["verified_by"]) == (
        "approval",
        "verified",
        "private",
        "caller",
    )
    assert c["employee"]["address"] == "Miyapur, Hyderabad" and c["on_list"] is True
    assert [f["rule_id"] for f in c["review"]["findings"]] == ["L1"]
    assert "9876543210" not in str(c)  # masked everywhere, even in the letter
    (draft,) = [t for t in c["tasks"] if t["state"] == "draft"]
    assert draft["questions"] == ["What is your supervisor's name?"]

    # Staff approve; Sandesh asks; the answer comes back and Dharma is satisfied.
    approved = arzi.act("UP-101", f"calls/{draft['task_id']}/approve", questions=draft["questions"])
    assert approved.status_code == 200 and approved.json()["status"] == "calling"
    arzi.tick()
    (rung, task) = arzi.line.calls[-1]
    assert (rung.phone, task.kind) == (MINE, "ask")
    arzi.sandesh_call_ends(said="Suresh Reddy")
    arzi.tick()
    c = arzi.complaint("UP-101")
    assert c["status"] == "ready"
    assert c["tasks"][-1]["answers"] == [
        {"question": "What is your supervisor's name?", "answer": "Suresh Reddy"}
    ]

    # Staff fix it; it closes only on the employee's yes.
    fixed = arzi.act("UP-101", "resolve", message="Rs 54,000 was paid on 13 December")
    assert fixed.status_code == 200 and fixed.json()["status"] == "confirming"
    arzi.tick()
    assert arzi.line.calls[-1][1].kind == "confirm"
    arzi.sandesh_call_ends(agrees="yes", said="Haan, paise aa gaye")
    assert arzi.complaint("UP-101")["status"] == "closed"
    assert "is closed" in arzi.say("check_status")


def test_a_no_from_the_employee_reopens_it(arzi: Arzi) -> None:
    arzi.add_me()
    arzi.starts()
    arzi.say("record_facts", issue="unpaid_wages", period="4")
    arzi.say("confirm_identity", is_them="true")
    arzi.say("record_facts", amount="54000")
    arzi.say("confirm_details", correct="true")
    arzi.say("create_letter")
    arzi.hangs_up()
    arzi.tick()
    draft = next(t for t in arzi.complaint("UP-101")["tasks"] if t["state"] == "draft")
    arzi.act("UP-101", f"calls/{draft['task_id']}/reject")
    assert arzi.act("UP-101", "resolve", message="Paid on 13 December").status_code == 200
    arzi.tick()
    arzi.sandesh_call_ends(agrees="no", said="Nahi, abhi nahi aaye")
    assert arzi.complaint("UP-101")["status"] == "reopened"


# ---------- callers who are not on the list ----------


def test_a_stranger_is_helped_marked_unidentified_and_never_called(arzi: Arzi) -> None:
    arzi.add_me()
    assert arzi.starts(STRANGER) == ""
    said = arzi.say(
        "record_facts", caller=STRANGER, issue="unpaid_wages", period="2", amount="20000"
    )
    assert "speaking with" not in said and "name" in said.lower()
    said = arzi.say("record_facts", caller=STRANGER, name="Suresh Babu")
    assert "employee id" not in said.lower() and "live" in said.lower()
    said = arzi.say("record_facts", caller=STRANGER, location="Miyapur")
    assert said.startswith("Let me check") and "Suresh Babu" in said
    arzi.say("confirm_details", caller=STRANGER, correct="true")
    assert "U P 101" in arzi.say("create_letter", caller=STRANGER)
    assert "name with your complaint" in arzi.say("set_privacy", caller=STRANGER, share="true")
    arzi.hangs_up("+919123456780")
    arzi.tick()
    c = arzi.complaint("UP-101")
    assert (c["identity"], c["privacy"], c["on_list"]) == ("unidentified", "shared", False)

    # Sandesh may not ring someone who is not on the list, whoever asks.
    draft = next(t for t in c["tasks"] if t["state"] == "draft")
    refused = arzi.act("UP-101", f"calls/{draft['task_id']}/approve", questions=["Which site?"])
    assert refused.status_code == 409 and "employee list" in refused.json()["detail"]
    assert arzi.line.calls == []

    # Staff check who it is and add them: now the call can go.
    added = arzi.act("UP-101", "employee", employee_id="SC-2001", name="Suresh Babu", role="Helper")
    assert added.status_code == 200 and added.json()["identity"] == "verified"
    approved = arzi.act("UP-101", f"calls/{draft['task_id']}/approve", questions=["Which site?"])
    assert approved.status_code == 200
    arzi.tick()
    assert arzi.line.calls[-1][0].phone == "+919123456780"


def test_a_relative_on_the_employees_phone_is_asked_their_own_name(arzi: Arzi) -> None:
    arzi.add_me()
    arzi.starts()
    arzi.say("record_facts", issue="unpaid_wages", period="3", amount="30000")
    said = arzi.say("confirm_identity", is_them="false")
    assert said.startswith("No problem.") and "name" in said.lower()
    said = arzi.say("record_facts", name="Lakshmi Rommula")
    assert "employee id" not in said.lower()
    arzi.say("record_facts", location="Miyapur")
    arzi.say("confirm_details", correct="true")
    arzi.say("create_letter")
    arzi.hangs_up()
    arzi.tick()
    c = arzi.complaint("UP-101")
    assert (c["name"], c["identity"], c["employee"]) == ("Lakshmi Rommula", "unidentified", None)


def test_an_employee_with_no_address_on_the_list_is_asked_where_they_live(arzi: Arzi) -> None:
    arzi.add_me(address="")
    arzi.starts()
    arzi.say("record_facts", issue="unpaid_wages", period="4", amount="54000")
    said = arzi.say("confirm_identity", is_them="true")
    assert "live" in said.lower() and "name" not in said.lower()


def test_a_call_that_ends_before_the_privacy_question_stays_private(arzi: Arzi) -> None:
    arzi.add_me()
    arzi.starts()
    arzi.say("record_facts", issue="unpaid_wages", period="4")
    arzi.say("confirm_identity", is_them="true")
    arzi.say("record_facts", amount="54000")
    arzi.say("confirm_details", correct="true")
    arzi.say("create_letter")
    arzi.hangs_up()  # hung up at the privacy question
    assert arzi.complaint("UP-101")["privacy"] == "private"


def test_a_correction_at_the_read_back_is_read_back_again(arzi: Arzi) -> None:
    arzi.add_me()
    arzi.starts()
    arzi.say("record_facts", issue="unpaid_wages", period="4")
    arzi.say("confirm_identity", is_them="true")
    arzi.say("record_facts", amount="45000")
    said = arzi.say("confirm_details", correct="false", wrong_fields="amount")
    assert "how much" in said.lower() or "amount" in said.lower()
    said = arzi.say("record_facts", amount="54000")
    assert said.startswith("Let me check") and "fifty-four thousand" in said


def test_the_letter_can_be_changed_by_voice_after_it_is_written(arzi: Arzi) -> None:
    arzi.add_me()
    arzi.starts()
    arzi.say("record_facts", issue="unpaid_wages", period="4")
    arzi.say("confirm_identity", is_them="true")
    arzi.say("record_facts", amount="54000")
    arzi.say("confirm_details", correct="true")
    arzi.say("create_letter")
    assert "changed" in arzi.say("edit_letter", kind="set_field", field="amount", value="60000")
    assert "60,000" in arzi.say("read_letter")


# ---------- the website, and what stays shut ----------


def test_a_website_call_works_like_the_phone_line(arzi: Arzi) -> None:
    arzi.add_me()
    assert arzi.http.post("/api/web/start", json={"phone": "9876543210"}).status_code == 200
    # The typed number is looked up on the employee list, as the phone line's own number is.
    assert arzi.starts(web=MINE_DIALLED) == "Karthik Rommula"
    said = arzi.say(
        "record_facts", web=MINE_DIALLED, issue="unpaid_wages", period="4", amount="54000"
    )
    assert "speaking with Karthik Rommula" in said
    arzi.say("confirm_identity", web=MINE_DIALLED, is_them="true")
    arzi.say("confirm_details", web=MINE_DIALLED, correct="true")
    said = arzi.say("create_letter", web=MINE_DIALLED)
    assert "complaint number is U P 101" in said and "SMS" in said
    (c,) = arzi.http.get("/api/company/complaints").json()["complaints"]
    assert c["complaint_id"] == "UP-101"


def test_the_portals_tell_a_stranger_nothing(arzi: Arzi) -> None:
    stranger = TestClient(arzi.http.app)
    for path in ("complaints", "employees", "rules"):
        assert stranger.get(f"/api/company/{path}").status_code == 401
    assert stranger.get("/api/admin/analytics").status_code == 401
    assert stranger.post("/api/company/calls/webhook", json={}).status_code == 200
    assert stranger.post("/api/admin/login", json={"password": COMPANY_PASSWORD}).status_code == 401


def test_only_sarvam_may_use_the_agent_tools(arzi: Arzi) -> None:
    settings = arzi.services.settings.model_copy(update={"sarvam_tool_ips": ["4.213.167.70"]})
    other = TestClient(create_app(settings, services=Services(settings, store=MemoryCallStore())))
    refused = other.post("/api/agent/record_facts", json={"user_identifier": MINE_DIALLED})
    assert refused.status_code == 401


def test_an_underpaid_employee_gets_a_total_arzi_worked_out(arzi: Arzi) -> None:
    # The call reviewed on 13 December: agreed ₹1,00,000, paid ₹50,000, six months. The model
    # once said "fifty thousand" in total; now it only passes on what was said.
    arzi.add_me()
    arzi.starts()
    said = arzi.say("record_facts", issue="underpaid", story="Paid less than agreed.")
    assert "am I speaking with Karthik Rommula?" in said
    said = arzi.say("confirm_identity", is_them="true")
    assert said.endswith("What monthly salary did the company agree to pay you?")
    said = arzi.say("record_facts", agreed_salary="100000")
    assert said == "And how much do they actually pay you each month?"
    said = arzi.say("record_facts", paid_salary="50000", amount="50000")  # its own sum: ignored
    said = arzi.say("record_facts", period="6")
    assert said.startswith("Let me check")
    assert "agreed to pay you one lakh rupees" in said
    assert "pays you fifty thousand rupees" in said
    assert "three lakh rupees (₹3,00,000) less in total" in said
    # the helpline's company is on record: named first, so the agent never asks for it
    assert said.startswith("Let me check I have this right. You worked for Sitara Constructions")
    arzi.say("confirm_details", correct="true")
    assert "L P 101" in arzi.say("create_letter")  # LP: low pay
    letter = arzi.say("read_letter")
    assert "agreed to pay me ₹1,00,000 a month but has paid me only ₹50,000 a month" in letter
    assert "The total amount due to me is ₹3,00,000." in letter
    arzi.say("set_privacy", share="true")
    arzi.hangs_up()
    c = arzi.complaint("LP-101")
    assert c["amount"] == 300000
    assert c["facts"]["agreed_salary"] == "100000" and c["facts"]["paid_salary"] == "50000"


def test_a_name_given_for_an_old_complaint_is_not_asked_again(arzi: Arzi) -> None:
    # A live call on 13 December: the agent asked for a name to check an old complaint, then
    # asked "Am I speaking with ...?" when the caller told a new problem.
    arzi.add_me()
    arzi.starts()
    arzi.say("check_status", name="Karthik")
    said = arzi.say("record_facts", issue="unpaid_wages", story="Salary not paid.")
    assert "am I speaking with" not in said


def test_another_name_for_an_old_complaint_still_asks_who_is_speaking(arzi: Arzi) -> None:
    arzi.add_me()
    arzi.starts()
    arzi.say("check_status", name="Lakshmi")
    said = arzi.say("record_facts", issue="unpaid_wages", story="Salary not paid.")
    assert "am I speaking with Karthik Rommula?" in said
