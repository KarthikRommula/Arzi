"""Open the company portal on this computer with made-up complaints, to click through.

    uv run python scripts/demo_company_portal.py        # then http://localhost:8010/company

Nothing real is touched: complaints are kept in memory, the employees are invented, and calls are
acted out (about ten seconds after you approve one, its "worker" answers). The reviewer is the
real one when SARVAM_API_KEY is set in .env.
"""

import asyncio
from datetime import UTC, datetime, timedelta

import uvicorn
from fastapi import FastAPI

from arzi.agent.controller import IntakeController
from arzi.calls.models import CallRecord, TranscriptLine
from arzi.calls.sarvam import Interaction
from arzi.calls.store import MemoryCallStore
from arzi.company.desk import CompanyDesk
from arzi.company.models import CallTask, Complaint, Review
from arzi.core.config import Settings
from arzi.domain.intake import IntakeState
from arzi.web import deps
from arzi.web.app import create_app

PORT = 8010
ANSWERS = {  # what the acted employee says, by a word in the question
    "supervisor": "His name is Suresh.",
    "site": "The Kukatpally site.",
    "month": "From August to November.",
    "when": "It started last month.",
    "who": "The site manager, Prakash.",
    "doctor": "Yes, at the government hospital.",
}

SEED: list[tuple[str, str, str, dict[str, str], list[tuple[str, str, str | None]]]] = [
    (
        "+919000000001",
        "te",
        "unpaid_wages",
        {"name": "Ramesh Kumar", "period": "4", "amount": "400000", "location": "Kukatpally"},
        [
            ("user", "నాకు నాలుగు నెలల నుండి జీతం రాలేదు.", "I have not been paid for four months."),
            ("agent", "అయ్యో. మీకు మొత్తం ఎంత రావాలి?", "Oh no. How much are you owed in total?"),
            ("user", "నాలుగు లక్షలు.", "Four lakhs."),
        ],
    ),
    (
        "+919000000002",
        "hi",
        "injury_at_work",
        {
            "name": "Sunita Devi",
            "since": "5 December",
            "problem": "I fell from the second floor and broke my arm",
            "amount": "18000",
        },
        [
            ("user", "काम करते समय मैं गिर गई, हाथ टूट गया।", "I fell at work and broke my arm."),
            ("agent", "यह कब हुआ?", "When did this happen?"),
            (
                "user",
                "पाँच दिसंबर को, मियापुर साइट पर। डॉक्टर को दिखाया।",
                "On the fifth of December, at the Miyapur site. I saw a doctor.",
            ),
        ],
    ),
    (
        "+919000000003",
        "en",
        "other",
        {
            "name": "Joseph Mathew",
            "problem": "My manager shouts at me every day",
            "against": "the site manager",
        },
        [("user", "My manager shouts at me every day in front of everyone.", None)],
    ),
    (
        "+919000000004",
        "ta",
        "pf_esi_not_deposited",
        {"name": "Murugan S", "scheme": "PF", "period": "6", "amount": "1800"},
        [("user", "ஆறு மாசமா PF கட்டலை.", "My PF has not been paid for six months.")],
    ),
    (
        "+919000000005",
        "hi",
        "underpaid",
        {
            "name": "Anil Yadav",
            "problem": "I am paid 400 rupees a day but was promised 600",
            "period": "3",
            "amount": "18000",
        },
        [("user", "छह सौ बोला था, चार सौ देते हैं।", "They said six hundred, they give four.")],
    ),
    (
        "+919000000006",
        "te",
        "unpaid_wages",
        {"name": "Lakshmi Bai", "period": "2", "amount": "24000"},
        [("user", "రెండు నెలల జీతం రాలేదు.", "I have not been paid for two months.")],
    ),
    (
        "+919000000007",
        "kn",
        "fired_without_notice",
        {"name": "Manjunath G", "since": "28 November", "period": "14", "amount": "15000"},
        [("user", "ನೋಟಿಸ್ ಇಲ್ಲದೆ ತೆಗೆದರು.", "They removed me without notice.")],
    ),
    (
        "+919000000008",
        "te",
        "unpaid_wages",
        {"name": "Ravi Teja", "period": "1", "amount": "14000"},
        [("user", "పోయిన నెల జీతం రాలేదు.", "Last month's salary has not come.")],
    ),
    (
        "+919000000009",
        "hi",
        "injury_at_work",
        {
            "name": "Fatima Begum",
            "since": "1 December",
            "problem": "A brick fell on my foot",
            "amount": "6500",
        },
        [("user", "मेरे पैर पर ईंट गिर गई।", "A brick fell on my foot.")],
    ),
]


class ActedCaller:
    """Pretends to place a call, and lets the employee "answer" it a little later."""

    ready = True

    def __init__(self) -> None:
        self.made: list[tuple[datetime, Complaint, CallTask]] = []

    async def dial(self, c: Complaint, task: CallTask) -> str:
        self.made.append((datetime.now(UTC), c, task))
        return f"acted-{task.task_id}"

    def ended(self) -> list[Interaction]:
        now = datetime.now(UTC)
        return [
            acted_call(c, t, at, now) for at, c, t in self.made if now - at > timedelta(seconds=10)
        ]


def acted_call(c: Complaint, task: CallTask, at: datetime, now: datetime) -> Interaction:
    lines = [
        (
            "agent",
            f"Namaste, I am calling for Sitara Constructions. Am I speaking with {c.name}?",
        )
    ]
    lines.append(("user", "Yes, speaking."))
    fixed = "yes"
    if task.kind == "ask":
        for question in task.questions:
            answer = next((a for w, a in ANSWERS.items() if w in question.lower()), "I don't know.")
            lines += [("agent", question), ("user", answer)]
    else:
        # the first "it is fixed" is answered no, so both endings can be seen
        again = task.kind == "decline" or any(t.confirmed == "no" for t in c.tasks)
        fixed = "yes" if again else "no"
        said = "Yes, I got the money. Thank you." if fixed == "yes" else "No, nothing has come yet."
        lines += [("agent", f"{task.message} Is the problem fixed?"), ("user", said)]
    lines.append(("agent", "Thank you. Take care. Goodbye!"))
    return Interaction(
        interaction_id=f"acted/{task.task_id}",
        duration_in_seconds=42,
        start_datetime=at,
        end_datetime=now,
        agent_variables={
            "task_id": task.task_id,
            "call_result": "answered",
            "worker_agrees": fixed,
        },
        original_transcript=[{"role": r, "text": t} for r, t in lines],
    )


class ActedAnalytics:
    ready = True

    def __init__(self, caller: ActedCaller) -> None:
        self._caller = caller

    async def recent(self, since: timedelta) -> list[Interaction]:
        return self._caller.ended()


async def seed(desk: CompanyDesk, calls: MemoryCallStore) -> None:
    for i, (phone, language, issue, facts, said) in enumerate(SEED):
        at = datetime.now(UTC) - timedelta(hours=5 - i)
        c = IntakeController(IntakeState())
        c.prefill_phone(phone[-10:])
        c.prefill_employer("Sitara Constructions")
        c.record(issue, facts)
        c.confirm_reply(True, [])
        for field in ("employee_id", "location"):
            c.unknown(field) if field not in c.state.fields else None
        if not c.create_letter()["letter_ready"]:
            raise SystemExit(f"the sample complaint of {facts['name']} has no letter: {c.status()}")
        rec = CallRecord(
            phone=phone,
            channel="phone",
            company="sitara",
            started_at=at,
            updated_at=at,
            ended_at=at + timedelta(minutes=3),
            seconds=171,
            language=language,
            issue=issue,
            state=c.state,
            letter=c.letter.model_dump(mode="json") if c.letter else None,
            transcript=[TranscriptLine(role=r, text=t, text_en=en) for r, t, en in said],
        )
        registered = await desk.register(rec)
        rec.complaint_id = registered.complaint_id
        await calls.add_call(rec)
        await settle(desk, registered.complaint_id, facts["name"])


async def settle(desk: CompanyDesk, complaint_id: str, name: str) -> None:
    """Move some of the samples along, so every column of the board has something in it."""
    now = datetime.now(UTC)
    if name in ("Ramesh Kumar", "Sunita Devi", "Joseph Mathew"):
        return  # left new, for the reviewer to read
    async with desk._editing(complaint_id) as c:
        c.needs_review = False
        c.status = "ready"
        c.review = Review(at=now, summary=f"{name} made this sample complaint by phone.")
        c.log(now, "reviewer", "Reviewed. Nothing is missing.")
        if name == "Lakshmi Bai":
            c.status = "closed"
            c.log(now, "worker", "Said the problem is fixed.")
        if name == "Manjunath G":
            c.status = "not_valid"
            c.closed_reason = "He resigned on 20 November and was paid in full."
            c.log(now, "worker", "Agreed to close it.")
    async with desk._editing(complaint_id) as c:
        if name == "Ravi Teja":  # two calls, neither picked up
            for hours in (26, 2):
                at = now - timedelta(hours=hours)
                c.tasks.append(
                    CallTask(
                        kind="confirm",
                        state="no_answer",
                        drafted_by="staff",
                        message="The October salary of 14,000 rupees was paid.",
                        created_at=at,
                        ended_at=at,
                    )
                )
                c.log(at, "arzi", "Called the employee. No answer.")
        if name == "Fatima Begum":  # staff closed it, and she said no
            at = now - timedelta(hours=1)
            c.status = "reopened"
            c.tasks.append(
                CallTask(
                    kind="confirm",
                    state="done",
                    drafted_by="staff",
                    message="The hospital bill of 6,500 rupees was paid.",
                    confirmed="no",
                    created_at=at,
                    ended_at=at,
                    transcript=[
                        TranscriptLine(role="agent", text="Has your hospital bill been paid?"),
                        TranscriptLine(
                            role="user",
                            text="नहीं, आधा ही मिला है।",
                            text_en="No, I got only half of it.",
                        ),
                    ],
                )
            )
            c.log(at, "worker", "Said it is not fixed yet.")
    if name == "Anil Yadav":
        paid = "The difference of 18,000 rupees was paid."
        await desk.resolve(complaint_id, paid, now + timedelta(days=1))


def build() -> FastAPI:
    real = Settings()
    settings = Settings(
        _env_file=None,
        sarvam_api_key=real.sarvam_api_key,
    )
    caller = ActedCaller()
    calls = MemoryCallStore()
    services = deps.Services(settings, store=calls, caller=caller)
    app = create_app(settings, services=services)
    assert services.company is not None and services.company_runner is not None
    services.company_runner._analytics = ActedAnalytics(caller)  # type: ignore[assignment]
    asyncio.run(seed(services.company, calls))
    return app


if __name__ == "__main__":
    print(f"Company portal: http://localhost:{PORT}/company")
    uvicorn.run(build(), host="127.0.0.1", port=PORT, log_level="warning")
