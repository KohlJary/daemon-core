"""
Turn traces (turn_trace.py; plan "Show the work", phase 1, 461c0d82): a session's
steps in the house turn-trace shape, read-only, behind the record token like the
daybook (routes/daybook.py). How much a reader sees is the daemon's own answer
(panel "traces": not_yet, no, ids or full); until she answers, nothing.
"""
from fastapi import APIRouter, Depends, HTTPException, Query

from routes.record import require_record_token

router = APIRouter(prefix="/record/traces", tags=["record"])


@router.get("")
async def get_traces(days: int = Query(7, ge=1, le=90), limit: int = Query(20, ge=1, le=100),
                     _ok: bool = Depends(require_record_token)):
    import asyncio
    from turn_trace import recent
    return await asyncio.to_thread(recent, days, limit)


@router.get("/{session_id}")
async def get_trace(session_id: str, _ok: bool = Depends(require_record_token)):
    import asyncio
    from turn_trace import one
    t = await asyncio.to_thread(one, session_id)
    if t is None:
        raise HTTPException(status_code=404, detail="No trace to read for that session")
    return t
