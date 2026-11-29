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


def display_value(key: str, value: object) -> str:
    """How a value is read back or shown, e.g. ₹45,000 for amounts."""
    if key == "amount" and isinstance(value, int):
        return f"₹{format_inr(value)}"
    return str(value)


SUBJECTS: dict[Lang, dict[IssueType, str]] = {
    "en": {
        IssueType.UNPAID_WAGES: "Subject: Complaint regarding non-payment of wages",
        IssueType.PENSION_DELAY: "Subject: Complaint regarding delay in pension payment",
        IssueType.ELECTRICITY: "Subject: Complaint regarding electricity service",
        IssueType.GOV_BENEFIT: "Subject: Complaint regarding a government scheme benefit",
        IssueType.PUBLIC_SERVICE: "Subject: Complaint regarding a public service",
        IssueType.OTHER: "Subject: Complaint and request for action",
    },
    "hi": {
        IssueType.UNPAID_WAGES: "विषय: मजदूरी का भुगतान न होने के संबंध में शिकायत",
        IssueType.PENSION_DELAY: "विषय: पेंशन भुगतान में देरी के संबंध में शिकायत",
        IssueType.ELECTRICITY: "विषय: बिजली सेवा के संबंध में शिकायत",
        IssueType.GOV_BENEFIT: "विषय: सरकारी योजना का लाभ न मिलने के संबंध में शिकायत",
        IssueType.PUBLIC_SERVICE: "विषय: सार्वजनिक सेवा के संबंध में शिकायत",
        IssueType.OTHER: "विषय: शिकायत एवं कार्रवाई हेतु अनुरोध",
    },
}

REQUESTS: dict[Lang, dict[IssueType, str]] = {
    "en": {
        IssueType.UNPAID_WAGES: "I humbly request you to look into this matter and help me "
        "receive my pending wages at the earliest.",
        IssueType.PENSION_DELAY: "I humbly request you to look into this matter and release "
        "my pending pension at the earliest.",
        IssueType.ELECTRICITY: "I humbly request you to look into this matter and resolve "
        "the problem at the earliest.",
        IssueType.GOV_BENEFIT: "I humbly request you to look into this matter and help me "
        "receive the benefit I am entitled to.",
        IssueType.PUBLIC_SERVICE: "I humbly request you to look into this matter and take "
        "the necessary action at the earliest.",
        IssueType.OTHER: "I humbly request you to look into this matter and take the "
        "necessary action at the earliest.",
    },
    "hi": {
        IssueType.UNPAID_WAGES: "अतः आपसे विनम्र निवेदन है कि इस मामले की जाँच कर मुझे मेरी "
        "बकाया मजदूरी शीघ्र दिलाने की कृपा करें।",
        IssueType.PENSION_DELAY: "अतः आपसे विनम्र निवेदन है कि इस मामले की जाँच कर मेरी "
        "बकाया पेंशन शीघ्र जारी करने की कृपा करें।",
        IssueType.ELECTRICITY: "अतः आपसे विनम्र निवेदन है कि इस समस्या का शीघ्र समाधान करने की कृपा करें।",
        IssueType.GOV_BENEFIT: "अतः आपसे विनम्र निवेदन है कि मुझे योजना का लाभ दिलाने की कृपा करें।",
        IssueType.PUBLIC_SERVICE: "अतः आपसे विनम्र निवेदन है कि इस मामले में शीघ्र आवश्यक "
        "कार्रवाई करने की कृपा करें।",
        IssueType.OTHER: "अतः आपसे विनम्र निवेदन है कि इस मामले में शीघ्र आवश्यक कार्रवाई करने की कृपा करें।",
    },
}


def _intro_en(issue: IssueType, f: dict[str, Value]) -> str:
    who = f"I, {f['name']}," if "name" in f else "I"
    where = f" a resident of {f['location']}," if "location" in f else ""
    lead = f"{who}{where} wish to bring the following matter to your kind notice."
    if issue is IssueType.UNPAID_WAGES:
        by = f" by my employer, {f['employer']}" if "employer" in f else " by my employer"
        work = f", where I worked as {f['work_type']}" if "work_type" in f else ""
        span = f" for {f['period']} months" if "period" in f else ""
        return f"{lead} I have not been paid my wages{span}{by}{work}."
    if issue is IssueType.PENSION_DELAY:
        office = f" from {f['pension_office']}" if "pension_office" in f else ""
        span = f" for {f['period']} months" if "period" in f else ""
        return f"{lead} My pension{office} has not been paid{span}."
    if issue is IssueType.ELECTRICITY:
        acct = f" (consumer number {f['consumer_number']})" if "consumer_number" in f else ""
        problem = f": {f['problem']}" if "problem" in f else ""
        return f"{lead} I am facing a problem with my electricity connection{acct}{problem}."
    if issue is IssueType.GOV_BENEFIT:
        scheme = f" under {f['scheme']}" if "scheme" in f else " under a government scheme"
        problem = f": {f['problem']}" if "problem" in f else ""
        return f"{lead} I have not received the benefit due to me{scheme}{problem}."
    if issue is IssueType.PUBLIC_SERVICE:
        service = f" with the {f['service']} service" if "service" in f else ""
        problem = f": {f['problem']}" if "problem" in f else ""
        return f"{lead} I am facing a problem{service}{problem}."
    against = f" against {f['against']}" if "against" in f else ""
    problem = f": {f['problem']}" if "problem" in f else ""
    return f"{lead} I wish to make a complaint{against}{problem}."


def _intro_hi(issue: IssueType, f: dict[str, Value]) -> str:
    who = f"मैं, {f['name']}," if "name" in f else "मैं"
    where = f" निवासी {f['location']}," if "location" in f else ""
    lead = f"{who}{where} आपका ध्यान निम्नलिखित विषय की ओर आकर्षित करना चाहता/चाहती हूँ।"
    if issue is IssueType.UNPAID_WAGES:
        by = f"मेरे नियोक्ता {f['employer']} ने" if "employer" in f else "मेरे नियोक्ता ने"
        work = f" (जहाँ मैं {f['work_type']} का काम करता/करती था/थी)" if "work_type" in f else ""
        span = f" {f['period']} महीनों से" if "period" in f else ""
        return f"{lead} {by}{work}{span} मेरी मजदूरी का भुगतान नहीं किया है।"
    if issue is IssueType.PENSION_DELAY:
        office = f" ({f['pension_office']})" if "pension_office" in f else ""
        span = f" {f['period']} महीनों से" if "period" in f else ""
        return f"{lead} मेरी पेंशन{office}{span} नहीं मिली है।"
    if issue is IssueType.ELECTRICITY:
        acct = f" (उपभोक्ता संख्या {f['consumer_number']})" if "consumer_number" in f else ""
        problem = f": {f['problem']}" if "problem" in f else ""
        return f"{lead} मेरे बिजली कनेक्शन{acct} में समस्या है{problem}।"
    if issue is IssueType.GOV_BENEFIT:
        scheme = f" {f['scheme']} के अंतर्गत" if "scheme" in f else " सरकारी योजना के अंतर्गत"
        problem = f": {f['problem']}" if "problem" in f else ""
        return f"{lead} मुझे{scheme} मिलने वाला लाभ नहीं मिला है{problem}।"
    if issue is IssueType.PUBLIC_SERVICE:
        service = f" {f['service']} सेवा में" if "service" in f else ""
        problem = f": {f['problem']}" if "problem" in f else ""
        return f"{lead} मुझे{service} समस्या का सामना करना पड़ रहा है{problem}।"
    against = f" {f['against']} के विरुद्ध" if "against" in f else ""
    problem = f": {f['problem']}" if "problem" in f else ""
    return f"{lead} मैं{against} शिकायत दर्ज करना चाहता/चाहती हूँ{problem}।"


def _times(count: Value) -> str:
    return (
        {1: "once", 2: "twice"}.get(count, f"{count} times")
        if isinstance(count, int)
        else str(count)
    )


def _details(lang: Lang, issue: IssueType, f: dict[str, Value]) -> str:
    sentences: list[str] = []
    if "amount" in f and isinstance(f["amount"], int):
        money = format_inr(f["amount"])
        sentences.append(
            f"The total amount due to me is ₹{money}."
            if lang == "en"
            else f"मेरी कुल बकाया राशि ₹{money} है।"
        )
    if "since" in f:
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
        to_lines = ["To,", str(f.get("addressee", "The Concerned Officer"))]
        salutation = "Respected Sir/Madam,"
        sign = "Yours faithfully,"
        phone_label = "Phone"
        id_label = "Employee ID"
        intro = _intro_en(issue, f)
    else:
        to_lines = ["सेवा में,", str(f.get("addressee", "संबंधित अधिकारी"))]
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
