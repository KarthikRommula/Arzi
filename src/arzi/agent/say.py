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
    "complaints_made": "you have already asked {v}",
    "phone": "the office can reach you on {v}",
    "pension_office": "your pension comes from {v}",
    "ppo_number": "your PPO number is {v}",
    "problem": "the problem is {v}",
    "since": "it has been happening since {v}",
    "scheme": "it's about the {v} scheme",
    "against": "the complaint is against {v}",
    "monthly_salary": "your salary is {v} a month",
    "agreed_salary": "the company agreed to pay you {v} a month",
    "paid_salary": "it pays you {v} a month",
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
    "complaints_made": "how many times you asked",
    "phone": "the phone number",
    "pension_office": "the pension office",
    "ppo_number": "the PPO number",
    "problem": "the problem",
    "since": "since when",
    "scheme": "the scheme",
    "against": "who it's against",
    "monthly_salary": "your monthly salary",
    "agreed_salary": "the salary the company agreed to pay you",
    "paid_salary": "the salary they pay you",
}

# Where a fact means something else for one kind of complaint, it is read back and named in
# those words ("they owe you" is wrong for a PF cut; "since" is the day someone was let go).
ISSUE_READ_BACK: dict[str, dict[str, str]] = {
    "fired_without_notice": {
        "employer": "you worked for {v}",
        "since": "you were asked to leave on {v}",
        "period": "you had worked there for {v}",
        "amount": "they still owe you {v}",
    },
    "pf_esi_not_deposited": {
        "scheme": "it's about your {v}",
        "period": "it has not been deposited for {v}",
        "amount": "{v} was cut from your salary each month",
    },
    "injury_at_work": {
        "employer": "you work for {v}",
        "since": "it happened on {v}",
        "problem": "{v}",
        "amount": "your medical costs are {v}",
    },
    "underpaid": {
        "problem": "about your pay: {v}",
        "period": "this has gone on for {v}",
        # worked out by Arzi: (agreed - paid) x months
        "amount": "that is {v} less in total",
    },
    "other": {"problem": "the problem is {v}", "against": "it is about {v}"},
}
ISSUE_FIELD_NAMES: dict[str, dict[str, str]] = {
    "pf_esi_not_deposited": {"scheme": "whether it's PF or ESI", "amount": "the monthly cut"},
    "fired_without_notice": {"since": "the day you were asked to leave"},
    "injury_at_work": {"since": "the day it happened", "problem": "what happened"},
}


_ONES = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
_TENS = ["_", "_", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
# Indian grouping, largest first: crore (10^7), lakh (10^5), thousand, hundred.
_UNITS = ((10_000_000, "crore"), (100_000, "lakh"), (1000, "thousand"), (100, "hundred"))


def _below_hundred(n: int) -> str:
    if n < 20:
        return _ONES[n]
    tens, ones = divmod(n, 10)
    return _TENS[tens] + (f"-{_ONES[ones]}" if ones else "")


def rupees_in_words(amount: int) -> str:
    """An amount in English words in the Indian system: 150000 -> "one lakh fifty thousand".

    The agent turns the reply into the caller's language itself; given digits such as
    "₹50,000" it once said "five thousand" in Telugu. Words leave it nothing to convert.
    """
    if amount < 100:
        return _below_hundred(amount)
    parts: list[str] = []
    rest = amount
    for size, name in _UNITS:
        count, rest = divmod(rest, size)
        if count:
            parts.append(f"{rupees_in_words(count)} {name}")
    if rest:
        parts.append(_below_hundred(rest))
    return " ".join(parts)


# Facts that are money, said in words when read back.
_MONEY = frozenset({"amount", "monthly_salary", "agreed_salary", "paid_salary"})


def spoken_value(field: str, value: object) -> str:
    """A value as a person would say it: amounts in words, grouped phone digits, units."""
    text = str(value)
    if field in _MONEY:
        digits = "".join(ch for ch in text if ch.isdigit())
        if digits and text.lstrip("₹").replace(",", "").isdigit():
            return f"{rupees_in_words(int(digits))} rupees ({text})"
        return text
    if field == "phone" and text.isdigit() and len(text) == 10:
        return f"{text[:5]} {text[5:]}"
    if field == "period" and text.isdigit():
        return "1 month" if text == "1" else f"{text} months"
    if field == "complaints_made" and text.isdigit():
        return "once" if text == "1" else f"{text} times"
    return text


def read_back(items: list[dict[str, object]], issue: object = None) -> str:
    """The details as two-clause sentences, worded for the kind of complaint, then one question."""
    worded = ISSUE_READ_BACK.get(str(issue), {})

    def clause(field: str, value: object) -> str:
        template = worded.get(field) or READ_BACK.get(field, field + " is {v}")
        return template.format(v=spoken_value(field, value))

    clauses = [clause(str(i["field"]), i["value"]) for i in items]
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
    if refused == "phone":
        return "The office will need a number to reach you. Which number should they call?"
    if refused:
        # A fact the complaint is about: explain why it is needed, then ask the same question.
        named = ISSUE_FIELD_NAMES.get(str(status.get("issue")), {})
        what = named.get(str(refused)) or FIELD_NAMES.get(str(refused), "that")
        ask = str(status.get("next_question_hint") or "")
        return f"I'll need {what} to write this letter. A rough answer is fine. {ask}".strip()
    if status.get("recheck") == "salary":
        # what they are paid was not less than what was agreed: misheard or swapped
        ask = str(status.get("next_question_hint") or "")
        return (
            "Sorry, I think I mixed up the two salaries: the pay they agreed should be more than "
            f"what they pay you. {ask}"
        ).strip()
    if status.get("ask_which"):
        return "No problem. Which part should I fix?"
    rejected = status.get("rejected") or []
    if isinstance(rejected, list) and rejected:
        what = FIELD_NAMES.get(str(rejected[0]), "that")
        return f"Sorry, I didn't quite catch {what}. Could you say it once more?"
    items = status.get("read_back") or []
    if isinstance(items, list) and items:
        return read_back(items, status.get("issue"))
    hint = status.get("next_question_hint")
    if hint:
        return str(hint)
    if status.get("complete") and not status.get("letter_ready"):
        # An instruction, not a sentence to speak: said aloud, the agent stopped talking and the
        # letter was only written when the caller asked for it.
        return "All details are confirmed. Call create_letter now, before you say anything."
    if not status.get("issue"):
        return "Please tell me what happened."
    return "Thank you. Is there anything else you'd like to add?"


def say_letter_created(result: dict[str, object]) -> str:
    """After the letter is written (or refused because details are still missing): the letter is
    ready, then one question; when the caller has nothing else, Arzi says goodbye and ends.

    The SMS line is the wording the product owner asked for; no SMS is sent yet. Where to submit
    the letter is still returned (``where_to_submit``) for the website, just not spoken.
    """
    if not result.get("letter_ready"):
        return say_status(result)
    return (
        "Your letter is ready. I have sent the letter to your number via SMS. "
        "Is there anything else you'd like to talk about?"
    )


def say_complaint_registered(spoken_id: str) -> str:
    """After a letter written on a company's helpline: its complaint number. The agent then asks
    the privacy question, word for word from its prompt, so nothing is said here about who can
    see it: that is the caller's choice. The SMS line is the same as on the website's calls."""
    return (
        "Your letter is ready. I have sent the letter to your number via SMS. "
        f"Your complaint number is {spoken_id}."
    )


def say_ask_identity(name: str) -> str:
    """The caller's number is on the company's employee list: check it is them on the line."""
    return f"Thank you. Before we go on, am I speaking with {name}?"


def say_identity(is_them: bool, name: str, status: dict[str, object]) -> str:
    """After the caller answers who they are: thanks, then the next question as usual."""
    first = name.split()[0] if is_them and name.split() else ""
    thanks = f"Thank you, {first}." if first else "No problem."
    return f"{thanks} {say_status(status)}"


def say_privacy(share: bool) -> str:
    """After the caller chose whether their name and details may be shared."""
    if share:
        return (
            "Thank you. The support team will see your name with your complaint. "
            "Is there anything else you'd like to talk about?"
        )
    return (
        "Thank you. Your name and details will be kept private. "
        "Is there anything else you'd like to talk about?"
    )


def say_letter_edited(applied: bool) -> str:
    """After a change to the written letter: it is made (and the same letter now has it), or it
    did not take and the caller is asked to say the new value once more."""
    if applied:
        return "Done, I have changed that in your letter. Is there anything else?"
    return "Sorry, I could not make that change. Could you say the new detail once more?"


def say_letter(letter_text: str) -> str:
    """The letter read aloud; a written letter is final, so no change is offered."""
    if not letter_text:
        return "I haven't written the letter yet. Shall I write it now?"
    return (
        f"Here's your letter. {letter_text} That's the whole letter. "
        "It's saved under your phone number."
    )
