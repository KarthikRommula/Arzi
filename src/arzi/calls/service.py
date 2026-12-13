"""Calls in progress: every tool request is routed to the caller's open call by phone number.

One open call per number. A request for a number with no open call (or one idle for longer than
``open_call_minutes``) starts a new complaint. Each change is written through to the store and
pushed to any page watching that number. Calls are closed from Sarvam's analytics list.
"""

import asyncio
import logging
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from pydantic import ValidationError

from arzi.agent.controller import IntakeController
from arzi.agent.say import (
    say_ask_identity,
    say_complaint_registered,
    say_identity,
    say_letter,
    say_letter_created,
    say_letter_edited,
    say_privacy,
    say_status,
)
from arzi.agent.tools import (
    TOOLS,
    CheckStatusIn,
    ConfirmIdentityIn,
    ConfirmIn,
    CreateLetterIn,
    EditIn,
    IdentifyCallerIn,
    RecordFactsIn,
    SetPrivacyIn,
    ToolIn,
    UnknownIn,
    is_no_answer,
)
from arzi.calls.live import LiveHub
from arzi.calls.models import CallRecord, Channel, Outcome, billed_cost
from arzi.calls.phone import local_digits, normalize_caller
from arzi.calls.sarvam import Interaction
from arzi.calls.store import CallStore
from arzi.company.desk import CompanyDesk
from arzi.core.config import Settings
from arzi.core.exceptions import ArziError
from arzi.domain.edits import Edit
from arzi.domain.intake import IntakeState
from arzi.domain.issues import ALL_FIELDS, IssueType
from arzi.domain.letter import Letter
from arzi.services.sarvam_text import script_language

logger = logging.getLogger(__name__)

# Turns a value in an Indic script into Latin letters (``sarvam_text.romanize``, bound to settings).
Romanize = Callable[[str], Awaitable[str]]

OUTCOMES: tuple[Outcome, ...] = ("letter_created", "details_collected", "dropped")
IDENTITY_ASKS = 3  # replies that ask "Am I speaking with ...?" before the call goes on without it
LANGUAGE_CODES = {"english": "en", "hindi": "hi", "telugu": "te", "tamil": "ta", "kannada": "kn"}


class BadCallerError(ArziError):
    """The tool request has no usable caller phone number."""


class UnknownToolError(ArziError):
    """The agent asked for a tool Arzi does not have."""


class BadToolInputError(ArziError):
    """The tool arguments could not be read."""


class CallInProgressError(ArziError):
    """This number already has a call in progress."""


@dataclass
class OpenCall:
    record: CallRecord
    controller: IntakeController


def _edit_from(args: EditIn, facts: dict[str, str]) -> Edit:
    """The agent's change request as an ``Edit``. No kind means a detail change, as the agent
    often leaves it out. A new value in another script arrives here already in English letters."""
    kind = args.kind or ("add_sentence" if args.text else "set_field")
    if kind not in ("set_field", "add_sentence", "remove_paragraph"):
        kind = "set_field"  # the letter is always English: it is never switched to Hindi
    value = facts.get(args.field or "", args.value)
    if value is not None and is_no_answer(value):
        value = None  # not a new value: the detail stays as it is
    index = None if args.paragraph_number is None else args.paragraph_number - 1
    return Edit(
        kind=kind,  # type: ignore[arg-type]
        field=args.field,
        value=value,
        paragraph_index=index,
        text=args.text,
    )


def _on_a_page(rec: CallRecord) -> bool:
    """Whether a call's details go to the website's page: any call but one on the phone line,
    which only the company's portal shows."""
    return rec.company is None or rec.channel != "phone"


def _controller_for(rec: CallRecord) -> IntakeController:
    controller = IntakeController(rec.state.model_copy(deep=True))
    if rec.letter:
        controller.letter = Letter.model_validate(rec.letter)
    return controller


class CallService:
    """Owns the open calls of this process."""

    def __init__(
        self,
        settings: Settings,
        store: CallStore,
        hub: LiveHub,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        romanize: Romanize | None = None,
        company: CompanyDesk | None = None,
    ) -> None:
        self._settings = settings
        self._store = store
        self._hub = hub
        self._now = clock
        self._romanize = romanize
        self._company = company  # whose helpline the phone line is
        self._open: dict[str, OpenCall] = {}
        self._locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    @property
    def store(self) -> CallStore:
        return self._store

    def _cutoff(self) -> datetime:
        return self._now() - timedelta(minutes=self._settings.open_call_minutes)

    async def _find_open(self, phone: str) -> OpenCall | None:
        """The caller's open call: in memory, else in the store (after a restart)."""
        oc = self._open.get(phone)
        if oc is not None and oc.record.is_open and oc.record.updated_at >= self._cutoff():
            return oc
        self._open.pop(phone, None)
        rec = await self._store.open_call_for(phone, self._cutoff())
        if rec is None:
            return None
        oc = OpenCall(rec, _controller_for(rec))
        self._open[phone] = oc
        return oc

    async def _open_new(self, phone: str, channel: Channel) -> OpenCall:
        now = self._now()
        rec = CallRecord(phone=phone, channel=channel, started_at=now, updated_at=now)
        controller = IntakeController(IntakeState())
        controller.prefill_phone(local_digits(phone))
        # The website works like the phone line: its calls are the company's too (the owner's
        # choice, 13 December), so a typed number is looked up and a letter becomes a complaint.
        if self._company is not None and channel in ("phone", "web"):
            rec.company = self._company.company_id
            controller.prefill_employer(self._company.name)
        rec.state = controller.state
        await self._store.add_call(rec)
        oc = OpenCall(rec, controller)
        self._open[phone] = oc
        logger.info("call %s opened (%s)", rec.call_id, channel)
        return oc

    async def handle(self, tool: str, body: dict[str, object]) -> dict[str, object]:
        """Run one agent tool and return the reply, with ``say`` for the agent to speak."""
        model_cls = TOOLS.get(tool)
        if model_cls is None:
            raise UnknownToolError(tool)
        try:
            args: ToolIn = model_cls.model_validate(body)
        except ValidationError as exc:
            raise BadToolInputError(str(exc.errors()[:3])) from exc
        first, second = args.caller_candidates()
        phone = normalize_caller(first) or normalize_caller(second)
        if phone is None:
            logger.warning("tool %s without a usable caller number", tool)
            raise BadCallerError(tool)
        if isinstance(args, CheckStatusIn):
            await self._confirm_by_name(phone, args.name or "")
            return {"say": await self._status_of(phone, args)}
        # Outside the lock: it is a network call, and it needs nothing from the open call.
        facts: dict[str, str] = {}
        if isinstance(args, RecordFactsIn):
            facts = await self._in_latin(args.facts())
        elif isinstance(args, EditIn) and args.field and args.value:
            facts = await self._in_latin({args.field: args.value})
        async with self._locks[phone]:
            oc = await self._find_open(phone) or await self._open_new(phone, "phone")
            # The start tool alone never makes a website call the company's: on the website it
            # may run before the page's number reaches the agent, and would then look like the
            # phone line.
            if normalize_caller(first) is None and not isinstance(args, IdentifyCallerIn):
                self._on_the_helpline(oc)
            await self._recognise(oc)
            if isinstance(args, IdentifyCallerIn):
                result = await self._identify(oc)
            elif isinstance(args, ConfirmIdentityIn):
                result = await self._confirm_identity(oc, bool(args.is_them))
            elif isinstance(args, SetPrivacyIn):
                result = await self._set_privacy(oc, bool(args.share))
            else:
                result = self._run(oc.controller, tool, args, facts)
            if isinstance(args, RecordFactsIn) and not result.get("error"):
                asked = await self._ask_identity(oc)
                result["say"] = asked or result["say"]
            if isinstance(args, CreateLetterIn) and result.get("letter_ready"):
                result["say"] = await self._register(oc) or result["say"]
            await self._save(oc)
        return result

    async def _recognise(self, oc: OpenCall) -> None:
        """On the helpline, look the caller's number up on the employee list (once a call)."""
        rec = oc.record
        if self._company is None or rec.company is None or rec.identity_check is not None:
            return
        try:
            found = await self._company.employee_for(rec.phone)
        except Exception:
            logger.exception("could not read the employee list for call %s", rec.call_id)
            return  # tried again on the next tool
        rec.employee_id = found.employee_id if found else None
        rec.identity_check = "pending" if found else "no"
        if found is None:
            oc.controller.skip_employee_id()

    async def _identify(self, oc: OpenCall) -> dict[str, object]:
        """As the call starts: the name the caller's number belongs to, saved by Sarvam in the
        agent variable ``caller_name``. Empty when it is nobody on the list (or not a helpline
        call), and the call goes on as usual.

        The check stays pending: the first reply after the caller tells the problem asks "Am I
        speaking with ...?" itself. A live call showed the agent may skip the question the
        variable invites (it saved the problem first, as its prompt also says), and a reply is
        the one thing it always speaks. If the agent did ask, its ``confirm_identity`` settles
        the check first and the reply does not ask again."""
        rec = oc.record
        found = None
        if self._company is not None and rec.identity_check == "pending" and rec.employee_id:
            found = await self._company.employee(rec.employee_id)
        return {"caller_name": found.name if found else "", "say": ""}

    async def _ask_identity(self, oc: OpenCall) -> str | None:
        """After the caller tells their problem: "Am I speaking with ...?", in every reply until
        they answer, up to ``IDENTITY_ASKS`` times.

        Asked once, it was lost on a live call (12 December): the caller kept talking, Sarvam
        merged the two parts into one turn and dropped the reply that asked, and the next reply
        went on to the name. If the caller never answers, the call goes on as for a stranger.
        """
        rec = oc.record
        if self._company is None or rec.identity_check not in ("pending", "asked"):
            return None
        found = await self._company.employee(rec.employee_id) if rec.employee_id else None
        if found is None or rec.identity_asks >= IDENTITY_ASKS:
            rec.identity_check = "no"  # off the list since the call began, or never answered
            oc.controller.skip_employee_id()
            return None
        rec.identity_check = "asked"
        rec.identity_asks += 1
        return say_ask_identity(found.name)

    async def _confirm_identity(self, oc: OpenCall, is_them: bool) -> dict[str, object]:
        """The caller says whether they are the employee their number belongs to. A yes fills
        in their name and employee ID from the list, so neither is asked or read back."""
        rec, c = oc.record, oc.controller
        if self._company is None or rec.identity_check not in ("pending", "asked"):
            status = c.status()
            return {**status, "say": say_status(status)}
        found = await self._company.employee(rec.employee_id) if rec.employee_id else None
        if is_them and found is not None:
            rec.identity_check = "yes"
            c.prefill_employee(found.name, found.employee_id, found.address)
        else:
            rec.identity_check = "no"
            c.skip_employee_id()
        status = c.status()
        name = found.name if found is not None and is_them else ""
        return {**status, "say": say_identity(rec.identity_check == "yes", name, status)}

    async def _set_privacy(self, oc: OpenCall, share: bool) -> dict[str, object]:
        """The caller's answer to whether their name and details may be shared."""
        rec = oc.record
        if self._company is None or rec.company is None:
            return {"say": "Is there anything else you'd like to talk about?"}
        rec.share = share
        if rec.complaint_id is not None:
            try:
                await self._company.set_privacy(rec.complaint_id, share)
            except Exception:
                # Kept on the call: its complaint takes it when the call ends.
                logger.exception("could not save the privacy answer of call %s", rec.call_id)
        return {"share": share, "say": say_privacy(share)}

    def _on_the_helpline(self, oc: OpenCall) -> None:
        """A tool call from the phone line: the call is the company's, even when a website call
        left open on the same number is the record it continues."""
        if self._company is not None:
            oc.record.channel = "phone"
            if oc.record.company is None:
                oc.record.company = self._company.company_id
            if "employer" not in oc.controller.state.fields:
                oc.controller.prefill_employer(self._company.name)

    async def _confirm_by_name(self, phone: str, name: str) -> None:
        """A caller who gives their own name (to ask about an old complaint) has said who they
        are: when it is the name their number belongs to, do not ask "Am I speaking with ...?"
        afterwards."""
        if self._company is None or not name.strip():
            return
        said = (await self._in_latin({"name": name}))["name"].casefold().split()
        async with self._locks[phone]:
            oc = await self._find_open(phone)
            if oc is None:
                return
            await self._recognise(oc)
            rec = oc.record
            if rec.identity_check not in ("pending", "asked") or not rec.employee_id:
                return
            found = await self._company.employee(rec.employee_id)
            if found is None:
                return
            on_list = found.name.casefold().split()
            if said not in (on_list, on_list[:1]):  # the full name, or the first name alone
                return
            rec.identity_check = "yes"
            oc.controller.prefill_employee(found.name, found.employee_id, found.address)
            await self._save(oc)

    async def _status_of(self, phone: str, args: CheckStatusIn) -> str:
        """What has happened to a complaint made earlier, for the agent to say."""
        if self._company is None:
            return "I can't check that here. Shall I help you write a letter?"
        name = args.name or ""
        if name:
            name = (await self._in_latin({"name": name}))["name"]
        # The number the call comes from is the caller's own, typed on the website as on the
        # phone line (the owner's choice, 13 December: the website works like the phone line).
        return await self._company.worker_status(phone, args.complaint_number or "", name)

    async def _register(self, oc: OpenCall) -> str | None:
        """Make a letter written on a company's helpline a complaint (once), and say its number.
        The letter is safe whatever happens here: a failure leaves the usual line."""
        rec, c = oc.record, oc.controller
        if self._company is None or rec.company is None:
            return None
        try:
            if rec.complaint_id is None:
                rec.state = c.state
                rec.issue = c.state.issue.value if c.state.issue else rec.issue
                registered = await self._company.register(rec)
                rec.complaint_id = registered.complaint_id
                return say_complaint_registered(registered.spoken_id)
            spoken = (await self._company.complaint(rec.complaint_id)).spoken_id
            return say_complaint_registered(spoken)
        except Exception:
            logger.exception("could not register the complaint of call %s", rec.call_id)
            return None

    async def _in_latin(self, facts: dict[str, str]) -> dict[str, str]:
        """Names, places and other words in English letters; numbers are left alone.

        An English letter must not carry the caller's script. A failure keeps the value as
        heard: a letter with a name in Telugu is better than losing the name.
        """
        if self._romanize is None:
            return facts
        romanize = self._romanize
        keys = [
            k
            for k, v in facts.items()
            if (spec := ALL_FIELDS.get(k)) is not None
            and spec.kind in ("text", "place")
            and script_language(v) is not None
        ]
        if not keys:
            return facts

        async def one(key: str) -> tuple[str, str]:
            try:
                return key, await romanize(facts[key])
            except ArziError as exc:
                logger.warning("kept %s as heard: %s", key, exc)
                return key, facts[key]

        return {**facts, **dict(await asyncio.gather(*(one(k) for k in keys)))}

    @staticmethod
    def _run(
        c: IntakeController, tool: str, args: ToolIn, facts: dict[str, str]
    ) -> dict[str, object]:
        if isinstance(args, RecordFactsIn):
            result = c.record(args.issue, facts, args.story)
            if not result.get("error"):
                result = {**result, **c.without(args.without())}
            return {**result, "say": say_status(result)}
        if isinstance(args, ConfirmIn):
            result = c.confirm_reply(bool(args.correct), args.wrong())
            return {**result, "say": say_status(result)}
        if isinstance(args, UnknownIn):
            result = c.unknown(args.field or "")
            return {**result, "say": say_status(result)}
        if isinstance(args, CreateLetterIn):
            result = c.create_letter("en")  # the letter is always in English
            return {**result, "say": say_letter_created(result)}
        if isinstance(args, EditIn):
            # A written letter can be changed for as long as its call is open: the change goes
            # into this same letter, and the next call starts a new one.
            if c.letter is None:
                return {"applied": False, "say": say_letter("")}
            result = c.edit(_edit_from(args, facts))
            return {**result, "say": say_letter_edited(bool(result["applied"]))}
        text = c.letter.text() if c.letter else ""
        return {"letter_ready": c.letter is not None, "say": say_letter(text)}

    async def _save(self, oc: OpenCall) -> None:
        rec, c = oc.record, oc.controller
        rec.state = c.state
        rec.letter = c.letter.model_dump(mode="json") if c.letter else None
        rec.issue = c.state.issue.value if c.state.issue else rec.issue
        rec.updated_at = self._now()
        await self._store.save_call(rec)
        if _on_a_page(rec):
            self._hub.publish(rec.phone, self._payload(oc))

    @staticmethod
    def _payload(oc: OpenCall) -> dict[str, object]:
        return {
            **oc.controller.payload(),
            "call_id": oc.record.call_id,
            "ended": not oc.record.is_open,
        }

    async def payload(self, phone: str) -> dict[str, object] | None:
        """What the page shows for the caller's open call (None when there is none)."""
        normalized = normalize_caller(phone)
        if normalized is None:
            return None
        oc = await self._find_open(normalized)
        # A call to the phone line is for the company's portal, not for a page that anyone who
        # knows the number can open; a website call is shown on the page that made it.
        return self._payload(oc) if oc and _on_a_page(oc.record) else None

    async def start_web(self, phone: str) -> CallRecord:
        """Open a website call. Refused while the number has a call in progress."""
        normalized = normalize_caller(phone)
        if normalized is None:
            raise BadCallerError("web")
        async with self._locks[normalized]:
            oc = await self._find_open(normalized)
            if oc is not None:
                # A call active in the last two minutes belongs to someone else (another tab, or
                # a phone call): refuse. A quiet one is this person retrying: carry on with it.
                quiet = self._now() - oc.record.updated_at > timedelta(minutes=2)
                untouched = set(oc.record.state.fields) <= {"phone"} and not oc.record.letter
                # A phone call is never carried on from the website: anyone can type a number.
                if oc.record.channel == "phone" or not (quiet or untouched):
                    raise CallInProgressError(normalized)
            else:
                oc = await self._open_new(normalized, "web")
        self._hub.publish(normalized, self._payload(oc))
        return oc.record

    async def finish(self, inter: Interaction) -> bool:
        """Close the call a finished Sarvam interaction belongs to. False if already done."""
        phone = normalize_caller(inter.caller())
        if phone is None:
            logger.warning("finished interaction without a caller number: skipped")
            return False
        async with self._locks[phone]:
            for done in await self._store.calls_for(phone):
                if done.interaction_id == inter.interaction_id:
                    return False
            oc = await self._find_open(phone)
            reported = inter.channel()
            if oc is None:
                started = Interaction.utc(inter.start_datetime) or self._now()
                channel: Channel = reported or "web"
                rec = CallRecord(
                    phone=phone, channel=channel, started_at=started, updated_at=started
                )
                oc = OpenCall(rec, IntakeController(IntakeState()))
            rec = oc.record
            # A call is opened before Sarvam says where it came from (a tool request opens it
            # as a phone call); the finished interaction settles it, and with it the cost.
            if reported is not None:
                rec.channel = reported
            if self._company is not None:
                if rec.channel in ("phone", "web"):
                    rec.company = self._company.company_id
                elif rec.complaint_id is None:
                    rec.company = None
            seconds = round(inter.duration_in_seconds or 0)
            rec.ended_at = Interaction.utc(inter.end_datetime) or self._now()
            rec.seconds = seconds
            rec.cost = billed_cost(inter.usage_cost, inter.telephony_cost)
            rec.interaction_id = inter.interaction_id
            rec.transcript = inter.transcript()
            rec.language = LANGUAGE_CODES.get((inter.language_name or "").lower(), rec.language)
            rec.outcome = self._outcome(rec, inter)
            rec.issue = rec.issue or self._classified_issue(inter, rec.outcome)
            if rec.letter and rec.complaint_id is None:
                await self._register(oc)  # a letter on the helpline always reaches the company
            closed = await self._store.close_call(rec)
            self._open.pop(phone, None)
        if closed:
            cost = f"₹{rec.cost.total}" if rec.cost is not None else "no cost reported"
            logger.info("call %s closed: %ss, %s", rec.call_id, seconds, cost)
            if _on_a_page(rec):
                self._hub.publish(phone, {**_controller_for(rec).payload(), "ended": True})
        return closed

    @staticmethod
    def _classified_issue(inter: Interaction, outcome: Outcome | None) -> str | None:
        """The kind of complaint Sarvam classified from the transcript after the call.

        Used only when no tool recorded one (the tools never reached this server, or the call
        ended first), the same way the outcome falls back to Sarvam's ``call_outcome``. Sarvam is
        told to answer ``other`` when no complaint was described, so on a dropped call it means
        none.
        """
        said = str((inter.agent_variables or {}).get("issue_type") or "")
        if said not in {i.value for i in IssueType}:
            return None
        if said == IssueType.OTHER and outcome == "dropped":
            return None
        return said

    @staticmethod
    def _outcome(rec: CallRecord, inter: Interaction) -> Outcome:
        if rec.letter:
            return "letter_created"
        said = (inter.agent_variables or {}).get("call_outcome")
        if said in OUTCOMES:
            return said  # type: ignore[return-value]
        filled = [k for k, v in rec.state.fields.items() if k != "phone" and v.value is not None]
        return "details_collected" if filled else "dropped"
