"""The call history: every user (phone number), their calls, and one call in full.

History's pages name a caller by an opaque id (``u_…``), never by the phone number, and show
the number only as its last four digits (``+91 ******0000``), also inside letters and transcripts.

No login by the team's decision: anyone with the link can read every call. Calls to a
company's helpline are the exception: they are left out here, and shown only in its portal.
"""

import re
from collections import Counter

from fastapi import APIRouter, HTTPException

from arzi.calls.models import CallRecord
from arzi.calls.phone import mask_numbers_in, mask_phone, normalize_caller
from arzi.web.deps import Svc

router = APIRouter()
CALLER_ID = re.compile(r"u_[0-9a-f]{12}")


def _summary(rec: CallRecord) -> dict[str, object]:
    """One row of a user's call list (no transcript or intake state)."""
    letter = rec.letter or {}
    return {
        "call_id": rec.call_id,
        "channel": rec.channel,
        "started_at": rec.started_at,
        "ended_at": rec.ended_at,
        "seconds": rec.seconds,
        "cost": rec.cost,
        "issue": rec.issue,
        "outcome": rec.outcome,
        "language": rec.language,
        "subject": letter.get("subject"),
        "in_progress": rec.is_open,
    }


def _masked(value: object) -> object:
    """Every phone number written anywhere inside a letter or transcript, hidden."""
    if isinstance(value, str):
        return mask_numbers_in(value)
    if isinstance(value, list):
        return [_masked(v) for v in value]
    if isinstance(value, dict):
        return {k: _masked(v) for k, v in value.items()}
    return value


@router.get("/api/users")
async def users(s: Svc) -> list[dict[str, object]]:
    private = Counter(r.phone for r in await s.store.all_calls() if r.company)
    shown = [
        u.model_copy(update={"calls": u.calls - private[u.phone]}) for u in await s.store.users()
    ]
    return [
        {**u.model_dump(mode="json"), "phone": mask_phone(u.phone)} for u in shown if u.calls > 0
    ]


@router.get("/api/users/{phone}/calls")
async def user_calls(phone: str, s: Svc) -> list[dict[str, object]]:
    normalized = normalize_caller(phone)
    if normalized is None:
        raise HTTPException(status_code=404, detail="invalid phone number")
    return [_summary(r) for r in await s.store.calls_for(normalized) if not r.company]


@router.get("/api/users/{phone}/calls/{call_id}")
async def own_call(phone: str, call_id: str, s: Svc) -> dict[str, object]:
    """One of the caller's own letters, in full (with the real number in its closing).

    Only the number's owner can ask: the call must be filed under the number typed here, and a
    call under another number is "not found", the same as one that does not exist.
    """
    normalized = normalize_caller(phone)
    rec = await s.store.get_call(call_id)
    if normalized is None or rec is None or rec.company or rec.phone != normalized:
        raise HTTPException(status_code=404, detail="no such call")
    return _letter_of(rec)


@router.get("/api/callers/{caller_id}/calls")
async def caller_calls(caller_id: str, s: Svc) -> dict[str, object]:
    """One caller's number and calls, by the id History's address carries."""
    phone = await s.store.phone_for(caller_id) if CALLER_ID.fullmatch(caller_id) else None
    if phone is None:
        raise HTTPException(status_code=404, detail="no such caller")
    return {
        "phone": mask_phone(phone),
        "calls": [_summary(r) for r in await s.store.calls_for(phone) if not r.company],
    }


@router.get("/api/calls/{call_id}")
async def call_detail(call_id: str, s: Svc) -> dict[str, object]:
    rec = await s.store.get_call(call_id)
    if rec is None or rec.company:
        raise HTTPException(status_code=404, detail="no such call")
    data = rec.model_dump(mode="json", exclude={"state"})
    data["caller_id"] = await s.store.caller_id_for(rec.phone)
    data["phone"] = mask_phone(rec.phone)
    data["letter"] = _masked(data.get("letter"))
    data["transcript"] = _masked(data.get("transcript"))
    data["where_to_submit"] = _letter_of(rec)["where_to_submit"] if rec.letter else None
    return data


def _letter_of(rec: CallRecord) -> dict[str, object]:
    """The letter as written, and where it is handed in."""
    from arzi.domain.prompts import WHERE_TO_SUBMIT

    where = WHERE_TO_SUBMIT[rec.state.issue] if rec.state.issue else ""
    return {"letter": rec.letter, "where_to_submit": where}
