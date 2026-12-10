"""Make a complaint, already done, of every saved call that has a letter.

Letters written before the company portal have no complaint. This adds one for each, in the calls
table, with the status Done. It only adds: no call, letter or caller is changed or removed.

Safe by default: without ``--apply`` it only reads and prints what it WOULD add.

    uv run python scripts/backfill_complaints.py
    uv run python scripts/backfill_complaints.py --apply

Run it as often as you like: a call that already has a complaint is skipped. AWS access comes
from the AWS profile; no secret, name or whole phone number is printed.
"""

import argparse
import asyncio
import os
from datetime import UTC, datetime
from typing import Any

from arzi.calls.models import CallRecord
from arzi.calls.store import DynamoCallStore
from arzi.company.desk import copy_facts
from arzi.company.models import Complaint, Review, complaint_id_for
from arzi.company.reviewer import review
from arzi.company.rules import sample_rules
from arzi.company.store import DynamoComplaintStore
from arzi.core.config import Settings
from arzi.core.exceptions import ArziError
from arzi.services.sarvam_chat import ask_json

os.environ.setdefault("AWS_PROFILE", "intellioai-prod")


async def read_it(c: Complaint, rec: CallRecord, settings: Settings, now: datetime) -> Review:
    """The reviewer's summary, so an old complaint reads like a new one."""

    async def ask(system: str, user: str, name: str, schema: dict[str, Any]) -> dict[str, Any]:
        return await ask_json(system, user, name, schema, settings)

    try:
        found, _ = await review(c, sample_rules(), rec.transcript, ask, now)
    except ArziError:
        return Review(at=now, failed=True)
    return found


async def main(apply: bool) -> None:
    settings = Settings()
    calls, complaints = DynamoCallStore(settings), DynamoComplaintStore(settings)
    company = settings.company_id
    done = {c.call_id for c in await complaints.all(company)}
    lettered = sorted(
        (r for r in await calls.all_calls() if r.letter and not r.is_open),
        key=lambda r: r.started_at,
    )
    added = skipped = 0
    for rec in lettered:
        if rec.call_id in done:
            skipped += 1
            continue
        now = datetime.now(UTC)
        number = await complaints.next_number(company) if apply else 0
        c = Complaint(
            number=number,
            complaint_id=complaint_id_for(rec.issue, number),
            company=company,
            phone=rec.phone,
            call_id=rec.call_id,
            created_at=rec.started_at,
            updated_at=rec.started_at,
            status="closed",
            unread=False,
            needs_review=False,
        )
        copy_facts(c, rec)
        c.log(rec.started_at, "worker", "Called and made this complaint.")
        c.log(now, "staff", "Marked as done when older complaints were moved here.")
        if apply:
            c.review = await read_it(c, rec, settings, now)
            await complaints.save(c)
        shown = c.complaint_id if apply else c.complaint_id.replace("-0", "-?")
        print(f"{'added' if apply else 'would add'}  {shown:8} {rec.started_at:%d %b}  {rec.issue}")
        added += 1
    print(f"{added} {'added' if apply else 'to add'}, {skipped} already there")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="write the complaints")
    asyncio.run(main(parser.parse_args().apply))
