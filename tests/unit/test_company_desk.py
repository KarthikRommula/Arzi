"""A complaint's whole life on the company's desk: only the employee's yes ends one."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from arzi.calls.models import CallRecord
from arzi.calls.sarvam import Interaction
from arzi.calls.store import MemoryCallStore
from arzi.company.desk import CompanyDesk, NoSuchComplaintError, NotAllowedError
from arzi.company.employees import EmployeeIn
from arzi.company.models import CallTask, Complaint
from arzi.company.store import MemoryComplaintStore
from arzi.core.config import Settings
from arzi.core.exceptions import ProviderError
from arzi.domain.intake import FieldValue, IntakeState

PHONE, OTHER_PHONE = "+919000000000", "+919000000001"
START = datetime(2026, 12, 10, 10, tzinfo=UTC)


class Phone:
    """The phone line: notes each call instead of placing it."""

    def __init__(self) -> None:
        self.ready = True
        self.refuses = False
        self.calls: list[CallTask] = []

    async def dial(self, c: Complaint, task: CallTask) -> str:
        if self.refuses:
            raise ProviderError("refused")
        self.calls.append(task)
        return f"attempt-{len(self.calls)}"


class Desk:
    """A desk with one complaint on it, and the clock and phone it uses."""

    def __init__(self, missing: bool = False) -> None:
        self.now = START
        self.missing = missing
        self.model_fails = False
        self.phone = Phone()
        self.calls = MemoryCallStore()
        self.desk = CompanyDesk(
            Settings(_env_file=None),
            MemoryComplaintStore(),
            self.calls,
            self.phone,
            self._model,
            lambda: self.now,
        )
        self.id = ""

    async def _model(self, system: str, user: str, name: str, schema: dict) -> dict[str, Any]:
        if self.model_fails:
            raise ProviderError("down")
        if name == "answers":
            return {"A1": "Suresh"}
        form: dict[str, Any] = {"summary": "Not paid."}
        for key in schema["properties"]:
            if key.startswith("D"):
                form[key] = {"found": not self.missing, "question": f"Question {key}?"}
            elif key != "summary":
                form[key] = {"worker_said": "", "may_break": False, "view": ""}
        return form

    async def complain(self, phone: str = PHONE, name: str = "Ramesh Kumar") -> str:
        rec = CallRecord(
            phone=phone,
            channel="phone",
            started_at=self.now,
            updated_at=self.now,
            ended_at=self.now,
            issue="unpaid_wages",
            state=IntakeState(fields={"name": FieldValue(value=name, status="confirmed")}),
        )
        await self.calls.add_call(rec)
        if await self.desk.employee_for(phone) is None:  # Sandesh calls only the list
            await self.desk.add_employee(
                EmployeeIn(employee_id=f"E{phone[-4:]}", name=name, phone=phone)
            )
        self.id = (await self.desk.register(rec)).complaint_id
        return self.id

    async def get(self) -> Complaint:
        return await self.desk.complaint(self.id)

    async def ring(self) -> CallTask:
        await self.desk.dial_due()
        return self.phone.calls[-1]

    async def hang_up(
        self, agrees: str = "", result: str = "answered", user_spoke: bool = True
    ) -> Complaint:
        """The call just placed has ended."""
        said = [{"role": "agent", "text": "Hello"}]
        if user_spoke:
            said.append({"role": "user", "text": "Yes"})
        task = self.phone.calls[-1]
        ended = Interaction(
            interaction_id="x",
            agent_variables={
                "task_id": task.task_id,
                "call_result": result,
                "worker_agrees": agrees,
            },
            end_datetime=self.now,
            duration_in_seconds=41,
            original_transcript=said,
        )
        await self.desk.finish_calls([ended])
        return await self.get()


async def a_desk(missing: bool = False) -> Desk:
    """One complaint, already reviewed."""
    d = Desk(missing)
    await d.complain()
    await d.desk.review_due()
    return d


# ---------- registered and reviewed ----------


async def test_a_letter_becomes_a_complaint_with_its_kind_in_the_number() -> None:
    d = Desk()
    assert await d.complain() == "UP-101"
    assert await d.complain() == "UP-102"
    c = await d.get()
    assert (c.status, c.name, c.spoken_id) == ("new", "Ramesh Kumar", "U P 102")


async def test_nothing_missing_goes_straight_to_staff() -> None:
    d = await a_desk()
    c = await d.get()
    assert c.status == "ready"
    assert c.draft_task is None


async def test_a_missing_detail_drafts_a_call_but_rings_nobody() -> None:
    d = await a_desk(missing=True)
    c = await d.get()
    assert c.status == "approval"
    assert c.draft_task is not None and c.draft_task.questions
    await d.desk.dial_due()
    assert d.phone.calls == []


async def test_a_complaint_is_not_reviewed_while_its_caller_is_still_talking() -> None:
    d = Desk()
    await d.complain()
    rec = await d.desk.call_of(await d.get())
    assert rec is not None
    rec.ended_at = None
    await d.calls.save_call(rec)
    assert await d.desk.review_due() == 0
    d.now += timedelta(minutes=31)  # the end of the call was never reported
    assert await d.desk.review_due() == 1


async def test_a_review_that_keeps_failing_is_handed_to_staff() -> None:
    d = Desk()
    await d.complain()
    d.model_fails = True
    for _ in range(2):
        await d.desk.review_due()
        assert (await d.get()).status == "new"
    await d.desk.review_due()
    c = await d.get()
    assert c.status == "ready"
    assert c.review is not None and c.review.failed


# ---------- calls need staff ----------


async def test_an_approved_call_waits_for_its_time_and_rings_once() -> None:
    d = await a_desk(missing=True)
    task = (await d.get()).draft_task
    assert task is not None
    await d.desk.approve(
        d.id, task.task_id, ["Who is your supervisor?"], START + timedelta(hours=2)
    )
    await d.desk.dial_due()
    assert (await d.get()).status == "calling" and d.phone.calls == []
    d.now += timedelta(hours=2, minutes=1)
    await d.desk.dial_due()
    await d.desk.dial_due()
    assert [t.questions for t in d.phone.calls] == [["Who is your supervisor?"]]
    with pytest.raises(NotAllowedError):
        await d.desk.reject(d.id, task.task_id)  # it is ringing: too late


async def test_answers_are_kept_and_the_complaint_is_read_again() -> None:
    d = await a_desk(missing=True)
    task = (await d.get()).draft_task
    assert task is not None
    await d.desk.approve(d.id, task.task_id, ["Who is your supervisor?"], None)
    await d.ring()
    c = await d.hang_up()
    assert [a.answer for a in c.tasks[0].answers] == ["Suresh"]
    assert c.status == "ready" and c.needs_review


async def test_staff_can_skip_the_drafted_call() -> None:
    d = await a_desk(missing=True)
    task = (await d.get()).draft_task
    assert task is not None
    assert (await d.desk.reject(d.id, task.task_id)).status == "ready"


async def test_after_two_calls_for_details_no_third_is_suggested() -> None:
    d = await a_desk(missing=True)
    for _ in range(2):
        task = (await d.get()).draft_task
        assert task is not None
        await d.desk.approve(d.id, task.task_id, task.questions, None)
        await d.ring()
        await d.hang_up()
        await d.desk.review_due()
    assert (await d.get()).status == "ready"


@pytest.mark.parametrize(
    "question", ["What is your bank account number?", "Tell me the OTP", "Your Aadhaar number?"]
)
async def test_a_call_never_asks_for_private_details(question: str) -> None:
    d = await a_desk()
    with pytest.raises(NotAllowedError):
        await d.desk.ask_worker(d.id, [question], None)
    with pytest.raises(NotAllowedError):
        await d.desk.resolve(d.id, question, None)


@pytest.mark.parametrize(
    "when", [START - timedelta(hours=1), START + timedelta(days=31), datetime(2026, 12, 11)]
)
async def test_a_call_needs_a_sensible_time(when: datetime) -> None:
    d = await a_desk()
    with pytest.raises(NotAllowedError):
        await d.desk.resolve(d.id, "Paid.", when)


async def test_no_call_is_booked_when_calling_is_not_set_up() -> None:
    d = await a_desk()
    d.phone.ready = False
    with pytest.raises(NotAllowedError):
        await d.desk.resolve(d.id, "Paid.", None)


async def test_only_one_call_is_booked_at_a_time() -> None:
    d = await a_desk()
    await d.desk.resolve(d.id, "Paid.", None)
    with pytest.raises(NotAllowedError):
        await d.desk.ask_worker(d.id, ["Which site?"], None)


# ---------- only the employee's yes ends it ----------


@pytest.mark.parametrize(
    ("agrees", "status"),
    [("yes", "closed"), ("no", "reopened"), ("unclear", "ready"), ("", "ready"), ("YES!", "ready")],
)
async def test_fixed_is_done_only_when_the_employee_says_so(agrees: str, status: str) -> None:
    d = await a_desk()
    await d.desk.resolve(d.id, "Your wages were paid.", None)
    assert (await d.get()).status == "confirming"
    await d.ring()
    assert (await d.hang_up(agrees)).status == status


@pytest.mark.parametrize(
    ("agrees", "status"), [("yes", "not_valid"), ("no", "reopened"), ("unclear", "ready")]
)
async def test_not_valid_needs_the_employee_to_agree(agrees: str, status: str) -> None:
    d = await a_desk()
    await d.desk.decline(d.id, "The contract had ended.", None)
    await d.ring()
    c = await d.hang_up(agrees)
    assert c.status == status
    assert c.closed_reason == ("The contract had ended." if status == "not_valid" else "")


@pytest.mark.parametrize("result", ["wrong_person", "voicemail"])
async def test_a_yes_from_someone_else_closes_nothing(result: str) -> None:
    d = await a_desk()
    await d.desk.resolve(d.id, "Paid.", None)
    await d.ring()
    c = await d.hang_up("yes", result=result)
    assert (c.status, c.unreached) == ("ready", "no_answer")


async def test_a_silent_call_closes_nothing() -> None:
    d = await a_desk()
    await d.desk.resolve(d.id, "Paid.", None)
    await d.ring()
    assert (await d.hang_up("yes", user_spoke=False)).status == "ready"


async def test_a_call_never_heard_of_is_not_picked_up() -> None:
    d = await a_desk()
    await d.desk.resolve(d.id, "Paid.", None)
    await d.ring()
    await d.desk.finish_calls([])
    assert (await d.get()).status == "confirming"
    d.now += timedelta(minutes=21)
    await d.desk.finish_calls([])
    c = await d.get()
    assert (c.status, c.unreached, c.missed) == ("ready", "no_answer", 1)


async def test_missed_calls_are_counted_until_one_is_answered() -> None:
    d = await a_desk()
    await d.desk.resolve(d.id, "Paid.", None)
    for missed in (1, 2, 3):
        task = await d.ring()
        await d.desk.not_reached(101, task.task_id, task.token, "no_answer")
        assert (await d.get()).missed == missed
        await d.desk.call_again(d.id, task.task_id, None)
    await d.ring()
    assert (await d.hang_up("no")).missed == 0


async def test_a_call_that_cannot_be_placed_comes_back_to_staff() -> None:
    d = await a_desk()
    d.phone.refuses = True
    await d.desk.resolve(d.id, "Paid.", None)
    await d.desk.dial_due()
    c = await d.get()
    assert (c.status, c.unreached) == ("ready", "failed")


async def test_the_end_of_a_call_waits_for_sarvam_to_sum_it_up() -> None:
    d = await a_desk()
    await d.desk.resolve(d.id, "Paid.", None)
    await d.ring()
    assert (await d.hang_up("", result="")).status == "confirming"
    ended = d.now
    d.now += timedelta(minutes=3)
    task = d.phone.calls[-1]
    late = Interaction(
        interaction_id="x",
        agent_variables={"task_id": task.task_id},
        end_datetime=ended,
        original_transcript=[{"role": "user", "text": "yes"}],
    )
    await d.desk.finish_calls([late])  # it never did: nobody's yes is guessed
    assert (await d.get()).status == "ready"


async def test_a_reopened_complaint_can_be_fixed_again() -> None:
    d = await a_desk()
    await d.desk.resolve(d.id, "Paid.", None)
    await d.ring()
    await d.hang_up("no")
    await d.desk.resolve(d.id, "Paid the rest.", None)
    await d.ring()
    assert (await d.hang_up("yes")).status == "closed"


async def test_a_finished_complaint_is_left_alone() -> None:
    d = await a_desk()
    await d.desk.resolve(d.id, "Paid.", None)
    await d.ring()
    await d.hang_up("yes")
    with pytest.raises(NotAllowedError):
        await d.desk.ask_worker(d.id, ["Which site?"], None)
    with pytest.raises(NotAllowedError):
        await d.desk.decline(d.id, "No.", None)


# ---------- the phone platform's word ----------


@pytest.mark.parametrize("token", ["forged", ""])
async def test_a_forged_missed_call_is_ignored(token: str) -> None:
    d = await a_desk()
    await d.desk.resolve(d.id, "Paid.", None)
    task = await d.ring()
    await d.desk.not_reached(101, task.task_id, token, "no_answer")
    assert (await d.get()).status == "confirming"


@pytest.mark.parametrize(
    ("status", "unreached"),
    [("no_answer", "no_answer"), ("busy", "no_answer"), ("failed", "failed"), ("connected", "")],
)
async def test_what_the_phone_platform_reports(status: str, unreached: str) -> None:
    d = await a_desk()
    await d.desk.resolve(d.id, "Paid.", None)
    task = await d.ring()
    await d.desk.not_reached(101, task.task_id, task.token, status)
    assert (await d.get()).unreached == unreached


# ---------- "what happened to my complaint?" ----------


async def test_the_employees_own_phone_needs_no_number() -> None:
    d = await a_desk()
    said = await d.desk.worker_status(PHONE, "", "")
    assert "U P 101" in said and "unpaid wages" in said


@pytest.mark.parametrize("number", ["101", "UP-101", "U P 101", "up 101"])
async def test_the_number_is_understood_however_it_is_said(number: str) -> None:
    d = await a_desk()
    assert "U P 101" in await d.desk.worker_status(PHONE, number, "")


async def test_several_complaints_ask_which_one() -> None:
    d = await a_desk()
    await d.complain()
    said = await d.desk.worker_status(PHONE, "", "")
    assert "2 complaints" in said and "U P 101" in said and "U P 102" in said


async def test_the_status_said_follows_the_complaint() -> None:
    d = await a_desk()
    await d.desk.resolve(d.id, "Paid.", None)
    assert "will get a call" in await d.desk.worker_status(PHONE, "", "")
    await d.ring()
    await d.hang_up("yes")
    assert "is closed" in await d.desk.worker_status(PHONE, "", "")


async def test_the_reason_it_is_not_valid_is_told_to_the_employee() -> None:
    d = await a_desk()
    await d.desk.decline(d.id, "The contract had ended.", None)
    await d.ring()
    await d.hang_up("yes")
    assert "The contract had ended." in await d.desk.worker_status(PHONE, "", "")


@pytest.mark.parametrize("phone", [OTHER_PHONE, None])
async def test_another_phone_must_give_the_number_and_the_name(phone: str | None) -> None:
    d = await a_desk()
    for number, name in (("", ""), ("", "Ramesh Kumar"), ("101", ""), ("101", "Someone Else")):
        said = await d.desk.worker_status(phone, number, name)
        assert "checked by the company" not in said
        assert "wages" not in said
        assert "Ramesh" not in said
    assert "checked by the company" in await d.desk.worker_status(phone, "101", "Ramesh Kumar")


async def test_another_phone_hears_the_status_and_nothing_else() -> None:
    d = await a_desk()
    await d.desk.decline(d.id, "The contract had ended.", None)
    await d.ring()
    await d.hang_up("yes")
    said = await d.desk.worker_status(OTHER_PHONE, "101", "Ramesh Kumar")
    assert "is closed" in said
    assert "wages" not in said and "contract" not in said


async def test_an_unknown_number_or_phone_says_so() -> None:
    d = await a_desk()
    assert "could not find that complaint number" in await d.desk.worker_status(PHONE, "999", "")
    assert "could not find a complaint" in await d.desk.worker_status(OTHER_PHONE, "", "")


@pytest.mark.parametrize("complaint_id", ["UP-999", "FN-101", "101", "", "UP-x"])
async def test_a_wrong_complaint_id_is_not_found(complaint_id: str) -> None:
    d = await a_desk()
    with pytest.raises(NoSuchComplaintError):
        await d.desk.complaint(complaint_id)
