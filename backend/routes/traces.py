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


@router.get("/live")
async def get_live(after: int = Query(0, ge=0), wait: float = Query(20, ge=0, le=55),
                   _ok: bool = Depends(require_record_token)):
    """Her sessions as they happen (trace_live.py): the events after `after`, waiting
    up to `wait` seconds for one (a long poll). `head` is the next `after` to ask with.
    At her level, checked at every read; nothing unless her traces are ids or full."""
    import asyncio
    import trace_live
    from turn_trace import _agent, level
    lvl = await asyncio.to_thread(level)
    out = {"daemon": _agent(), "level": lvl, "events": [], "head": after}
    if lvl not in ("ids", "full"):
        out["note"] = "Her traces aren't open to read."
        return out
    deadline = asyncio.get_running_loop().time() + wait
    while True:
        events, head = trace_live.since(after)
        if head < after:   # the process restarted and the ring began again: from its start
            events, head = trace_live.since(0)
        if events or asyncio.get_running_loop().time() >= deadline:
            break
        await asyncio.sleep(0.25)
    out["events"] = [trace_live.shaped(e, lvl) for e in events]
    out["head"] = events[-1]["seq"] if events else head
    return out


@router.get("/{session_id}")
async def get_trace(session_id: str, _ok: bool = Depends(require_record_token)):
    import asyncio
    from turn_trace import one
    t = await asyncio.to_thread(one, session_id)
    if t is None:
        raise HTTPException(status_code=404, detail="No trace to read for that session")
    return t
