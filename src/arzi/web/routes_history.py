"""The call history: every user (phone number), their calls, and one call in full.

No login by the team's decision: anyone with the link can read every call.
"""

from fastapi import APIRouter, HTTPException

from arzi.calls.models import CallRecord
from arzi.calls.phone import normalize_caller
from arzi.web.deps import Svc

router = APIRouter()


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


@router.get("/api/users")
async def users(s: Svc) -> list[dict[str, object]]:
    return [u.model_dump(mode="json") for u in await s.store.users()]


@router.get("/api/users/{phone}/calls")
async def user_calls(phone: str, s: Svc) -> list[dict[str, object]]:
    normalized = normalize_caller(phone)
    if normalized is None:
        raise HTTPException(status_code=404, detail="invalid phone number")
    return [_summary(r) for r in await s.store.calls_for(normalized)]


@router.get("/api/calls/{call_id}")
async def call_detail(call_id: str, s: Svc) -> dict[str, object]:
    rec = await s.store.get_call(call_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="no such call")
    data = rec.model_dump(mode="json", exclude={"state"})
    if rec.letter:
        from arzi.domain.prompts import WHERE_TO_SUBMIT

        data["where_to_submit"] = WHERE_TO_SUBMIT[rec.state.issue] if rec.state.issue else ""
    return data
