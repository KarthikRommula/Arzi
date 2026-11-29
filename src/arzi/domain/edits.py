"""Changes to a drafted letter.

The live agent's model turns a spoken request into an ``Edit``; ``apply_edit`` applies it.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel

from arzi.domain.intake import IntakeState, apply_facts
from arzi.domain.letter import Letter, build_letter

EditKind = Literal["set_field", "add_sentence", "remove_paragraph", "set_letter_language"]


class Edit(BaseModel):
    """One requested change to the letter."""

    kind: EditKind
    field: str | None = None
    value: str | None = None
    paragraph_index: int | None = None
    text: str | None = None


def apply_edit(state: IntakeState, edit: Edit, today: date) -> tuple[IntakeState, Letter]:
    """Apply one edit and rebuild the letter. Everything the edit does not name is kept."""
    new = state.model_copy(deep=True)
    if edit.kind == "set_field" and edit.field and edit.value:
        # The user stated this value directly as a correction, so it counts as checked.
        new = apply_facts(new, {edit.field: edit.value}, from_speech=False)
    elif edit.kind == "add_sentence" and edit.text and edit.text.strip():
        new.extra_sentences.append(edit.text.strip())
    elif edit.kind == "remove_paragraph" and edit.paragraph_index is not None:
        current = build_letter(new, today).paragraphs
        if 0 <= edit.paragraph_index < len(current):
            new.removed_paragraphs.append(current[edit.paragraph_index].id)
    elif edit.kind == "set_letter_language" and edit.value in ("en", "hi"):
        new.letter_language = edit.value  # type: ignore[assignment]
    return new, build_letter(new, today)
