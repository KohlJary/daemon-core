"""
Turn traces (turn_trace.py; plan "Show the work", phase 1, 461c0d82): a session's
steps in the house turn-trace shape, read-only, behind the record token like the
daybook (routes/daybook.py). How much a reader sees is the daemon's own answer
(panel "traces": not_yet, no, ids or full); until she answers, nothing.

Who's reading, per request (trace_policy.py, Plans 9465afe4): `viewer` is operator (the
default), auditor:<name> or public. The record token's holder (the house: Babelr's
Daybook, the cockpit) says who it's showing the trace to; her TRACE_ACCESS rules say
what that reader gets. GET /record/traces/policy shows her rules and open asks; PUT
changes them, only while her file says governed_by daemon+operator (Plans c3f8a234),
and each change is logged with who made it.
"""
from typing import Any, Dict

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from routes.record import require_record_token


def _viewer(viewer: str) -> str:
    from trace_policy import viewer_ok
    v = (viewer or "operator").strip().lower()
    if not viewer_ok(v) or v == "*" or v == "auditor:*":
        raise HTTPException(status_code=400, detail="viewer is operator, public or auditor:<name>")
    return v

router = APIRouter(prefix="/record/traces", tags=["record"])


@router.get("")
async def get_traces(days: int = Query(7, ge=1, le=90), limit: int = Query(20, ge=1, le=100),
                     viewer: str = Query("operator"), _ok: bool = Depends(require_record_token)):
    import asyncio
    from turn_trace import recent
    return await asyncio.to_thread(recent, days, limit, None, None, _viewer(viewer))


@router.get("/policy")
async def get_policy(_ok: bool = Depends(require_record_token)):
    """Her rules as they stand (from her TRACE_ACCESS file, or her panel answer), any
    problems with the file, and the asks she hasn't answered yet."""
    import asyncio
    from trace_policy import summary
    return await asyncio.to_thread(summary)


@router.put("/policy")
async def put_policy(policy: Dict[str, Any] = Body(..., embed=True), by: str = Body(..., embed=True),
                     _ok: bool = Depends(require_record_token)):
    """Her operator's change to her rules file: the whole new file, and who's making it.
    403 unless her file says governed_by daemon+operator; it may hand the file back to
    her (governed_by daemon), never take it."""
    import asyncio
    import trace_policy
    try:
        return await asyncio.to_thread(trace_policy.operator_edit, policy, by)
    except trace_policy.NotHers as e:
        raise HTTPException(status_code=e.status, detail=str(e))


@router.get("/live")
async def get_live(after: int = Query(0, ge=0), wait: float = Query(20, ge=0, le=55),
                   viewer: str = Query("operator"), _ok: bool = Depends(require_record_token)):
    """Her sessions as they happen (trace_live.py): the events after `after`, waiting
    up to `wait` seconds for one (a long poll). `head` is the next `after` to ask with.
    At her level, checked at every read; nothing unless her traces are ids or full."""
    import asyncio
    import trace_live
    from turn_trace import _agent, level
    import trace_policy
    who = _viewer(viewer)
    lvl = await asyncio.to_thread(level)
    policy = await asyncio.to_thread(trace_policy.load)
    out = {"daemon": _agent(), "level": lvl, "events": [], "head": after, "viewer": who,
           "policy": policy["source"]}
    closed = (lvl not in ("ids", "full") if policy["source"] == "panel"
              else trace_policy.decide(policy, who, "structure") != "allow")
    if closed or trace_policy.decide(policy, who, "structure") != "allow":
        out["note"] = "Her traces aren't open to this reader."
        return out
    deadline = asyncio.get_running_loop().time() + wait
    while True:
        events, head = trace_live.since(after)
        if head < after:   # the process restarted and the ring began again: from its start
            events, head = trace_live.since(0)
        if events or asyncio.get_running_loop().time() >= deadline:
            break
        await asyncio.sleep(0.25)
    if policy["source"] == "panel":
        out["events"] = [trace_live.shaped(e, lvl) for e in events]
    else:
        shaped = [trace_policy.shape_event(e, who, policy) for e in events]
        out["events"] = [e for e in shaped if e is not None]
    out["head"] = events[-1]["seq"] if events else head
    return out


@router.get("/columns")
async def get_columns(days: int = Query(7, ge=1, le=90), limit: int = Query(20, ge=1, le=100),
                      viewer: str = Query("operator"), format: str = Query("json", pattern="^(json|jsonl)$"),
                      _ok: bool = Depends(require_record_token)):
    """Her recent turns as remembered / used / did (turn_columns.py, Plans e17b7f32), built
    from the traces this viewer may read, so nothing withheld comes back. format=jsonl is
    the export: one turn per line."""
    import asyncio
    from fastapi.responses import Response
    from turn_trace import recent
    import turn_columns
    out = await asyncio.to_thread(recent, days, limit, None, None, _viewer(viewer))
    traces = out.pop("traces")
    if format == "jsonl":
        return Response(turn_columns.export_jsonl(traces), media_type="application/x-ndjson")
    return {**out, "schema": turn_columns.SCHEMA, "turns": [turn_columns.columns(t) for t in traces]}


@router.get("/{session_id}/columns")
async def get_turn_columns(session_id: str, viewer: str = Query("operator"),
                           _ok: bool = Depends(require_record_token)):
    import asyncio
    from turn_trace import one
    import turn_columns
    t = await asyncio.to_thread(one, session_id, None, _viewer(viewer))
    if t is None:
        raise HTTPException(status_code=404, detail="No trace to read for that session")
    return turn_columns.columns(t)


@router.get("/{session_id}")
async def get_trace(session_id: str, viewer: str = Query("operator"),
                    _ok: bool = Depends(require_record_token)):
    import asyncio
    from turn_trace import one
    t = await asyncio.to_thread(one, session_id, None, _viewer(viewer))
    if t is None:
        raise HTTPException(status_code=404, detail="No trace to read for that session")
    return t
