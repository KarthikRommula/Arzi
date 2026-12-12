"""What is stored about a complaint: its review, the calls made about it, and its history.

A complaint is registered when a letter is written on a call to the company's helpline. It keeps
one id for its whole life, through every call made about it: its type, then a number that no
other complaint has (``UP-101`` is unpaid wages, number 101).
"""

import secrets
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from arzi.calls.models import TranscriptLine
from arzi.domain.issues import IssueType

# Staff see four places. Review: new (the reviewer is reading it), approval (a call to the worker
# waits for their yes), ready (theirs to fix and close), reopened (the worker said no). Waiting for
# worker: calling (a call for details is booked or being made), confirming (the worker is being
# asked to agree that it is fixed, or not valid). Done: closed. Not valid: not_valid. Staff never
# set a status: it follows from what they and the worker do, and only the worker's yes ends one.
Status = Literal[
    "new", "approval", "ready", "reopened", "calling", "confirming", "closed", "not_valid"
]
# ask for details · ask whether it is fixed · explain why it is not valid, and ask if they agree
TaskKind = Literal["ask", "confirm", "decline"]
# draft waits for staff; scheduled is approved; dialing has been handed to the phone line
TaskState = Literal["draft", "scheduled", "dialing", "done", "no_answer", "failed", "rejected"]
Who = Literal["worker", "reviewer", "staff", "arzi"]
Confirmed = Literal["yes", "no", "unclear"]
# Verified: the caller said they are the employee the number belongs to, or staff added them.
Identity = Literal["verified", "unidentified"]
# The caller's answer to "May I share your name and details?". Only a clear yes is shared.
Privacy = Literal["shared", "private"]


# The letters a complaint's id starts with, for each kind of complaint.
CODES: dict[str, str] = {
    IssueType.UNPAID_WAGES: "UP",
    IssueType.FIRED_WITHOUT_NOTICE: "FN",
    IssueType.PF_ESI_NOT_DEPOSITED: "PF",
    IssueType.INJURY_AT_WORK: "IN",
    IssueType.UNDERPAID: "LP",  # low pay: UP is unpaid wages
    IssueType.PENSION_DELAY: "PN",
    IssueType.OTHER: "OT",
}


def complaint_id_for(issue: str | None, number: int) -> str:
    return f"{CODES.get(issue or IssueType.OTHER, CODES[IssueType.OTHER])}-{number}"


def new_task_id() -> str:
    return f"t_{secrets.token_hex(6)}"


class Finding(BaseModel):
    """A rule the complaint may break."""

    rule_id: str
    rule: str
    view: str


class Review(BaseModel):
    """The reviewer's reading of a complaint. It suggests; staff decide."""

    at: datetime
    summary: str = ""
    findings: list[Finding] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    failed: bool = False  # the reviewer could not read it: staff check it themselves


class Answer(BaseModel):
    question: str
    answer: str = ""


class CallTask(BaseModel):
    """One call to the worker: drafted, approved by staff, made, and what came back."""

    task_id: str = Field(default_factory=new_task_id)
    kind: TaskKind
    state: TaskState = "draft"
    drafted_by: Literal["reviewer", "staff"]
    questions: list[str] = Field(default_factory=list)
    message: str = ""  # what the company did, or why it is not valid
    created_at: datetime
    due_at: datetime | None = None
    dialed_at: datetime | None = None
    ended_at: datetime | None = None
    # Known only to the phone platform and this server: it proves a webhook is about this call.
    token: str = Field(default_factory=lambda: secrets.token_urlsafe(16))
    attempt_id: str | None = None
    interaction_id: str | None = None
    seconds: int | None = None
    answers: list[Answer] = Field(default_factory=list)
    confirmed: Confirmed | None = None
    summary: str = ""
    transcript: list[TranscriptLine] = Field(default_factory=list)

    @property
    def is_active(self) -> bool:
        return self.state in ("scheduled", "dialing")


class Event(BaseModel):
    """One line of a complaint's history."""

    at: datetime
    who: Who
    text: str


class Employee(BaseModel):
    """One person on the company's employee list. A phone number belongs to one employee."""

    employee_id: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=120)
    phone: str  # +91 and 10 digits
    role: str = Field(default="", max_length=80)
    site: str = Field(default="", max_length=120)
    address: str = Field(default="", max_length=160)  # where they live: their letter's place
    joined: date | None = None
    added_at: datetime


class Complaint(BaseModel):
    number: int
    complaint_id: str
    company: str
    phone: str
    call_id: str  # the call it was made on: its letter and conversation stay there
    created_at: datetime
    updated_at: datetime
    version: int = 0  # one more on each save; a save from an older copy is refused
    status: Status = "new"
    unread: bool = True  # something happened that staff have not looked at
    needs_review: bool = True
    review_tries: int = 0
    closed_reason: str = ""  # why it is not valid, as the worker heard it and agreed
    name: str = ""
    issue: str | None = None
    amount: int | None = None
    language: str | None = None
    facts: dict[str, str] = Field(default_factory=dict)
    story: str = ""
    # Who it is from. Complaints made before the employee list have none of these, and show none.
    employee_id: str | None = None  # the company's own ID of the employee it is linked to
    identity: Identity | None = None
    verified_by: Literal["caller", "staff"] | None = None
    privacy: Privacy | None = None
    review: Review | None = None
    tasks: list[CallTask] = Field(default_factory=list)
    timeline: list[Event] = Field(default_factory=list)

    def task(self, task_id: str) -> CallTask | None:
        return next((t for t in self.tasks if t.task_id == task_id), None)

    @property
    def is_over(self) -> bool:
        return self.status in ("closed", "not_valid")

    @property
    def active_task(self) -> CallTask | None:
        return next((t for t in self.tasks if t.is_active), None)

    @property
    def draft_task(self) -> CallTask | None:
        return next((t for t in self.tasks if t.state == "draft"), None)

    def log(self, at: datetime, who: Who, text: str) -> None:
        self.timeline.append(Event(at=at, who=who, text=text))
        self.updated_at = at

    @property
    def unreached(self) -> Literal["", "no_answer", "failed", "unclear"]:
        """Why the last call settled nothing, while it is staff's turn to call again."""
        if self.status not in ("ready", "reopened"):
            return ""
        made = [t for t in self.tasks if t.state in ("done", "no_answer", "failed")]
        if not made:
            return ""
        last = made[-1]
        if last.state == "no_answer" or last.state == "failed":
            return last.state
        return "unclear" if last.confirmed == "unclear" else ""

    @property
    def missed(self) -> int:
        """How many calls in a row, up to the last one, the worker did not pick up."""
        count = 0
        for task in reversed(self.tasks):
            if task.state == "no_answer":
                count += 1
            elif task.state == "done":
                break
        return count

    @property
    def spoken_id(self) -> str:
        """The id as it is said aloud: ``UP-101`` -> ``U P 101``."""
        prefix, _, number = self.complaint_id.partition("-")
        return f"{' '.join(prefix)} {number}"
