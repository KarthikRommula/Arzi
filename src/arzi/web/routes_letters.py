"""A letter opened by its own address, the link the SMS carries.

A letter that became a complaint on a company's helpline opens by the complaint's number
(``/UP-111``), and shows where the complaint stands, as the company's portal shows it. Any other
letter opens by its call's id (``/c_3f9a1b2c4d5e``).

No sign-in: the page shows phone numbers only as their last four digits, the same as History.
"""

import logging
import re
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from arzi.calls.models import CallRecord
from arzi.company.desk import STATUS_WORDS, NoSuchComplaintError
from arzi.company.models import CODES, Status
from arzi.web.deps import Services, Svc
from arzi.web.routes_history import _masked

logger = logging.getLogger(__name__)
router = APIRouter()
PAGE = Path(__file__).parent / "static" / "letter-link.html"
COMPLAINT_ID = re.compile(rf"(?:{'|'.join(CODES.values())})-\d{{1,6}}")
CALL_ID = re.compile(r"c_[0-9a-f]{12}")

# The four statuses of the company portal (its board's columns).
STATUS_LABELS: dict[Status, str] = {
    "new": "Review",
    "approval": "Review",
    "ready": "Review",
    "reopened": "Review",
    "calling": "In progress",
    "confirming": "In progress",
    "closed": "Done",
    "not_valid": "Not valid",
}


async def _letter_call(ref: str, s: Services) -> tuple[CallRecord | None, dict[str, str] | None]:
    """The call that holds the letter ``ref`` names, and its complaint's status (if any)."""
    if CALL_ID.fullmatch(ref):
        return await s.store.get_call(ref), None
    ref = ref.upper()
    if not COMPLAINT_ID.fullmatch(ref) or s.company is None:
        return None, None
    try:
        c = await s.company.complaint(ref)
    except NoSuchComplaintError:
        return None, None
    status = {
        "id": c.complaint_id,
        "status": STATUS_LABELS[c.status],
        "says": STATUS_WORDS[c.status],
    }
    return await s.store.get_call(c.call_id), status


@router.get("/api/letters/{ref}")
async def letter(ref: str, s: Svc) -> dict[str, object]:
    rec, complaint = await _letter_call(ref, s)
    if rec is None or not rec.letter:
        raise HTTPException(status_code=404, detail="no such letter")
    if complaint is None and rec.company:
        raise HTTPException(status_code=404, detail="no such letter")  # helpline: by its number
    return {"letter": _masked(rec.letter), "complaint": complaint}


async def _page() -> FileResponse:
    return FileResponse(PAGE, headers={"Cache-Control": "no-cache"})


# One address per kind of complaint (``/UP-111``), and ``/c_…`` for a letter without one. Only
# these: a catch-all address would hide the site's own files.
for _prefix in CODES.values():
    router.add_api_route(f"/{_prefix}-{{number:int}}", _page, include_in_schema=False)
router.add_api_route("/c_{rest}", _page, include_in_schema=False)
