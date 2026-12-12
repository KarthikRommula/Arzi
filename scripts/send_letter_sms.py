"""Text an employee the link to their complaint letter, through Fast2SMS (one SMS).

Takes a complaint on the company's helpline (e.g. UP-111) and sends the approved "letter is
ready" SMS to the number the complaint came from, with the employee's first name from the
employee list and the letter's address, which is the complaint's number:

    Dear Karthik, your Complaint Letter has been successfully generated.
    Download your document here: https://arzi.online/UP-111. - Arzi

With ``--refresh-letter`` the letter is first written again from the same facts with the
employee's details from the list (name, employee ID, address), dated the day of the call, for a
complaint linked to an employee after the call. The old letter is kept in
``data/letter-backups/<call id>.json``.

Before it sends, it opens the link on the live site: if the site does not serve the letter yet
(not deployed), nothing is sent. Without ``--send`` it only shows what it would send.

Reads the production table (``ARZI_USE_DYNAMODB``, ``AWS_PROFILE``) and ``FAST2SMS_API_KEY``
from ``.env``. The key is never printed; the number only as its last four digits.

Usage (from the repo root):
    uv run python scripts/send_letter_sms.py --complaint UP-111            # show, don't send
    uv run python scripts/send_letter_sms.py --complaint UP-111 --send     # send one SMS
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import date, timedelta

import aiohttp
from test_fast2sms import TEMPLATE, Fast2SmsError, mask, mask_numbers, send_quick_sms

from arzi.calls.models import CallRecord
from arzi.calls.store import DynamoCallStore
from arzi.company.models import Employee
from arzi.company.store import DynamoComplaintStore
from arzi.core.config import Settings
from arzi.domain.intake import Value, apply_facts
from arzi.domain.letter import build_letter

DOCUMENT = "Complaint Letter"
INDIA = timedelta(hours=5, minutes=30)
TIMEOUT = aiohttp.ClientTimeout(total=20)


def letter_sms(first_name: str, link: str) -> str:
    return TEMPLATE.format(name=first_name, document=DOCUMENT, link=link)


def local_number(phone: str) -> str:
    """``+919000000000`` -> ``9000000000`` (Fast2SMS takes the 10 digits)."""
    digits = "".join(ch for ch in phone if ch.isdigit())
    return digits[-10:]


def call_day(rec: CallRecord) -> date:
    """The day of the call in India."""
    return (rec.started_at + INDIA).date()


def with_employee(rec: CallRecord, e: Employee) -> CallRecord:
    """The call with its letter written again with the employee's details from the list."""
    known: dict[str, Value] = {"name": e.name, "employee_id": e.employee_id}
    if e.address:
        known["location"] = e.address
    state = apply_facts(rec.state, known, from_speech=False)
    letter = build_letter(state, call_day(rec)).model_dump(mode="json")
    return rec.model_copy(update={"state": state, "letter": letter})


def letter_link(public_url: str, complaint_id: str) -> str:
    return f"{public_url.rstrip('/')}/{complaint_id}"


async def live_letter_opens(public_url: str, complaint_id: str) -> bool:
    url = f"{public_url.rstrip('/')}/api/letters/{complaint_id}"
    try:
        async with aiohttp.ClientSession(timeout=TIMEOUT) as http, http.get(url) as resp:
            return resp.status == 200
    except aiohttp.ClientError, TimeoutError:
        return False


async def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Text an employee the link to their letter.")
    p.add_argument("--complaint", required=True, help="the complaint id, e.g. UP-111")
    p.add_argument("--send", action="store_true", help="send the SMS (otherwise only show it)")
    p.add_argument(
        "--refresh-letter",
        action="store_true",
        help="write the letter again with the employee's details from the list",
    )
    args = p.parse_args(argv)

    s = Settings()
    if not s.use_dynamodb:
        print("ARZI_USE_DYNAMODB is off: this reads the production table.", file=sys.stderr)
        return 2
    complaints, calls = DynamoComplaintStore(s), DynamoCallStore(s)
    _, _, number = args.complaint.upper().partition("-")
    c = await complaints.get(s.company_id, int(number)) if number.isdigit() else None
    if c is None or c.complaint_id != args.complaint.upper():
        print(f"No complaint {args.complaint}.", file=sys.stderr)
        return 1
    rec = await calls.get_call(c.call_id)
    if rec is None or not rec.letter:
        print(f"{c.complaint_id} has no letter.", file=sys.stderr)
        return 1
    employee = next(
        (e for e in await complaints.employees(s.company_id) if e.employee_id == c.employee_id),
        None,
    )
    name = (employee.name if employee else c.name).split()
    if not name:
        print(f"{c.complaint_id} has no name to greet.", file=sys.stderr)
        return 1
    if args.refresh_letter:
        if employee is None:
            print(f"{c.complaint_id} is not linked to an employee.", file=sys.stderr)
            return 1
        fresh = with_employee(rec, employee)
        print("The letter, written again:\n")
        print(mask_numbers("\n".join(str(x) for x in (fresh.letter or {}).get("closing", []))))
        if args.send:
            backup = s.data_dir / "letter-backups" / f"{rec.call_id}.json"
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_text(json.dumps(rec.letter, indent=2), encoding="utf-8")
            await calls.save_call(fresh)
            print(f"\nSaved (old letter kept in {backup}).\n")
    to = local_number(c.phone)
    link = letter_link(s.public_url, c.complaint_id)
    text = letter_sms(name[0], link)

    if not args.send:
        print(f"To: {mask(to)} ({employee.employee_id if employee else 'not on the list'})")
        print(text)
        print("(add --send to send it)")
        return 0

    if not await live_letter_opens(s.public_url, c.complaint_id):
        print(f"{link} does not open on the live site yet (deploy first). Nothing sent.")
        return 1
    key = s.fast2sms_api_key.get_secret_value() if s.fast2sms_api_key else ""
    if not key:
        print("FAST2SMS_API_KEY is not set.", file=sys.stderr)
        return 2
    try:
        async with aiohttp.ClientSession(timeout=TIMEOUT) as http:
            reply = await send_quick_sms(http, key, to, text)
    except Fast2SmsError as exc:
        print(f"Not sent: {exc}", file=sys.stderr)
        return 1
    print(f"Sent to {mask(to)}: {text}")
    print(f"Request ID: {reply.request_id}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
