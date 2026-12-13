"""The voice agent's single source of truth for one conversation.

The model calls tools; each tool calls a method here. Methods return compact facts for the
model to phrase (never sentences), and ``payload()`` is what the page renders.
"""

from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone

from arzi.domain.edits import Edit, apply_edit
from arzi.domain.intake import (
    IntakeState,
    amount_is_derived,
    apply_facts,
    can_skip,
    confirm,
    is_complete,
    mark_unknown,
    next_field,
    no_shortfall,
    pending_confirmations,
    salary_inputs,
)
from arzi.domain.issues import IssueType, fields_for
from arzi.domain.letter import Letter, build_letter, display_value
from arzi.domain.prompts import WHERE_TO_SUBMIT, question_for

_INDIA = timezone(timedelta(hours=5, minutes=30))


def _india_today() -> date:
    """The letter's date is today's date in India, not the server's (UTC) date."""
    return datetime.now(_INDIA).date()


class IntakeController:
    """Owns the intake state and the letter for one live session."""

    def __init__(self, state: IntakeState, today: Callable[[], date] = _india_today) -> None:
        self.state = state
        self.letter: Letter | None = None
        self.selected_paragraph: int | None = None
        self._today = today

    def status(self, rejected: list[str] | None = None) -> dict[str, object]:
        """What the model needs to decide its next line.

        Facts are not read back one by one: ``read_back`` stays empty until nothing required
        is missing, then holds every unconfirmed fact for one spoken summary and one yes.
        """
        nxt = next_field(self.state)
        pending = [] if nxt else pending_confirmations(self.state)
        read_back = [
            {"field": k, "value": display_value(k, self.state.fields[k].value)}
            for k in ([*self._context(), *pending] if pending else [])
        ]
        return {
            "issue": self.state.issue.value if self.state.issue else None,
            "read_back": read_back,
            "next_field": nxt,
            "next_question_hint": question_for(nxt, self.state.language, self.state.issue)
            if nxt
            else None,
            "complete": is_complete(self.state),
            "rejected": rejected or [],
            "letter_ready": self.letter is not None,
        }

    def _context(self) -> list[str]:
        """Facts on record that the read-back says first, though they need no yes: the
        helpline's company. Left out, the agent took it as missing and asked for it itself (live
        call, 13 December)."""
        wanted = {s.key for s in fields_for(self.state.issue)}
        fv = self.state.fields.get("employer")
        on_record = fv is not None and fv.status == "on_record"
        return ["employer"] if on_record and "employer" in wanted else []

    def record(
        self, issue: str | None, facts: dict[str, str], story: str | None = None
    ) -> dict[str, object]:
        """Store the issue type and any facts the user mentioned."""
        if issue:
            try:
                self.state.issue = IssueType(issue)
            except ValueError:
                return {"error": f"unknown issue type {issue!r}", "allowed": list(IssueType)}
        if story:
            self.state.story = f"{self.state.story} {story}".strip()
        clean = {k: v for k, v in facts.items() if v not in (None, "")}
        before = self.state
        self.state = apply_facts(self.state, clean, from_speech=True)
        allowed = {s.key for s in fields_for(self.state.issue)}
        rejected = [
            k
            for k, v in clean.items()
            if k in allowed
            and (self.state.fields.get(k) is None or self.state.fields[k].value is None)
            and before.fields.get(k) is None
            # an amount Arzi works out itself is not missed when the model sends one
            and not (k == "amount" and amount_is_derived(self.state))
        ]
        if no_shortfall(self.state):
            # paid is not less than agreed: misheard or swapped, so both are asked again
            for key in ("agreed_salary", "paid_salary"):
                self.state.fields.pop(key, None)
            self._refresh_letter()
            return {**self.status(rejected), "recheck": "salary"}
        self._refresh_letter()
        return self.status(rejected)

    def confirm(self, fields: list[str], *, correct: bool) -> dict[str, object]:
        """Apply the user's yes or no to facts that were read back."""
        for key in fields:
            self.state = confirm(self.state, key, ok=correct)
        self._refresh_letter()
        return self.status()

    def confirm_reply(self, correct: bool, wrong_fields: list[str]) -> dict[str, object]:
        """The caller's answer to the read-back summary.

        Yes confirms every detail read back. No clears only the details the caller named as
        wrong (they are asked again); a bare no changes nothing and asks which detail is wrong.
        """
        pending = pending_confirmations(self.state)
        if correct:
            return self.confirm(pending, correct=True)
        # a company read back from the record may be named wrong too: it is then asked
        wrong = [f for f in wrong_fields if f in pending or f in self._context()]
        if "amount" in wrong:
            # a worked-out total is only wrong if a salary it came from is: ask those again,
            # cleared first so the total is not worked out again from them in between
            inputs = salary_inputs(self.state)
            wrong = [*inputs, *(f for f in wrong if f not in inputs)]
        if not wrong:
            return {**self.status(), "ask_which": True}
        return self.confirm(wrong, correct=False)

    def prefill_phone(self, digits10: str) -> None:
        """Use the caller's own number as the contact number. It came with the call, not from
        speech, so it is never asked and never read back."""
        if "phone" not in self.state.fields:
            self.state = apply_facts(self.state, {"phone": digits10}, from_speech=False)

    def prefill_employer(self, name: str) -> None:
        """The company whose helpline was called: not asked. If the caller names another one, it
        replaces this and is read back like any other detail. It is on record, not confirmed:
        the caller never said it."""
        self.state = apply_facts(self.state, {"employer": name}, from_speech=False, on_record=True)

    def prefill_employee(self, name: str, employee_id: str, address: str = "") -> None:
        """The caller said they are this employee from the company's list: their name, ID and
        address come from the list, so they are not asked and not read back. With no address on
        the list, where they live is still asked."""
        known: dict[str, str | int] = {"name": name, "employee_id": employee_id}
        if address:
            known["location"] = address
        self.state = apply_facts(self.state, known, from_speech=False, on_record=True)
        self._refresh_letter()

    def skip_employee_id(self) -> None:
        """A caller on a company's helpline who is not on its employee list: staff check who they
        are, so they are not asked for an employee ID (contract workers mostly have none)."""
        if "employee_id" not in self.state.fields:
            self.state = mark_unknown(self.state, "employee_id")

    def unknown(self, field: str) -> dict[str, object]:
        """The user does not know or wants to skip this fact. Refused for the facts the letter
        cannot do without: the name and phone, and what the complaint is about."""
        if not can_skip(self.state, field):
            return {
                **self.status(),
                "refused": field,
                # ask again for this same fact, not whichever one happens to be next
                "next_question_hint": question_for(field, self.state.language, self.state.issue),
                "hint": "The letter cannot be written without this. Gently explain that and ask "
                "again; a rough answer is fine (about how much, about how long).",
            }
        self.state = mark_unknown(self.state, field)
        return self.status()

    def without(self, fields: list[str]) -> dict[str, object]:
        """Skip the facts the caller said they do not have, if they may be skipped and nothing
        is known for them yet."""
        wanted = {s.key for s in fields_for(self.state.issue)}
        for key in fields:
            if key in wanted and key not in self.state.fields and can_skip(self.state, key):
                self.state = mark_unknown(self.state, key)
        status = self.status()
        status.pop("rejected")  # what was not understood is still said by ``record``
        return status

    def create_letter(self, letter_language: str = "en") -> dict[str, object]:
        """Draft the letter, but only once the user has said yes to the summary."""
        if not is_complete(self.state):
            return {"letter_ready": False, **self.status()}
        if letter_language in ("en", "hi"):
            self.state.letter_language = letter_language  # type: ignore[assignment]
        self.letter = build_letter(self.state, self._today())
        return {
            "letter_ready": True,
            "paragraphs": len(self.letter.paragraphs),
            "where_to_submit": self.where_to_submit(),
        }

    def where_to_submit(self) -> str:
        """Where this kind of complaint is handed in (empty before the issue is known)."""
        return WHERE_TO_SUBMIT[self.state.issue] if self.state.issue else ""

    def edit(self, edit: Edit) -> dict[str, object]:
        """Apply one change to the letter."""
        if edit.kind == "remove_paragraph" and edit.paragraph_index is None:
            edit = edit.model_copy(update={"paragraph_index": self.selected_paragraph})
        before = self.letter.text() if self.letter else ""
        self.state, self.letter = apply_edit(self.state, edit, self._today())
        applied = self.letter.text() != before
        result: dict[str, object] = {"applied": applied, "letter": self.letter.text()}
        if not applied:
            result["hint"] = "Nothing changed. Ask the user to say the new value again clearly."
        return result

    def _refresh_letter(self) -> None:
        if self.letter is not None:
            self.letter = build_letter(self.state, self._today())

    def ui(self) -> dict[str, object]:
        """Which screen the page should show."""
        pending = pending_confirmations(self.state)
        if pending:
            return {"confirm": pending}
        if self.letter is not None:
            return {"ready": True}
        nxt = next_field(self.state)
        return {"ask": nxt} if nxt else {"complete": True}

    def payload(self) -> dict[str, object]:
        """Everything the page renders, JSON-ready."""
        letter = None
        if self.letter is not None:
            letter = self.letter.model_dump(mode="json")
            letter["where_to_submit"] = self.where_to_submit()
        return {
            "state": self.state.model_dump(mode="json"),
            "letter": letter,
            "ui": self.ui(),
        }
