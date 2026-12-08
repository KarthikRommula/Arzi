"""What Arzi says after each tool, written the way a kind person at a help desk talks.

Sarvam's platform speaks it in the caller's language. Lines are short, use everyday words, and
end with the one thing the caller should answer next. Details are read back as sentences, never
as a form ("Name: …"), and phone numbers are grouped the way people say them.
"""

# How each fact is said when the details are read back ({v} is the value).
READ_BACK: dict[str, str] = {
    "name": "your name is {v}",
    "employer": "you worked for {v}",
    "employee_id": "your employee ID is {v}",
    "amount": "they owe you {v}",
    "period": "it has been {v}",
    "location": "you live in {v}",
    "work_type": "you worked as {v}",
    "addressee": "the letter goes to {v}",
    "complaints_made": "you have already asked {v}",
    "phone": "the office can reach you on {v}",
    "pension_office": "your pension comes from {v}",
    "ppo_number": "your PPO number is {v}",
    "consumer_number": "your consumer number is {v}",
    "problem": "the problem is {v}",
    "since": "it has been happening since {v}",
    "scheme": "it's about the {v} scheme",
    "service": "it's about {v}",
    "against": "the complaint is against {v}",
}

# How a fact is named when it has to be asked again.
FIELD_NAMES: dict[str, str] = {
    "name": "your name",
    "employer": "the employer's name",
    "employee_id": "the employee ID",
    "amount": "the amount",
    "period": "how many months",
    "location": "where you live",
    "work_type": "the kind of work",
    "addressee": "who the letter goes to",
    "complaints_made": "how many times you asked",
    "phone": "the phone number",
    "pension_office": "the pension office",
    "ppo_number": "the PPO number",
    "consumer_number": "the consumer number",
    "problem": "the problem",
    "since": "since when",
    "scheme": "the scheme",
    "service": "the service",
    "against": "who it's against",
}


def spoken_value(field: str, value: object) -> str:
    """A value as a person would say it: grouped phone digits, months and times with units."""
    text = str(value)
    if field == "phone" and text.isdigit() and len(text) == 10:
        return f"{text[:5]} {text[5:]}"
    if field == "period" and text.isdigit():
        return "1 month" if text == "1" else f"{text} months"
    if field == "complaints_made" and text.isdigit():
        return "once" if text == "1" else f"{text} times"
    return text


def read_back(items: list[dict[str, object]]) -> str:
    """The details as two-clause sentences, then one question."""
    clauses = [
        READ_BACK.get(str(i["field"]), str(i["field"]) + " is {v}").format(
            v=spoken_value(str(i["field"]), i["value"])
        )
        for i in items
    ]
    sentences = []
    for n in range(0, len(clauses), 2):
        pair = " and ".join(clauses[n : n + 2])
        sentences.append(pair[0].upper() + pair[1:] + ".")
    return "Let me check I have this right. " + " ".join(sentences) + " Is that all correct?"


def say_status(status: dict[str, object]) -> str:
    """What to say after facts are recorded, confirmed or skipped."""
    if status.get("error"):
        return "Sorry, I didn't quite follow. Could you tell me what happened?"
    refused = status.get("refused")
    if refused == "name":
        return "I'll need your name for the letter. What's your full name?"
    if refused:
        return "The office will need a number to reach you. Which number should they call?"
    if status.get("ask_which"):
        return "No problem. Which part should I fix?"
    rejected = status.get("rejected") or []
    if isinstance(rejected, list) and rejected:
        what = FIELD_NAMES.get(str(rejected[0]), "that")
        return f"Sorry, I didn't quite catch {what}. Could you say it once more?"
    items = status.get("read_back") or []
    if isinstance(items, list) and items:
        return read_back(items)
    hint = status.get("next_question_hint")
    if hint:
        return str(hint)
    if status.get("complete") and not status.get("letter_ready"):
        return "Thank you, that's everything I need. Shall I write your letter now?"
    if not status.get("issue"):
        return "Please tell me what happened."
    return "Thank you. Is there anything else you'd like to add?"


def say_letter_created(result: dict[str, object]) -> str:
    """After the letter is written (or refused because details are still missing)."""
    if not result.get("letter_ready"):
        return say_status(result)
    where = str(result.get("where_to_submit") or "")
    return f"Your letter is ready. {where} Would you like me to read it to you?"


def say_edit(result: dict[str, object]) -> str:
    """After a change to the letter."""
    if result.get("applied"):
        return "Done, I've made that change. Is there anything else you'd like to change?"
    return "Sorry, that didn't change anything. Could you tell me the new detail once more?"


def say_letter(letter_text: str) -> str:
    """The letter read aloud, followed by the next question."""
    if not letter_text:
        return "I haven't written the letter yet. Shall I write it now?"
    return (
        f"Here's your letter. {letter_text} That's the whole letter. "
        "Would you like to change anything?"
    )
