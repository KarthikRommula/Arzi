"""The company portal: its page, the complaints and what staff do with them.

Its API needs the company portal's password (``portal_auth``). Employees' phone numbers are
masked everywhere, also inside letters and conversations. The webhook
says only that a call to an employee ended, and is checked against that call's own token.
"""

from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from arzi.calls.models import TranscriptLine
from arzi.calls.phone import mask_numbers_in, mask_phone
from arzi.company.desk import CompanyDesk, NoSuchComplaintError, NotAllowedError
from arzi.company.employees import BadEmployeeError, EmployeeIn
from arzi.company.models import Answer, CallTask, Complaint, Employee, Event, Review
from arzi.company.rules import LAWS, Rules
from arzi.company.store import StaleComplaintError
from arzi.web.deps import Services, Svc

router = APIRouter()
PAGE = Path(__file__).parent / "static" / "company.html"


class AboutOut(BaseModel):
    company: str


class RowOut(BaseModel):
    """One complaint in the list."""

    complaint_id: str
    status: str
    unread: bool
    name: str
    issue: str | None
    amount: int | None
    phone: str
    closed_reason: str
    unreached: str
    missed: int
    identity: str | None  # verified, unidentified, or None for complaints made before the list
    privacy: str | None  # shared, private, or None when the caller was never asked
    created_at: datetime
    updated_at: datetime


class EmployeeOut(BaseModel):
    """One person on the list, with their number masked like every number in the portal."""

    employee_id: str
    name: str
    phone: str
    role: str
    site: str
    address: str
    joined: date | None


class EmployeesOut(BaseModel):
    employees: list[EmployeeOut]


class UploadIn(BaseModel):
    csv: str = Field(max_length=500_000)


class UploadOut(BaseModel):
    kept: int
    problems: list[str]
    employees: list[EmployeeOut]


class ListOut(BaseModel):
    company: str
    helpline: str
    complaints: list[RowOut]


class TaskOut(BaseModel):
    """A call to the worker, without the token that only the phone platform should know."""

    task_id: str
    kind: str
    state: str
    drafted_by: str
    questions: list[str]
    message: str
    due_at: datetime | None
    dialed_at: datetime | None
    ended_at: datetime | None
    seconds: int | None
    answers: list[Answer]
    confirmed: str | None
    summary: str
    transcript: list[TranscriptLine]


class DetailOut(RowOut):
    language: str | None
    employee: EmployeeOut | None  # who it is from, when it is linked to someone on the list
    verified_by: str | None
    facts: dict[str, str]
    can_call: bool
    on_list: bool  # Sandesh calls only numbers on the employee list
    review: Review | None
    tasks: list[TaskOut]
    timeline: list[Event]
    letter: Any
    transcript: list[TranscriptLine]
    seconds: int | None


class LawOut(BaseModel):
    rule_id: str
    text: str
    source: str


class RulesOut(BaseModel):
    rules: Rules
    laws: list[LawOut]


class CallIn(BaseModel):
    questions: list[str] = Field(default_factory=list, max_length=20)
    when: datetime | None = None  # none: now


class ResolveIn(BaseModel):
    message: str = Field(default="", max_length=2000)
    when: datetime | None = None


class AgainIn(BaseModel):
    when: datetime | None = None


class DeclineIn(BaseModel):
    reason: str = Field(default="", max_length=2000)
    when: datetime | None = None


class WebhookIn(BaseModel):
    """The little that is read from Sarvam's end-of-call message."""

    # Sarvam's two ways of saying how it went, and of handing back what was sent with the call.
    status: str | None = None
    connectivity_status: str | None = None
    webhook_config: dict[str, Any] | None = None
    metadata: dict[str, Any] | None = None

    @property
    def outcome(self) -> str:
        return self.connectivity_status or self.status or ""

    @property
    def sent(self) -> object:
        return self.metadata or (self.webhook_config or {}).get("metadata")


# ---------- the portal itself ----------


def _desk(s: Svc) -> CompanyDesk:
    if s.company is None:
        raise HTTPException(status_code=503, detail="The portal is switched off.")
    return s.company


Desk = Annotated[CompanyDesk, Depends(_desk)]


@router.get("/company", include_in_schema=False)
@router.get("/company/{section:path}", include_in_schema=False)
async def company_page(section: str = "") -> FileResponse:
    """Every portal address is the one page; its script reads the address."""
    return FileResponse(PAGE)


@router.get("/api/company/about")
async def about(desk: Desk) -> AboutOut:
    return AboutOut(company=desk.name)


# ---------- what staff see ----------


ROW_FIELDS = {
    "complaint_id",
    "status",
    "unread",
    "name",
    "issue",
    "amount",
    "closed_reason",
    "identity",
    "privacy",
    "created_at",
    "updated_at",
}


def _employee(e: Employee) -> EmployeeOut:
    return EmployeeOut(**e.model_dump(exclude={"phone", "added_at"}), phone=mask_phone(e.phone))


def _row(c: Complaint) -> dict[str, Any]:
    return {
        **c.model_dump(include=ROW_FIELDS),
        "phone": mask_phone(c.phone),
        "unreached": c.unreached,
        "missed": c.missed,
    }


def _lines(lines: list[TranscriptLine]) -> list[TranscriptLine]:
    return [
        line.model_copy(
            update={
                "text": mask_numbers_in(line.text),
                "text_en": mask_numbers_in(line.text_en) if line.text_en else None,
            }
        )
        for line in lines
    ]


def _task(t: CallTask) -> TaskOut:
    shown = t.model_dump(include=set(TaskOut.model_fields) - {"transcript"})
    for said in ("questions", "message", "answers", "summary"):
        shown[said] = _masked(shown[said])
    return TaskOut(**shown, transcript=_lines(t.transcript))


def _masked(value: Any) -> Any:
    if isinstance(value, str):
        return mask_numbers_in(value)
    if isinstance(value, list):
        return [_masked(v) for v in value]
    if isinstance(value, dict):
        return {k: _masked(v) for k, v in value.items()}
    return value


async def _detail(c: Complaint, desk: CompanyDesk) -> DetailOut:
    rec = await desk.call_of(c)
    linked = await desk.employee(c.employee_id) if c.employee_id else None
    return DetailOut(
        **_row(c),
        language=c.language,
        employee=_employee(linked) if linked else None,
        verified_by=c.verified_by,
        facts=_masked(c.facts),
        can_call=desk.can_call,
        on_list=linked is not None or await desk.on_list(c),
        review=Review(**_masked(c.review.model_dump())) if c.review else None,
        tasks=[_task(t) for t in c.tasks],
        timeline=[Event(**_masked(e.model_dump())) for e in c.timeline],
        letter=_masked(rec.letter) if rec else None,
        transcript=_lines(rec.transcript) if rec else [],
        seconds=rec.seconds if rec else None,
    )


@router.get("/api/company/complaints")
async def complaints(desk: Desk, s: Svc) -> ListOut:
    return ListOut(
        company=desk.name,
        helpline=s.settings.helpline,
        complaints=[RowOut(**_row(c)) for c in await desk.complaints()],
    )


@router.get("/api/company/complaints/{complaint_id}")
async def complaint(complaint_id: str, desk: Desk) -> DetailOut:
    with _Acting():
        return await _detail(await desk.complaint(complaint_id), desk)


# ---------- what staff do ----------


class _Acting:
    """Turns the desk's refusals into answers the page can show."""

    def __enter__(self) -> None:
        return None

    def __exit__(self, exc_type: object, exc: BaseException | None, tb: object) -> None:
        if isinstance(exc, NotAllowedError):
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if isinstance(exc, BadEmployeeError):
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if isinstance(exc, NoSuchComplaintError):
            raise HTTPException(status_code=404, detail="no such complaint") from exc
        if isinstance(exc, StaleComplaintError):
            raise HTTPException(
                status_code=409, detail="This complaint just changed. Look again and retry."
            ) from exc


def _wake(s: Services) -> None:
    if s.company_runner is not None:
        s.company_runner.poke()


@router.post("/api/company/complaints/{complaint_id}/seen", status_code=204)
async def seen(complaint_id: str, desk: Desk) -> None:
    with _Acting():
        await desk.seen(complaint_id)


@router.post("/api/company/complaints/{complaint_id}/decline")
async def decline(complaint_id: str, body: DeclineIn, desk: Desk, s: Svc) -> DetailOut:
    with _Acting():
        c = await desk.decline(complaint_id, body.reason, body.when)
    _wake(s)
    return await _detail(c, desk)


@router.post("/api/company/complaints/{complaint_id}/ask")
async def ask_worker(complaint_id: str, body: CallIn, desk: Desk, s: Svc) -> DetailOut:
    with _Acting():
        c = await desk.ask_worker(complaint_id, body.questions, body.when)
    _wake(s)
    return await _detail(c, desk)


@router.post("/api/company/complaints/{complaint_id}/resolve")
async def resolve(complaint_id: str, body: ResolveIn, desk: Desk, s: Svc) -> DetailOut:
    with _Acting():
        c = await desk.resolve(complaint_id, body.message, body.when)
    _wake(s)
    return await _detail(c, desk)


@router.post("/api/company/complaints/{complaint_id}/calls/{task_id}/approve")
async def approve(complaint_id: str, task_id: str, body: CallIn, desk: Desk, s: Svc) -> DetailOut:
    with _Acting():
        c = await desk.approve(complaint_id, task_id, body.questions, body.when)
    _wake(s)
    return await _detail(c, desk)


@router.post("/api/company/complaints/{complaint_id}/calls/{task_id}/reject")
async def reject(complaint_id: str, task_id: str, desk: Desk) -> DetailOut:
    with _Acting():
        return await _detail(await desk.reject(complaint_id, task_id), desk)


@router.post("/api/company/complaints/{complaint_id}/calls/{task_id}/again")
async def call_again(
    complaint_id: str, task_id: str, body: AgainIn, desk: Desk, s: Svc
) -> DetailOut:
    with _Acting():
        c = await desk.call_again(complaint_id, task_id, body.when)
    _wake(s)
    return await _detail(c, desk)


@router.post("/api/company/complaints/{complaint_id}/employee")
async def add_from_complaint(complaint_id: str, body: EmployeeIn, desk: Desk) -> DetailOut:
    """Staff checked an unidentified caller: add them to the list with the number they called
    from (never typed here), and link the complaint to them."""
    with _Acting():
        return await _detail(await desk.add_from_complaint(complaint_id, body), desk)


# ---------- the employee list ----------


async def _everyone(desk: CompanyDesk) -> list[EmployeeOut]:
    return [_employee(e) for e in await desk.employees()]


@router.get("/api/company/employees")
async def employees(desk: Desk) -> EmployeesOut:
    return EmployeesOut(employees=await _everyone(desk))


@router.post("/api/company/employees")
async def add_employee(body: EmployeeIn, desk: Desk) -> EmployeeOut:
    with _Acting():
        return _employee(await desk.add_employee(body))


@router.post("/api/company/employees/upload")
async def upload_employees(body: UploadIn, desk: Desk) -> UploadOut:
    with _Acting():
        kept, problems = await desk.add_employees(body.csv)
    return UploadOut(kept=kept, problems=problems[:50], employees=await _everyone(desk))


@router.delete("/api/company/employees/{employee_id}", status_code=204)
async def remove_employee(employee_id: str, desk: Desk) -> None:
    await desk.remove_employee(employee_id)


# ---------- the rules ----------


def _rules_out(rules: Rules) -> RulesOut:
    return RulesOut(rules=rules, laws=[LawOut(**law.model_dump()) for law in LAWS])


@router.get("/api/company/rules")
async def rules(desk: Desk) -> RulesOut:
    return _rules_out(await desk.rules())


@router.put("/api/company/rules")
async def save_rules(body: Rules, desk: Desk) -> RulesOut:
    await desk.save_rules(body)
    return _rules_out(body)


# ---------- the phone platform ----------


@router.post("/api/company/calls/webhook")
async def call_ended(body: WebhookIn, s: Svc) -> dict[str, str]:
    """A call to a worker ended. One that connected is read from Sarvam itself, so nothing said
    here is believed but "not picked up", and that only with the call's own token."""
    sent = body.sent
    if s.company is not None and isinstance(sent, dict):
        number, task_id, token = sent.get("complaint"), sent.get("task"), sent.get("token")
        if isinstance(number, int) and isinstance(task_id, str) and isinstance(token, str):
            await s.company.not_reached(number, task_id, token, body.outcome)
            _wake(s)
    return {"status": "ok"}
