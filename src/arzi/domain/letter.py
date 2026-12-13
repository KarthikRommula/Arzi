"""Build the formal letter from collected facts only.

Every sentence is assembled from facts the user gave (filled or confirmed). A fact that is
missing or unknown removes its clause rather than inserting a placeholder, so the letter never
claims something the user did not say.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel

from arzi.domain.intake import IntakeState, Value, known_facts
from arzi.domain.issues import IssueType

Lang = Literal["en", "hi"]


class Paragraph(BaseModel):
    """A paragraph with a stable id, so edits survive a rebuild."""

    id: str
    text: str


class Letter(BaseModel):
    """A formal complaint, ready to show, read aloud and print."""

    language: str
    to_lines: list[str]
    date: str
    subject: str
    salutation: str
    paragraphs: list[Paragraph]
    closing: list[str]

    def text(self) -> str:
        """The whole letter as plain text."""
        parts = [
            "\n".join(self.to_lines),
            self.date,
            self.subject,
            self.salutation,
            *[p.text for p in self.paragraphs],
            "\n".join(self.closing),
        ]
        return "\n\n".join(p for p in parts if p)


def format_inr(amount: int) -> str:
    """Format rupees with Indian digit grouping: 150000 -> "1,50,000"."""
    digits = str(int(amount))
    if len(digits) <= 3:
        return digits
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups) + "," + tail


# Facts that are money: shown and read back as rupees.
MONEY_FIELDS = frozenset({"amount", "monthly_salary", "agreed_salary", "paid_salary"})


def display_value(key: str, value: object) -> str:
    """How a value is read back or shown, e.g. ₹45,000 for amounts."""
    if key in MONEY_FIELDS and isinstance(value, int):
        return f"₹{format_inr(value)}"
    return str(value)


def _rupees(f: dict[str, Value], key: str) -> str | None:
    value = f.get(key)
    return f"₹{format_inr(value)}" if isinstance(value, int) else None


SUBJECTS: dict[Lang, dict[IssueType, str]] = {
    "en": {
        IssueType.UNPAID_WAGES: "Subject: Complaint regarding non-payment of wages",
        IssueType.FIRED_WITHOUT_NOTICE: "Subject: Complaint regarding termination without notice",
        IssueType.PF_ESI_NOT_DEPOSITED: "Subject: Complaint regarding PF/ESI contributions not "
        "deposited",
        IssueType.INJURY_AT_WORK: "Subject: Complaint regarding injury at work and compensation",
        IssueType.UNDERPAID: "Subject: Complaint regarding underpayment of wages",
        IssueType.PENSION_DELAY: "Subject: Complaint regarding delay in pension payment",
        IssueType.OTHER: "Subject: Complaint regarding a problem at work",
    },
    "hi": {
        IssueType.UNPAID_WAGES: "विषय: मजदूरी का भुगतान न होने के संबंध में शिकायत",
        IssueType.FIRED_WITHOUT_NOTICE: "विषय: बिना सूचना के काम से निकाले जाने के संबंध में शिकायत",
        IssueType.PF_ESI_NOT_DEPOSITED: "विषय: पीएफ/ईएसआई अंशदान जमा न होने के संबंध में शिकायत",
        IssueType.INJURY_AT_WORK: "विषय: काम के दौरान चोट और मुआवज़े के संबंध में शिकायत",
        IssueType.UNDERPAID: "विषय: कम मजदूरी दिए जाने के संबंध में शिकायत",
        IssueType.PENSION_DELAY: "विषय: पेंशन भुगतान में देरी के संबंध में शिकायत",
        IssueType.OTHER: "विषय: काम से जुड़ी समस्या के संबंध में शिकायत",
    },
}

REQUESTS: dict[Lang, dict[IssueType, str]] = {
    "en": {
        IssueType.UNPAID_WAGES: "I humbly request you to look into this matter and help me "
        "receive my pending wages at the earliest.",
        IssueType.FIRED_WITHOUT_NOTICE: "I humbly request you to look into this matter and help "
        "me receive my pending dues and the compensation I am entitled to.",
        IssueType.PF_ESI_NOT_DEPOSITED: "I humbly request you to look into this matter and "
        "ensure that my contributions are deposited into my account at the earliest.",
        IssueType.INJURY_AT_WORK: "I humbly request you to look into this matter and help me "
        "receive my medical expenses and the compensation due to me.",
        IssueType.UNDERPAID: "I humbly request you to look into this matter and help me receive "
        "the full wages due to me.",
        IssueType.PENSION_DELAY: "I humbly request you to look into this matter and release "
        "my pending pension at the earliest.",
        IssueType.OTHER: "I humbly request you to look into this matter and take the "
        "necessary action at the earliest.",
    },
    "hi": {
        IssueType.UNPAID_WAGES: "अतः आपसे विनम्र निवेदन है कि इस मामले की जाँच कर मुझे मेरी "
        "बकाया मजदूरी शीघ्र दिलाने की कृपा करें।",
        IssueType.FIRED_WITHOUT_NOTICE: "अतः आपसे विनम्र निवेदन है कि मुझे मेरा बकाया और उचित "
        "मुआवज़ा दिलाने की कृपा करें।",
        IssueType.PF_ESI_NOT_DEPOSITED: "अतः आपसे विनम्र निवेदन है कि मेरा अंशदान शीघ्र मेरे "
        "खाते में जमा करवाने की कृपा करें।",
        IssueType.INJURY_AT_WORK: "अतः आपसे विनम्र निवेदन है कि मुझे इलाज का खर्च और उचित "
        "मुआवज़ा दिलाने की कृपा करें।",
        IssueType.UNDERPAID: "अतः आपसे विनम्र निवेदन है कि मुझे मेरी पूरी मजदूरी दिलाने की कृपा करें।",
        IssueType.PENSION_DELAY: "अतः आपसे विनम्र निवेदन है कि इस मामले की जाँच कर मेरी "
        "बकाया पेंशन शीघ्र जारी करने की कृपा करें।",
        IssueType.OTHER: "अतः आपसे विनम्र निवेदन है कि इस मामले में शीघ्र आवश्यक कार्रवाई करने की कृपा करें।",
    },
}


def _intro_en(issue: IssueType, f: dict[str, Value]) -> str:
    who = f"I, {f['name']}," if "name" in f else "I"
    where = f" a resident of {f['location']}," if "location" in f else ""
    lead = f"{who}{where} wish to bring the following matter to your kind notice."
    employer = str(f.get("employer", "my employer"))
    span = f" for {f['period']} months" if "period" in f else ""
    if issue is IssueType.UNPAID_WAGES:
        by = f" by my employer, {f['employer']}" if "employer" in f else " by my employer"
        work = f", where I worked as {f['work_type']}" if "work_type" in f else ""
        monthly = _rupees(f, "monthly_salary")
        wages = f"my wages of {monthly} a month" if monthly else "my wages"
        return f"{lead} I have not been paid {wages}{span}{by}{work}."
    if issue is IssueType.FIRED_WITHOUT_NOTICE:
        when = f" on {f['since']}" if "since" in f else ""
        worked = f", after working there for {f['period']} months" if "period" in f else ""
        return f"{lead} I was removed from my job at {employer}{when} without any notice{worked}."
    if issue is IssueType.PF_ESI_NOT_DEPOSITED:
        scheme = str(f.get("scheme", "PF/ESI"))
        each = (
            f" of ₹{format_inr(f['amount'])} every month"
            if isinstance(f.get("amount"), int)
            else ""
        )
        return (
            f"{lead} My employer, {employer}, has deducted my {scheme} contribution{each}{span} "
            "from my salary, but has not deposited it."
        )
    if issue is IssueType.INJURY_AT_WORK:
        when = f"On {f['since']}, while" if "since" in f else "While"
        what = f": {f['problem']}" if "problem" in f else ""
        return (
            f"{lead} {when} working at {employer}, I was injured{what}. I have not received "
            "proper treatment or compensation from my employer."
        )
    if issue is IssueType.UNDERPAID:
        what = f" {f['problem']}." if "problem" in f else ""
        agreed, paid = _rupees(f, "agreed_salary"), _rupees(f, "paid_salary")
        if agreed and paid:
            return (
                f"{lead} My employer, {employer}, agreed to pay me {agreed} a month but has paid "
                f"me only {paid} a month{span}.{what}"
            )
        what = f": {f['problem']}" if "problem" in f else ""
        return f"{lead} My employer, {employer}, has paid me less than what is due{span}{what}."
    if issue is IssueType.PENSION_DELAY:
        office = f" from {f['pension_office']}" if "pension_office" in f else ""
        return f"{lead} My pension{office} has not been paid{span}."
    against = f" against {f['against']}" if "against" in f else ""
    problem = f": {f['problem']}" if "problem" in f else ""
    return f"{lead} I wish to make a complaint about a problem at work{against}{problem}."


def _intro_hi(issue: IssueType, f: dict[str, Value]) -> str:
    who = f"मैं, {f['name']}," if "name" in f else "मैं"
    where = f" निवासी {f['location']}," if "location" in f else ""
    lead = f"{who}{where} आपका ध्यान निम्नलिखित विषय की ओर आकर्षित करना चाहता/चाहती हूँ।"
    employer = str(f.get("employer", "मेरे नियोक्ता"))
    span = f" {f['period']} महीनों से" if "period" in f else ""
    if issue is IssueType.UNPAID_WAGES:
        by = f"मेरे नियोक्ता {f['employer']} ने" if "employer" in f else "मेरे नियोक्ता ने"
        work = f" (जहाँ मैं {f['work_type']} का काम करता/करती था/थी)" if "work_type" in f else ""
        monthly = _rupees(f, "monthly_salary")
        wages = f"मेरी {monthly} प्रति माह की मजदूरी" if monthly else "मेरी मजदूरी"
        return f"{lead} {by}{work}{span} {wages} का भुगतान नहीं किया है।"
    if issue is IssueType.FIRED_WITHOUT_NOTICE:
        when = f" {f['since']} को" if "since" in f else ""
        return f"{lead} मुझे {employer} से{when} बिना किसी सूचना के काम से निकाल दिया गया।"
    if issue is IssueType.PF_ESI_NOT_DEPOSITED:
        scheme = str(f.get("scheme", "पीएफ/ईएसआई"))
        return (
            f"{lead} मेरे नियोक्ता {employer} ने{span} मेरी तनख्वाह से {scheme} अंशदान काटा, "
            "परंतु जमा नहीं किया।"
        )
    if issue is IssueType.INJURY_AT_WORK:
        when = f" {f['since']} को" if "since" in f else ""
        what = f": {f['problem']}" if "problem" in f else ""
        return f"{lead}{when} {employer} में काम करते समय मुझे चोट लगी{what}।"
    if issue is IssueType.UNDERPAID:
        agreed, paid = _rupees(f, "agreed_salary"), _rupees(f, "paid_salary")
        if agreed and paid:
            what = f" {f['problem']}।" if "problem" in f else ""
            return (
                f"{lead} मेरे नियोक्ता {employer} ने मुझे हर महीने {agreed} देने की बात तय की थी, "
                f"परंतु{span} मुझे केवल {paid} प्रति माह दिए गए हैं।{what}"
            )
        what = f": {f['problem']}" if "problem" in f else ""
        return f"{lead} मेरे नियोक्ता {employer} ने{span} मुझे देय से कम मजदूरी दी है{what}।"
    if issue is IssueType.PENSION_DELAY:
        office = f" ({f['pension_office']})" if "pension_office" in f else ""
        return f"{lead} मेरी पेंशन{office}{span} नहीं मिली है।"
    against = f" {f['against']} के विरुद्ध" if "against" in f else ""
    problem = f": {f['problem']}" if "problem" in f else ""
    return f"{lead} मैं काम से जुड़ी समस्या के बारे में{against} शिकायत दर्ज करना चाहता/चाहती हूँ{problem}।"


def _times(count: Value) -> str:
    return (
        {1: "once", 2: "twice"}.get(count, f"{count} times")
        if isinstance(count, int)
        else str(count)
    )


def _details(lang: Lang, issue: IssueType, f: dict[str, Value]) -> str:
    sentences: list[str] = []
    # PF/ESI says the monthly cut in its opening sentence; an injury's amount is medical costs
    if (
        "amount" in f
        and isinstance(f["amount"], int)
        and issue is not IssueType.PF_ESI_NOT_DEPOSITED
    ):
        money = format_inr(f["amount"])
        if issue is IssueType.INJURY_AT_WORK:
            sentences.append(
                f"My medical expenses so far are ₹{money}."
                if lang == "en"
                else f"अब तक मेरे इलाज का खर्च ₹{money} है।"
            )
        else:
            sentences.append(
                f"The total amount due to me is ₹{money}."
                if lang == "en"
                else f"मेरी कुल बकाया राशि ₹{money} है।"
            )
    # being let go and an accident give their date in the opening sentence
    dated = (IssueType.FIRED_WITHOUT_NOTICE, IssueType.INJURY_AT_WORK)
    if "since" in f and issue not in dated:
        sentences.append(
            f"This problem has continued since {f['since']}."
            if lang == "en"
            else f"यह समस्या {f['since']} से बनी हुई है।"
        )
    if "ppo_number" in f:
        sentences.append(
            f"My PPO number is {f['ppo_number']}."
            if lang == "en"
            else f"मेरा पीपीओ नंबर {f['ppo_number']} है।"
        )
    if "complaints_made" in f:
        sentences.append(
            f"I have already raised this {_times(f['complaints_made'])}, but it has not been "
            "resolved."
            if lang == "en"
            else f"मैं यह बात पहले {f['complaints_made']} बार उठा चुका/चुकी हूँ, परंतु समाधान नहीं हुआ।"
        )
    return " ".join(sentences)


def build_letter(state: IntakeState, today: date) -> Letter:
    """Assemble the letter in ``state.letter_language`` from the known facts."""
    lang: Lang = state.letter_language
    issue = state.issue or IssueType.OTHER
    f = known_facts(state)

    if lang == "en":
        to_lines = ["To,", "The Concerned Officer"]
        salutation = "Respected Sir/Madam,"
        sign = "Yours faithfully,"
        phone_label = "Phone"
        id_label = "Employee ID"
        intro = _intro_en(issue, f)
    else:
        to_lines = ["सेवा में,", "संबंधित अधिकारी"]
        salutation = "महोदय/महोदया,"
        sign = "भवदीय,"
        phone_label = "फ़ोन"
        id_label = "कर्मचारी आईडी"
        intro = _intro_hi(issue, f)
    if "location" in f:
        to_lines.append(str(f["location"]))

    candidates = [
        Paragraph(id="intro", text=intro),
        Paragraph(id="details", text=_details(lang, issue, f)),
        *[Paragraph(id=f"extra-{i}", text=t) for i, t in enumerate(state.extra_sentences)],
        Paragraph(id="request", text=REQUESTS[lang][issue]),
    ]
    paragraphs = [p for p in candidates if p.text.strip() and p.id not in state.removed_paragraphs]

    # The sender is identified by name, employee ID if they have one, and phone number.
    closing = [sign]
    if "name" in f:
        closing.append(str(f["name"]))
    if "employee_id" in f:
        closing.append(f"{id_label}: {f['employee_id']}")
    if "location" in f:
        closing.append(str(f["location"]))
    if "phone" in f:
        closing.append(f"{phone_label}: {f['phone']}")

    date_label = "Date" if lang == "en" else "दिनांक"
    return Letter(
        language=lang,
        to_lines=to_lines,
        date=f"{date_label}: {today.strftime('%d/%m/%Y')}",
        subject=SUBJECTS[lang][issue],
        salutation=salutation,
        paragraphs=paragraphs,
        closing=closing,
    )
