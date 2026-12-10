"""The rules a company's complaints are reviewed against.

Staff write the policies and the details they need for each kind of complaint. The labour law is
fixed here, each rule with the section it comes from: it is not something staff (or the reviewer)
may change.
"""

import re

from pydantic import BaseModel, Field, field_validator

from arzi.domain.issues import IssueType

MAX_POLICIES = 30
MAX_DETAILS = 10
MAX_CHARS = 400


class Law(BaseModel, frozen=True):
    rule_id: str
    text: str
    source: str


# The sections' own words, read on advocatekhoj.com (Code on Wages 2019, Code on Social Security
# 2020) and, for L5, EPFO's own employer guide. Not legal advice: a real company's lawyer should
# check them first.
LAWS: tuple[Law, ...] = (
    Law(
        rule_id="L1",
        text="Monthly wages must be paid before the end of the 7th day of the next month.",
        source="Code on Wages 2019, section 17(1)",
    ),
    Law(
        rule_id="L2",
        text="An employee who is removed, dismissed or retrenched, or who resigns, must be paid "
        "the wages due within two working days.",
        source="Code on Wages 2019, section 17(2)",
    ),
    Law(
        rule_id="L3",
        text="Overtime must be paid at not less than twice the normal rate of wages.",
        source="Code on Wages 2019, section 14",
    ),
    Law(
        rule_id="L4",
        text="No employee may be paid less than the minimum wage set by the government.",
        source="Code on Wages 2019, section 5",
    ),
    Law(
        rule_id="L5",
        text="PF cut from an employee's wages, with the employer's share, must be deposited by the "
        "15th of the next month.",
        source="EPFO employer guide",
    ),
    Law(
        rule_id="L6",
        text="The employer must pay compensation for an injury from an accident arising out of "
        "and in the course of work.",
        source="Code on Social Security 2020, section 74(1)",
    ),
)

# Which rules can apply to which kind of complaint. The reviewer is shown only these.
LAWS_FOR: dict[str, tuple[str, ...]] = {
    IssueType.UNPAID_WAGES: ("L1", "L2", "L4"),
    IssueType.FIRED_WITHOUT_NOTICE: ("L2",),
    IssueType.PF_ESI_NOT_DEPOSITED: ("L5",),
    IssueType.INJURY_AT_WORK: ("L6",),
    IssueType.UNDERPAID: ("L3", "L4"),
    IssueType.PENSION_DELAY: (),
    IssueType.OTHER: tuple(law.rule_id for law in LAWS),
}

SAMPLE_POLICIES: tuple[str, ...] = (
    "Wages for a month are paid by the 7th of the next month, into the employee's bank account.",
    "No one is asked to leave without seven days' notice and all pending wages.",
    "PF and ESI are deposited by the 15th of every month.",
    "Any injury at a site gets first aid at once, and the site office reports it the same day.",
    "Overtime is paid at double the normal rate.",
    "No employee is shouted at, threatened or harassed. Support looks into every report.",
    "Every complaint gets an answer from support within seven days.",
)

SAMPLE_DETAILS: dict[str, list[str]] = {
    IssueType.UNPAID_WAGES: [
        "The site where they worked",
        "Their supervisor's name",
        "The months that were not paid",
        "The amount owed",
    ],
    IssueType.FIRED_WITHOUT_NOTICE: [
        "The site where they worked",
        "Who asked them to leave",
        "The day they were asked to leave",
        "The wages still owed",
    ],
    IssueType.PF_ESI_NOT_DEPOSITED: [
        "The months not deposited",
        "The amount cut each month",
        "Whether their payslip shows the cut",
    ],
    IssueType.INJURY_AT_WORK: [
        "The site where it happened",
        "The day it happened",
        "What the injury is",
        "Whether they saw a doctor",
    ],
    IssueType.UNDERPAID: [
        "The site where they work",
        "What they are paid now",
        "What they were promised",
    ],
    IssueType.PENSION_DELAY: ["The months not paid", "The amount each month"],
    IssueType.OTHER: ["The site where it happened", "When it happened", "Who was involved"],
}


class Policy(BaseModel):
    rule_id: str
    text: str


class Rules(BaseModel):
    """What staff can edit on the Rules page."""

    policies: list[str] = Field(default_factory=list, max_length=MAX_POLICIES)
    details: dict[str, list[str]] = Field(default_factory=dict)

    @field_validator("policies")
    @classmethod
    def _tidy_policies(cls, value: list[str]) -> list[str]:
        return [t[:MAX_CHARS] for t in (" ".join(v.split()) for v in value) if t]

    @field_validator("details")
    @classmethod
    def _tidy_details(cls, value: dict[str, list[str]]) -> dict[str, list[str]]:
        known = {i.value for i in IssueType}
        return {
            issue: [t[:MAX_CHARS] for t in (" ".join(v.split()) for v in items) if t][:MAX_DETAILS]
            for issue, items in value.items()
            if issue in known
        }

    def numbered(self) -> list[Policy]:
        """The policies with the ids the reviewer names them by: P1, P2 ..."""
        return [Policy(rule_id=f"P{i}", text=t) for i, t in enumerate(self.policies, 1)]

    def details_for(self, issue: str | None) -> list[str]:
        return self.details.get(issue or IssueType.OTHER.value, [])


def sample_rules() -> Rules:
    """The rules the demo company starts with."""
    return Rules(
        policies=list(SAMPLE_POLICIES),
        details={issue: list(items) for issue, items in SAMPLE_DETAILS.items()},
    )


def rule_texts(rules: Rules, issue: str | None) -> dict[str, str]:
    """Every rule that can apply to this kind of complaint, by id."""
    allowed = LAWS_FOR.get(issue or IssueType.OTHER.value, ())
    texts = {p.rule_id: p.text for p in rules.numbered()}
    texts.update(
        {law.rule_id: f"{law.text} ({law.source})" for law in LAWS if law.rule_id in allowed}
    )
    return texts


# Asking for these on a phone call is what a scam does: Arzi never does, whoever wrote the question.
_PRIVATE = re.compile(
    r"\b(otps?|one[- ]time passwords?|pins?|passwords?|cvv|aa?dhaa?r|pan (?:card|number|no)|"
    r"(?:bank )?(?:account|a/c) (?:number|no|details)|bank details|ifsc|upi|"
    r"(?:debit|credit|atm) cards?|card (?:number|no|details))\b",
    re.IGNORECASE,
)


def asks_for_private_details(text: str) -> bool:
    """True for a question about bank details, Aadhaar, an OTP and the like."""
    return _PRIVATE.search(text) is not None
