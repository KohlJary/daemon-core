"""
A daemon's books (books.py), read-only, behind the record token like routes/traces.py.
Who's reading is `viewer` (operator, public or auditor:<name>); the daemon's trace
access policy decides whether they see the books (books.may_read). Nothing here writes.
"""
from fastapi import APIRouter, Depends, Query

from routes.record import require_record_token
from routes.traces import _viewer

router = APIRouter(prefix="/record/books", tags=["record"])


@router.get("")
async def get_books(kind: str = Query("daily", pattern="^(daily|weekly)$"),
                    limit: int = Query(7, ge=1, le=60), viewer: str = Query("operator"),
                    _ok: bool = Depends(require_record_token)):
    import asyncio
    from books import recent
    return await asyncio.to_thread(recent, kind, limit, None, _viewer(viewer))
