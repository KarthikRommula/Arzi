"""The voice agent's single source of truth for one conversation.

The model calls tools; each tool calls a method here. Methods return compact facts for the
model to phrase (never sentences), and ``payload()`` is what the page renders.
"""

from collections.abc import Callable
from datetime import date

from arzi.domain.edits import Edit, apply_edit
from arzi.domain.intake import (
    IntakeState,
    apply_facts,
    can_skip,
    confirm,
    is_complete,
    mark_unknown,
    next_field,
    pending_confirmations,
)
from arzi.domain.issues import IssueType, fields_for
from arzi.domain.letter import Letter, build_letter, display_value
from arzi.domain.prompts import WHERE_TO_SUBMIT, question_for


class IntakeController:
    """Owns the intake state and the letter for one live session."""

    def __init__(self, state: IntakeState, today: Callable[[], date] = date.today) -> None:
        self.state = state
        self.letter: Letter | None = None
        self.translation: dict[str, object] | None = None
        self.selected_paragraph: int | None = None
        self._today = today

    def status(self, rejected: list[str] | None = None) -> dict[str, object]:
        """What the model needs to decide its next line.

        Facts are not read back one by one: ``read_back`` stays empty until nothing required
        is missing, then holds every unconfirmed fact for one spoken summary and one yes.
        """
        nxt = next_field(self.state)
        read_back = (
            []
            if nxt
            else [
                {"field": k, "value": display_value(k, self.state.fields[k].value)}
                for k in pending_confirmations(self.state)
            ]
        )
        return {
            "issue": self.state.issue.value if self.state.issue else None,
            "read_back": read_back,
            "next_field": nxt,
            "next_question_hint": question_for(nxt, self.state.language) if nxt else None,
            "complete": is_complete(self.state),
            "rejected": rejected or [],
            "letter_ready": self.letter is not None,
        }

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
        ]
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
        wrong = [f for f in wrong_fields if f in pending]
        if not wrong:
            return {**self.status(), "ask_which": True}
        return self.confirm(wrong, correct=False)

    def prefill_phone(self, digits10: str) -> None:
        """Use the caller's own number as the contact number; it is read back like any fact."""
        if "phone" not in self.state.fields:
            self.state = apply_facts(self.state, {"phone": digits10}, from_speech=True)

    def unknown(self, field: str) -> dict[str, object]:
        """The user does not know or wants to skip this fact (refused for name and phone)."""
        if not can_skip(self.state, field):
            return {
                **self.status(),
                "refused": field,
                "hint": "This is needed to identify them on the letter. Gently explain that and "
                "ask again; for a phone, any number where they can be reached is fine.",
            }
        self.state = mark_unknown(self.state, field)
        return self.status()

    def create_letter(self, letter_language: str = "en") -> dict[str, object]:
        """Draft the letter, but only once the user has said yes to the summary."""
        if not is_complete(self.state):
            return {"letter_ready": False, **self.status()}
        if letter_language in ("en", "hi"):
            self.state.letter_language = letter_language  # type: ignore[assignment]
        self.letter = build_letter(self.state, self._today())
        self.translation = None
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
        if applied:
            self.translation = None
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
            "translation": self.translation,
            "ui": self.ui(),
        }
