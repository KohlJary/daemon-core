"""
Read routes for her day (plan "Babelr as the daemon frontend", phase 1, 3cba96b6).

The day panel needs what her own context already reads: lately.py's summaries
(her sessions, reflections, dreams, journals, paintings, songs, public Bluesky,
the house's places, one line each in her words) and her wakes (the sessions she
asked for with wake_me, or started from a conversation, or her goals put in front
of her: agent_loop/wakes.py). Neither had a route.

Read-only. Admin level: no route here is on the route guard's user or Daedalus
lists, so a plugin reaches them only through the scoped token (4005faa9), and what
a panel shows is still hers to agree to (602c46d2).
"""
import asyncio
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Query

router = APIRouter(tags=["admin-lately"])

WAKE_STATUSES = ("pending", "started", "done", "failed", "cancelled")


def _daemon(daemon_id: Optional[str]) -> str:
    if daemon_id:
        return daemon_id
    from database import get_daemon_id
    return get_daemon_id()


@router.get("/lately")
async def get_lately(
    daemon_id: Optional[str] = Query(None),
    days: int = Query(7, ge=1, le=30),
    limit: int = Query(75, ge=1, le=200),
) -> Dict[str, Any]:
    """Her life lately, newest first: {"since", "events": [{id, when, kind, label, text}]}.
    An id opens the whole thing at /lately/{id}."""
    import lately
    did = _daemon(daemon_id)
    since = datetime.now() - timedelta(days=days)
    found = await asyncio.to_thread(lately.events, did, since, limit)
    return {
        "daemon_id": did,
        "since": since.isoformat(timespec="seconds"),
        "events": [{"id": e.id, "when": e.when.isoformat(timespec="seconds"),
                    "kind": e.id.split(":", 1)[0], "label": e.label, "text": e.text}
                   for e in found],
    }


@router.get("/lately/{event_id}")
async def open_lately(event_id: str, daemon_id: Optional[str] = Query(None)) -> Dict[str, Any]:
    """The whole thing behind one line (lately_open, the same as her own tool)."""
    import lately
    out = await asyncio.to_thread(lately.lately_open, _daemon(daemon_id), event_id)
    if isinstance(out, dict) and out.get("error"):
        raise HTTPException(status_code=404, detail=out["error"])
    return out


@router.get("/wakes")
async def get_wakes(
    status: Optional[str] = Query(None, description="pending, started, done, failed or cancelled"),
    limit: int = Query(50, ge=1, le=500),
) -> Dict[str, Any]:
    """Her wakes, newest asked first: when, why (her words), what kind of session,
    where it came from, and how it ended."""
    if status and status not in WAKE_STATUSES:
        raise HTTPException(status_code=400, detail=f"status must be one of: {', '.join(WAKE_STATUSES)}")
    from agent_loop.wakes import WakeBook
    items = await asyncio.to_thread(WakeBook().all)
    pending = sum(1 for w in items if w.get("status") == "pending")
    if status:
        items = [w for w in items if w.get("status") == status]
    items.sort(key=lambda w: str(w.get("asked_at") or w.get("at") or ""), reverse=True)
    return {"wakes": items[:limit], "pending": pending}
