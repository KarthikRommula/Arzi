"""The company's desk: everything that happens to a complaint, from the letter to the fix.

    employee's letter -> registered -> reviewed -> (a call drafted -> staff approve -> Arzi calls
    -> reviewed again) -> staff fix it -> the employee is asked -> done, or back to review

The reviewer drafts calls but never makes one: a call is placed only when a staff action has set
its task to ``scheduled``.
"""

import asyncio
import logging
import secrets
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from arzi.calls.models import CallRecord
from arzi.calls.sarvam import Interaction
from arzi.calls.store import CallStore
from arzi.company.caller import Caller
from arzi.company.employees import BadEmployeeError, EmployeeIn, make_employee, read_csv
from arzi.company.models import (
    CallTask,
    Complaint,
    Confirmed,
    Employee,
    Review,
    Status,
    TaskKind,
    complaint_id_for,
)
from arzi.company.reviewer import AskJson, read_answers, review
from arzi.company.rules import MAX_CHARS, Rules, asks_for_private_details, sample_rules
from arzi.company.store import ComplaintStore, StaleComplaintError
from arzi.core.config import Settings
from arzi.core.exceptions import ArziError
from arzi.domain.intake import known_facts

logger = logging.getLogger(__name__)

MAX_QUESTIONS = 6
REVIEW: Status = "ready"  # where a complaint goes back to when no call is booked
MAX_REVIEW_TRIES = 3
# A call that has not been heard of for this long after dialing was not picked up.
CALL_TIMEOUT = timedelta(minutes=20)
SUMMING_UP = timedelta(minutes=2)
FURTHEST_CALL = timedelta(days=30)

ISSUE_WORDS = {
    "unpaid_wages": "unpaid wages",
    "fired_without_notice": "losing your job without notice",
    "pf_esi_not_deposited": "PF or ESI not deposited",
    "injury_at_work": "an injury at work",
    "underpaid": "being paid less than due",
    "pension_delay": "a late pension",
    "other": "a problem at work",
}
# What the employee hears when they ask about their complaint.
STATUS_WORDS: dict[Status, str] = {
    "new": "has been received. The company will look at it soon",
    "approval": "is being checked by the company",
    "ready": "is being checked by the company",
    "calling": "is being checked, and the company needs a few details. You will get a call",
    "confirming": "has an answer from the company. You will get a call about it",
    "reopened": "has been opened again. The company is working on it",
    "closed": "is closed, because you said it is fixed",
    "not_valid": "is closed",
}


class NoSuchComplaintError(ArziError):
    """No complaint, or no call on it, has that id."""


class NotAllowedError(ArziError):
    """The action does not fit where the complaint is now. The message is shown to staff."""


@dataclass(frozen=True)
class Registered:
    """What a letter's caller is told once their complaint is with the company."""

    complaint_id: str
    spoken_id: str
    company: str


class CompanyDesk:
    def __init__(
        self,
        settings: Settings,
        store: ComplaintStore,
        calls: CallStore,
        caller: Caller,
        ask: AskJson,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._settings = settings
        self._store = store
        self._calls = calls
        self._caller = caller
        self._ask = ask
        self._now = clock
        self._locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)

    @property
    def company_id(self) -> str:
        return self._settings.company_id

    @property
    def name(self) -> str:
        return self._settings.company_name

    @property
    def can_call(self) -> bool:
        return self._caller.ready

    # ---------- reading ----------

    async def complaints(self) -> list[Complaint]:
        return await self._store.all(self.company_id)

    async def complaint(self, complaint_id: str) -> Complaint:
        prefix, _, number = complaint_id.upper().partition("-")
        if not prefix or not number.isdigit():
            raise NoSuchComplaintError(complaint_id)
        found = await self._store.get(self.company_id, int(number))
        if found is None or found.complaint_id != complaint_id.upper():
            raise NoSuchComplaintError(complaint_id)
        return found

    async def call_of(self, c: Complaint) -> CallRecord | None:
        """The call the complaint was made on (its letter and conversation)."""
        return await self._calls.get_call(c.call_id)

    async def rules(self) -> Rules:
        return await self._store.rules(self.company_id) or sample_rules()

    async def save_rules(self, rules: Rules) -> None:
        await self._store.save_rules(self.company_id, rules)

    # ---------- the employee list ----------

    async def employees(self) -> list[Employee]:
        """Everyone on the list, by name."""
        found = await self._store.employees(self.company_id)
        return sorted(found, key=lambda e: (e.name.casefold(), e.employee_id))

    async def employee(self, employee_id: str) -> Employee | None:
        return next((e for e in await self.employees() if e.employee_id == employee_id), None)

    async def employee_for(self, phone: str) -> Employee | None:
        """The employee a phone number belongs to, if any: how Suno recognises a caller."""
        return next((e for e in await self.employees() if e.phone == phone), None)

    async def add_employee(self, given: EmployeeIn) -> Employee:
        """Add one employee, or replace the one with the same employee ID."""
        e = make_employee(given, self._now())
        await self._keep([e], await self.employees())
        return e

    async def add_employees(self, csv_text: str) -> tuple[int, list[str]]:
        """Add everyone in a CSV file. Returns how many were kept, and the rows that were not."""
        found, problems = read_csv(csv_text, self._now())
        have = await self.employees()
        kept = 0
        for e in found:
            try:
                await self._keep([e], have)
            except BadEmployeeError as exc:
                problems.append(f"{e.employee_id}: {exc}")
                continue
            have = [x for x in have if x.employee_id != e.employee_id] + [e]
            kept += 1
        return kept, problems

    async def _keep(self, new: list[Employee], have: list[Employee]) -> None:
        for e in new:
            other = next(
                (x for x in have if x.phone == e.phone and x.employee_id != e.employee_id), None
            )
            if other is not None:
                raise BadEmployeeError(f"That number is already {other.name}'s.")
            await self._store.save_employee(self.company_id, e)

    async def remove_employee(self, employee_id: str) -> None:
        """Take someone off the list. Their complaints stay as they are."""
        await self._store.delete_employee(self.company_id, employee_id)

    async def add_from_complaint(self, complaint_id: str, given: EmployeeIn) -> Complaint:
        """Staff checked an unidentified caller: put them on the list with the number they
        called from, and link the complaint to them."""
        c = await self.complaint(complaint_id)
        if c.identity == "verified":
            raise NotAllowedError("This complaint is already linked to an employee.")
        owner = await self.employee_for(c.phone)
        if owner is not None:
            # The number is already someone's on the list (the caller did not say yes on the
            # call, or said they were someone else): link to them, changing nothing on the list.
            said = " ".join(given.employee_id.split()).upper()
            if said and said != owner.employee_id:
                raise BadEmployeeError(
                    f"That number is already {owner.name}'s ({owner.employee_id}). "
                    f"Enter {owner.employee_id} to link this complaint to them."
                )
            e = owner
        else:
            e = make_employee(given.model_copy(update={"phone": c.phone}), self._now())
            await self._keep([e], await self.employees())
        async with self._editing(complaint_id) as c:
            c.employee_id = e.employee_id
            c.identity = "verified"
            c.verified_by = "staff"
            said = "Linked it to" if owner is not None else "Added to the employee list:"
            c.log(self._now(), "staff", f"{said} {e.name} ({e.employee_id}).")
        return c

    # ---------- the employee's side ----------

    async def register(self, rec: CallRecord) -> Registered:
        """A letter was written on the helpline: it is now a complaint with a number."""
        now = self._now()
        number = await self._store.next_number(self.company_id)
        c = Complaint(
            number=number,
            complaint_id=complaint_id_for(rec.issue, number),
            company=self.company_id,
            phone=rec.phone,
            call_id=rec.call_id,
            created_at=now,
            updated_at=now,
        )
        copy_facts(c, rec)
        if rec.identity_check == "yes" and rec.employee_id:
            c.employee_id, c.identity, c.verified_by = rec.employee_id, "verified", "caller"
        else:
            c.identity = "unidentified"
        # Private until the caller clearly says yes: a call that ends first stays private.
        c.privacy = "shared" if rec.share else "private"
        c.log(now, "worker", "Called the helpline. Letter written and complaint registered.")
        await self._store.save(c)
        logger.info("complaint %s registered", c.complaint_id)
        return Registered(c.complaint_id, c.spoken_id, self.name)

    async def set_privacy(self, complaint_id: str, share: bool) -> None:
        """The caller's answer to whether their name and details may be shared."""
        async with self._editing(complaint_id) as c:
            c.privacy = "shared" if share else "private"
            said = "Agreed to share their name and details." if share else "Asked to stay private."
            c.log(self._now(), "worker", said)

    async def worker_status(self, phone: str | None, said_number: str, said_name: str) -> str:
        """What to tell a caller who asks about their complaint.

        Their own complaints are found by the number they call from. From another phone, or where
        the number is only what someone typed (``phone`` is None), the complaint number and their
        name must both match, and only the status is told.
        """
        everything = await self.complaints()
        mine = [c for c in everything if c.phone == phone]
        number = int("".join(ch for ch in said_number if ch.isdigit()) or 0)
        if number:
            chosen = next((c for c in mine if c.number == number), None)
            if chosen is None:
                other = next((c for c in everything if c.number == number), None)
                if other is None:
                    return "I could not find that complaint number. Could you say it once more?"
                if not said_name:
                    return "To keep your complaint private, what is your full name?"
                if not _same_name(said_name, other.name):
                    return "I could not match that number and name. Could you check them?"
                return f"Complaint {other.spoken_id} {STATUS_WORDS[other.status]}. {_ANYTHING_ELSE}"
            return _status_line(chosen)
        if not mine:
            return (
                "I could not find a complaint from this phone number. If you have a complaint "
                "number, please tell me. Or shall I write a new complaint?"
            )
        current = [c for c in mine if not c.is_over] or mine[:1]
        if len(current) == 1:
            return _status_line(current[0])
        listed = "; ".join(f"{c.spoken_id}, about {_issue_words(c)}" for c in current[:3])
        return f"You have {len(current)} complaints: {listed}. Which one do you want to know about?"

    # ---------- staff actions ----------

    async def seen(self, complaint_id: str) -> None:
        c = await self.complaint(complaint_id)
        if c.unread:
            async with self._locks[c.number]:
                c = await self.complaint(complaint_id)
                c.unread = False
                await self._store.save(c)

    async def decline(self, complaint_id: str, reason: str, when: datetime | None) -> Complaint:
        """Staff judge it not valid. The employee hears why on a call, and it is closed only if
        they agree."""
        return await self._settle(complaint_id, "decline", reason, when)

    async def ask_worker(
        self, complaint_id: str, questions: list[str], when: datetime | None
    ) -> Complaint:
        """Staff write their own questions: the call is approved as it is made."""
        async with self._editing(complaint_id) as c:
            self._allow(c, "ready", "reopened")
            task = CallTask(
                kind="ask",
                drafted_by="staff",
                questions=_clean_questions(questions),
                created_at=self._now(),
            )
            await self._only_the_list(c)
            self._schedule(c, task, when)
            c.tasks.append(task)
        return c

    async def approve(
        self, complaint_id: str, task_id: str, questions: list[str], when: datetime | None
    ) -> Complaint:
        """Staff approve the call the reviewer drafted, with any changes to its questions."""
        async with self._editing(complaint_id) as c:
            task = self._task(c, task_id)
            if task.state != "draft":
                raise NotAllowedError("This call was already decided.")
            task.questions = _clean_questions(questions)
            await self._only_the_list(c)
            self._schedule(c, task, when)
        return c

    async def reject(self, complaint_id: str, task_id: str) -> Complaint:
        """Staff turn down a drafted call, or cancel one that has not been made yet."""
        async with self._editing(complaint_id) as c:
            task = self._task(c, task_id)
            if task.state not in ("draft", "scheduled"):
                raise NotAllowedError("This call has already been made.")
            said = "Rejected the call." if task.state == "draft" else "Cancelled the call."
            task.state = "rejected"
            c.status = REVIEW
            c.log(self._now(), "staff", said)
        return c

    async def resolve(self, complaint_id: str, message: str, when: datetime | None) -> Complaint:
        """Staff say it is fixed. The employee is asked on a call, and it is closed only if they
        say so too."""
        return await self._settle(complaint_id, "confirm", message, when)

    async def _settle(
        self, complaint_id: str, kind: TaskKind, message: str, when: datetime | None
    ) -> Complaint:
        message = " ".join(message.split())[:MAX_CHARS]
        if not message:
            raise NotAllowedError(
                "Write what was done, so the employee can be told."
                if kind == "confirm"
                else "Write why it is not valid, so the employee can be told."
            )
        if asks_for_private_details(message):
            raise NotAllowedError(_PRIVATE_MESSAGE)
        async with self._editing(complaint_id) as c:
            self._allow(c, "ready", "reopened")
            task = CallTask(kind=kind, drafted_by="staff", message=message, created_at=self._now())
            said = "Said it is fixed" if kind == "confirm" else "Said it is not valid"
            c.log(self._now(), "staff", f"{said}: {message}")
            await self._only_the_list(c)
            self._schedule(c, task, when)
            c.tasks.append(task)
        return c

    async def call_again(self, complaint_id: str, task_id: str, when: datetime | None) -> Complaint:
        """Make the same call once more, after it was not picked up or was cut short."""
        async with self._editing(complaint_id) as c:
            old = self._task(c, task_id)
            self._allow(c, "ready", "reopened")
            if old.state not in ("no_answer", "failed", "done"):
                raise NotAllowedError("This call can't be repeated.")
            task = CallTask(
                kind=old.kind,
                drafted_by="staff",
                questions=list(old.questions),
                message=old.message,
                created_at=self._now(),
            )
            await self._only_the_list(c)
            self._schedule(c, task, when)
            c.tasks.append(task)
        return c

    # ---------- what runs on its own (``CompanyRunner`` calls these) ----------

    async def review_due(self) -> int:
        """Review each complaint that needs it, once its call has ended. Returns how many."""
        done = 0
        for c in await self.complaints():
            if not c.needs_review or c.active_task is not None or c.is_over:
                continue
            rec = await self.call_of(c)
            waited = self._now() - c.created_at
            patience = timedelta(minutes=self._settings.open_call_minutes)
            if rec is not None and rec.is_open and waited < patience:
                continue  # still talking: the letter may change
            await self._review(c.complaint_id, rec)
            done += 1
        return done

    async def _review(self, complaint_id: str, rec: CallRecord | None) -> None:
        # The model is asked before the complaint is locked, so staff are never kept waiting.
        c = await self.complaint(complaint_id)
        if rec is not None:
            copy_facts(c, rec)
        now = self._now()
        found: Review | None = None
        questions: list[str] = []
        try:
            found, questions = await review(
                c, await self.rules(), rec.transcript if rec else [], self._ask, now
            )
        except ArziError as exc:
            logger.warning("could not review %s: %s", complaint_id, exc)
        async with self._editing(complaint_id) as c:
            if not c.needs_review or c.active_task is not None or c.is_over:
                return  # staff acted while it was being read
            if rec is not None:
                copy_facts(c, rec)
            if found is None:
                c.review_tries += 1
                if c.review_tries < MAX_REVIEW_TRIES:
                    return  # tried again on the next round
                found = Review(at=now, failed=True)
            c.review = found
            c.needs_review = False
            c.review_tries = 0
            c.unread = True
            if found.failed:
                c.log(now, "reviewer", "Could not review this. Staff, please check it.")
            elif questions:
                c.log(now, "reviewer", "Reviewed. Some details are missing.")
            else:
                c.log(now, "reviewer", "Reviewed. Nothing is missing.")
            self._drop_draft(c)
            if questions:
                c.tasks.append(
                    CallTask(
                        kind="ask",
                        drafted_by="reviewer",
                        questions=questions[:MAX_QUESTIONS],
                        created_at=now,
                    )
                )
                c.status = "approval"
            else:
                c.status = REVIEW

    async def dial_due(self) -> int:
        """Place each approved call whose time has come. Returns how many were placed."""
        if not self._caller.ready:
            return 0
        placed = 0
        for c in await self.complaints():
            task = c.active_task
            if task is None or task.state != "scheduled":
                continue
            if task.due_at is not None and task.due_at > self._now():
                continue
            placed += await self._dial(c.complaint_id, task.task_id)
        return placed

    async def _dial(self, complaint_id: str, task_id: str) -> bool:
        # Claimed and saved before the phone is dialled: if this server stops halfway, the call
        # is shown as not answered, never placed twice.
        try:
            async with self._editing(complaint_id) as c:
                task = self._task(c, task_id)
                if task.state != "scheduled":
                    return False
                task.state = "dialing"
                task.dialed_at = self._now()
        except StaleComplaintError:
            return False
        if not await self.on_list(c):  # taken off the list since the call was approved
            logger.warning("call for %s not placed: the number is not on the list", complaint_id)
            await self._not_reached(complaint_id, task_id, "failed")
            return False
        try:
            attempt = await self._caller.dial(c, task)
        except ArziError as exc:
            logger.warning("call for %s failed: %s", complaint_id, exc)
            await self._not_reached(complaint_id, task_id, "failed")
            return False
        async with self._editing(complaint_id) as c:
            self._task(c, task_id).attempt_id = attempt
        return True

    async def not_reached(self, number: int, task_id: str, token: str, status: str) -> None:
        """The phone platform says the employee did not pick up. Believed only with the token that
        was sent with that call, since anyone can post to the webhook."""
        c = await self._store.get(self.company_id, number)
        task = c.task(task_id) if c else None
        if c is None or task is None or not secrets.compare_digest(task.token, token):
            return
        if status in ("no_answer", "busy"):
            await self._not_reached(c.complaint_id, task_id, "no_answer")
        elif status == "failed":
            await self._not_reached(c.complaint_id, task_id, "failed")

    async def _not_reached(self, complaint_id: str, task_id: str, state: str) -> None:
        async with self._editing(complaint_id) as c:
            task = self._task(c, task_id)
            if task.state != "dialing":
                return
            task.state = "no_answer" if state == "no_answer" else "failed"
            task.ended_at = self._now()
            c.status = REVIEW
            c.unread = True
            said = (
                "Called the employee. No answer."
                if task.state == "no_answer"
                else "The call could not be placed."
            )
            c.log(self._now(), "arzi", said)

    async def calls_out(self) -> bool:
        """True while a call to an employee is being made."""
        return any(t.state == "dialing" for c in await self.complaints() for t in c.tasks)

    async def finish_calls(self, interactions: list[Interaction]) -> int:
        """Take in the calls that ended, and give up on those never heard of. Returns how many."""
        ended = {str((i.agent_variables or {}).get("task_id") or ""): i for i in interactions}
        done = 0
        for c in await self.complaints():
            for task in c.tasks:
                if task.state != "dialing":
                    continue
                inter = ended.get(task.task_id)
                if inter is not None and self._still_summing_up(inter):
                    continue
                if inter is not None:
                    await self._finish(c.complaint_id, task.task_id, inter)
                    done += 1
                elif task.dialed_at and self._now() - task.dialed_at > CALL_TIMEOUT:
                    await self._not_reached(c.complaint_id, task.task_id, "no_answer")
                    done += 1
        return done

    def _still_summing_up(self, inter: Interaction) -> bool:
        """Sarvam works out how a call went a moment after it ends: wait for that."""
        ended = Interaction.utc(inter.end_datetime) or self._now()
        known = (inter.agent_variables or {}).get("call_result")
        return not known and self._now() - ended < SUMMING_UP

    async def _finish(self, complaint_id: str, task_id: str, inter: Interaction) -> None:
        variables = inter.agent_variables or {}
        transcript = inter.transcript()
        c = await self.complaint(complaint_id)
        questions = self._task(c, task_id).questions
        answers = []
        if questions and any(line.role == "user" for line in transcript):
            try:
                answers = await read_answers(questions, transcript, self._ask)
            except ArziError as exc:
                logger.warning("could not read the answers for %s: %s", complaint_id, exc)
        async with self._editing(complaint_id) as c:
            task = self._task(c, task_id)
            if task.state != "dialing":
                return
            now = self._now()
            task.ended_at = Interaction.utc(inter.end_datetime) or now
            task.interaction_id = inter.interaction_id
            task.seconds = round(inter.duration_in_seconds or 0)
            task.transcript = transcript
            task.answers = answers
            task.summary = str(variables.get("call_summary") or "")
            c.unread = True
            if variables.get("call_result") in ("wrong_person", "voicemail") or not any(
                line.role == "user" for line in transcript
            ):
                task.state = "no_answer"
                c.status = REVIEW
                c.log(now, "arzi", "Called, but could not speak to the employee.")
                return
            task.state = "done"
            if task.kind == "ask":
                got = sum(1 for a in answers if a.answer)
                c.log(now, "arzi", f"Called the employee. {got} of {len(task.questions)} answered.")
                c.status = REVIEW
                c.needs_review = True
                return
            task.confirmed = _confirmed(str(variables.get("worker_agrees") or "unclear"))
            declined = task.kind == "decline"
            if task.confirmed == "yes":
                c.status = "not_valid" if declined else "closed"
                c.needs_review = False
                c.closed_reason = task.message if declined else ""
                said = "Agreed to close it." if declined else "Said the problem is fixed."
                c.log(now, "worker", said)
            elif task.confirmed == "no":
                c.status = "reopened"
                said = "Did not agree to close it." if declined else "Said it is not fixed yet."
                c.log(now, "worker", said)
            else:
                c.status = REVIEW
                c.log(now, "arzi", "Called, but the employee's answer was not clear.")

    # ---------- helpers ----------

    def _editing(self, complaint_id: str) -> _Editing:
        return _Editing(self, complaint_id)

    @staticmethod
    def _allow(c: Complaint, *statuses: Status) -> None:
        if c.active_task is not None:
            raise NotAllowedError("A call to the employee is already booked.")
        if c.status not in statuses:
            raise NotAllowedError("That can't be done with this complaint now.")

    @staticmethod
    def _task(c: Complaint, task_id: str) -> CallTask:
        task = c.task(task_id)
        if task is None:
            raise NoSuchComplaintError(task_id)
        return task

    @staticmethod
    def _drop_draft(c: Complaint) -> None:
        if c.draft_task is not None:
            c.draft_task.state = "rejected"

    async def on_list(self, c: Complaint) -> bool:
        """True when the complaint's number belongs to someone on the employee list."""
        return await self.employee_for(c.phone) is not None

    async def _only_the_list(self, c: Complaint) -> None:
        """Sandesh calls only numbers on the employee list: the portal has one shared password,
        so whoever has it can still never ring a stranger's phone."""
        if not await self.on_list(c):
            raise NotAllowedError(NOT_ON_LIST)

    def _schedule(self, c: Complaint, task: CallTask, when: datetime | None) -> None:
        """Staff have approved this call: book it."""
        now = self._now()
        if c.active_task is not None:
            raise NotAllowedError("A call to the employee is already booked.")
        if not self._caller.ready:
            raise NotAllowedError("Calls to employees are not set up yet.")
        if when is not None:
            if when.tzinfo is None:
                raise NotAllowedError("Pick a date and time.")
            if when > now + FURTHEST_CALL:
                raise NotAllowedError("Pick a time within the next 30 days.")
            if when < now - timedelta(minutes=1):
                raise NotAllowedError("Pick a time that has not passed.")
        if c.draft_task is not None and c.draft_task is not task:
            c.draft_task.state = "rejected"
        task.state = "scheduled"
        task.due_at = when or now
        c.status = "calling" if task.kind == "ask" else "confirming"
        c.log(now, "staff", "Approved a call to the employee.")


class _Editing:
    """Read a complaint, let the caller change it, and save it: one change at a time."""

    def __init__(self, desk: CompanyDesk, complaint_id: str) -> None:
        self._desk = desk
        self._id = complaint_id

    async def __aenter__(self) -> Complaint:
        self._c = await self._desk.complaint(self._id)
        self._lock = self._desk._locks[self._c.number]
        await self._lock.acquire()
        try:
            self._c = await self._desk.complaint(self._id)
        except BaseException:
            self._lock.release()
            raise
        return self._c

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        try:
            if exc_type is None:
                await self._desk._store.save(self._c)
        finally:
            self._lock.release()


_ANYTHING_ELSE = "Is there anything else?"
NOT_ON_LIST = "Calls go only to people on your employee list. Add them to the list first."
_PRIVATE_MESSAGE = (
    "Calls never ask employees for bank details, Aadhaar, cards or OTPs. Please take that out."
)


def _clean_questions(questions: list[str]) -> list[str]:
    cleaned = [q for q in (" ".join(q.split())[:MAX_CHARS] for q in questions) if q]
    if not cleaned:
        raise NotAllowedError("Write at least one question.")
    if len(cleaned) > MAX_QUESTIONS:
        raise NotAllowedError(f"Ask at most {MAX_QUESTIONS} questions in one call.")
    if any(asks_for_private_details(q) for q in cleaned):
        raise NotAllowedError(_PRIVATE_MESSAGE)
    return cleaned


def _confirmed(said: str) -> Confirmed:
    if said == "yes":
        return "yes"
    return "no" if said == "no" else "unclear"


def copy_facts(c: Complaint, rec: CallRecord) -> None:
    """The complaint's details, from the letter's call as it stands now."""
    facts = known_facts(rec.state)
    c.name = str(facts.get("name") or c.name)
    amount = facts.get("amount")
    c.amount = amount if isinstance(amount, int) else c.amount
    c.issue = rec.issue or (rec.state.issue.value if rec.state.issue else c.issue)
    c.language = rec.language or c.language
    c.facts = {k: str(v) for k, v in facts.items() if k != "phone"}
    c.story = rec.state.story


def _same_name(said: str, name: str) -> bool:
    """The same person's name, however much of it was said ("Ramesh" for "Ramesh Kumar")."""
    a, b = set(said.casefold().split()), set(name.casefold().split())
    return bool(a and b) and (a <= b or b <= a)


def _issue_words(c: Complaint) -> str:
    return ISSUE_WORDS.get(c.issue or "other", ISSUE_WORDS["other"])


def _status_line(c: Complaint) -> str:
    said = f"Your complaint {c.spoken_id}, about {_issue_words(c)}, {STATUS_WORDS[c.status]}."
    if c.status == "not_valid":
        said += f" The company's reason is: {c.closed_reason}"
    return f"{said} {_ANYTHING_ELSE}"
