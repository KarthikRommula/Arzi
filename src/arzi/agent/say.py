"""The sentence Arzi says after each tool, in plain spoken English.

Sarvam's platform speaks it in the caller's language. Each reply is short and ends with the one
question the caller should answer next, so the conversation keeps moving.
"""

FIELD_LABELS: dict[str, str] = {
    "name": "Name",
    "employer": "Employer",
    "employee_id": "Employee ID",
    "amount": "Amount due",
    "period": "Months unpaid",
    "location": "Place",
    "work_type": "Work",
    "addressee": "Letter to",
    "complaints_made": "Times already asked",
    "phone": "Phone number",
    "pension_office": "Pension office",
    "ppo_number": "PPO number",
    "consumer_number": "Consumer number",
    "problem": "Problem",
    "since": "Since",
    "scheme": "Scheme",
    "service": "Service",
    "against": "Against",
}


def label(field: str) -> str:
    """The spoken name of a fact."""
    return FIELD_LABELS.get(field, field.replace("_", " ").capitalize())


def _spoken_value(field: str, value: object) -> str:
    text = str(value)
    if field == "phone" and text.isdigit():
        return " ".join(text)  # digits one by one, as people read a number back
    return text


def say_status(status: dict[str, object]) -> str:
    """What to say after facts are recorded, confirmed or skipped."""
    if status.get("error"):
        return "Sorry, I did not understand what the complaint is about. What happened?"
    refused = status.get("refused")
    if refused == "name":
        return "Your name must be on the letter. What is your full name?"
    if refused:
        return "A phone number is needed so the office can reach you. Which number can they call?"
    if status.get("ask_which"):
        return "Which detail is wrong?"
    rejected = status.get("rejected") or []
    if isinstance(rejected, list) and rejected:
        what = label(str(rejected[0])).lower()
        return f"Sorry, I could not understand the {what}. Please say it again."
    read_back = status.get("read_back") or []
    if isinstance(read_back, list) and read_back:
        parts = [
            f"{label(i['field'])}: {_spoken_value(i['field'], i['value'])}." for i in read_back
        ]
        return "Let me read back what I have. " + " ".join(parts) + " Is all of this correct?"
    hint = status.get("next_question_hint")
    if hint:
        return str(hint)
    if status.get("complete") and not status.get("letter_ready"):
        return "Thank you, all your details are confirmed. Shall I write your letter now?"
    if not status.get("issue"):
        return "Please tell me what happened."
    return "Thank you. Is there anything else you want to add?"


def say_letter_created(result: dict[str, object]) -> str:
    """After the letter is written (or refused because details are still missing)."""
    if not result.get("letter_ready"):
        return say_status(result)
    where = str(result.get("where_to_submit") or "")
    return (
        f"Your letter is ready. {where} Shall I read it to you, or do you want to change anything?"
    )


def say_edit(result: dict[str, object]) -> str:
    """After a change to the letter."""
    if result.get("applied"):
        return "Done, I have changed the letter. Is there anything else to change?"
    return "Nothing changed. Please tell me the new detail again, clearly."


def say_letter(letter_text: str) -> str:
    """The letter read aloud, followed by the next question."""
    if not letter_text:
        return "The letter is not written yet. Shall I write it now?"
    return (
        f"Here is your letter. {letter_text} That is the whole letter. "
        "Do you want to change anything?"
    )
