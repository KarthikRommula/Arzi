"""Calls in progress: every tool request is routed to the caller's open call by phone number.

One open call per number. A request for a number with no open call (or one idle for longer than
``open_call_minutes``) starts a new complaint. Each change is written through to the store and
pushed to any page watching that number. Calls are closed from Sarvam's analytics list.
"""

import asyncio
import logging
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from pydantic import ValidationError

from arzi.agent.controller import IntakeController
from arzi.agent.say import say_edit, say_letter, say_letter_created, say_status
from arzi.agent.tools import (
    TOOLS,
    ConfirmIn,
    CreateLetterIn,
    EditIn,
    RecordFactsIn,
    ToolIn,
    UnknownIn,
)
from arzi.calls.live import LiveHub
from arzi.calls.models import CallRecord, Channel, Outcome, call_cost
from arzi.calls.phone import local_digits, normalize_caller
from arzi.calls.sarvam import Interaction
from arzi.calls.store import CallStore
from arzi.core.config import Settings
from arzi.core.exceptions import ArziError
from arzi.domain.edits import Edit
from arzi.domain.intake import IntakeState
from arzi.domain.letter import Letter

logger = logging.getLogger(__name__)

OUTCOMES: tuple[Outcome, ...] = ("letter_created", "details_collected", "dropped")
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
    ) -> None:
        self._settings = settings
        self._store = store
        self._hub = hub
        self._now = clock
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
        async with self._locks[phone]:
            oc = await self._find_open(phone) or await self._open_new(phone, "phone")
            result = self._run(oc.controller, tool, args)
            await self._save(oc)
        return result

    @staticmethod
    def _run(c: IntakeController, tool: str, args: ToolIn) -> dict[str, object]:
        if isinstance(args, RecordFactsIn):
            result = c.record(args.issue, args.facts(), args.story)
            return {**result, "say": say_status(result)}
        if isinstance(args, ConfirmIn):
            result = c.confirm_reply(bool(args.correct), args.wrong())
            return {**result, "say": say_status(result)}
        if isinstance(args, UnknownIn):
            result = c.unknown(args.field or "")
            return {**result, "say": say_status(result)}
        if isinstance(args, CreateLetterIn):
            result = c.create_letter(args.letter_language)
            return {**result, "say": say_letter_created(result)}
        if isinstance(args, EditIn):
            return CallService._edit(c, args)
        text = c.letter.text() if c.letter else ""
        return {"letter_ready": c.letter is not None, "say": say_letter(text)}

    @staticmethod
    def _edit(c: IntakeController, args: EditIn) -> dict[str, object]:
        if c.letter is None:
            return {"applied": False, "say": say_letter("")}
        kinds = ("set_field", "add_sentence", "remove_paragraph", "set_letter_language")
        if args.kind not in kinds:
            return {"applied": False, "say": say_edit({"applied": False})}
        index = args.paragraph_number - 1 if args.paragraph_number else None
        edit = Edit(
            kind=args.kind,  # type: ignore[arg-type]
            field=args.field,
            value=args.value,
            paragraph_index=index,
            text=args.text,
        )
        result = c.edit(edit)
        return {"applied": result["applied"], "say": say_edit(result)}

    async def _save(self, oc: OpenCall) -> None:
        rec, c = oc.record, oc.controller
        rec.state = c.state
        rec.letter = c.letter.model_dump(mode="json") if c.letter else None
        rec.issue = c.state.issue.value if c.state.issue else rec.issue
        rec.updated_at = self._now()
        await self._store.save_call(rec)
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
        return self._payload(oc) if oc else None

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
                if not (quiet or untouched):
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
            if oc is None:
                started = Interaction.utc(inter.start_datetime) or self._now()
                provider = (inter.channel_provider or "").upper()
                channel: Channel = "phone" if provider not in ("", "UNKNOWN") else "web"
                rec = CallRecord(
                    phone=phone, channel=channel, started_at=started, updated_at=started
                )
                oc = OpenCall(rec, IntakeController(IntakeState()))
            rec = oc.record
            seconds = round(inter.duration_in_seconds or 0)
            rec.ended_at = Interaction.utc(inter.end_datetime) or self._now()
            rec.seconds = seconds
            rec.cost = call_cost(seconds, rec.channel, self._settings)
            rec.interaction_id = inter.interaction_id
            rec.transcript = inter.transcript()
            rec.language = LANGUAGE_CODES.get((inter.language_name or "").lower(), rec.language)
            rec.outcome = self._outcome(rec, inter)
            closed = await self._store.close_call(rec)
            self._open.pop(phone, None)
        if closed:
            logger.info("call %s closed: %ss, ₹%s", rec.call_id, seconds, rec.cost.total)
            self._hub.publish(phone, {**_controller_for(rec).payload(), "ended": True})
        return closed

    @staticmethod
    def _outcome(rec: CallRecord, inter: Interaction) -> Outcome:
        if rec.letter:
            return "letter_created"
        said = (inter.agent_variables or {}).get("call_outcome")
        if said in OUTCOMES:
            return said  # type: ignore[return-value]
        filled = [k for k, v in rec.state.fields.items() if k != "phone" and v.value is not None]
        return "details_collected" if filled else "dropped"
