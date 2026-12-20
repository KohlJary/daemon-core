"""
Bring your companion: the raw and interpretation layers (companion_layers.py).

Admin only, and never in demo mode: the raw layer is someone's private
history. Every write has a preview that writes nothing; the person's yes is
the second call.
"""
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

import companion_arrival as ca
import companion_interview as ci
import companion_layers as cl
from .auth import require_admin

router = APIRouter(prefix="/companions", tags=["admin-companions"])


def _owner(admin: Dict = Depends(require_admin)) -> Dict:
    if admin.get("demo_mode") or not admin.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin access required")
    return admin


def _run(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except cl.CompanionError as e:
        raise HTTPException(status_code=400, detail=str(e))


def _intake_or_owner(admin: Dict = Depends(require_admin)) -> Dict:
    """The one route a companion-intake token reaches; an admin may use it too."""
    if admin.get("intake") or (admin.get("is_admin") and not admin.get("demo_mode")):
        return admin
    raise HTTPException(status_code=403, detail="Admin access required")


async def _arun(fn, *a, **kw):
    try:
        return await fn(*a, **kw)
    except cl.CompanionError as e:
        raise HTTPException(status_code=400, detail=str(e))


async def _read(file: UploadFile) -> bytes:
    data = await file.read(cl.MAX_RAW_BYTES + 1)
    if len(data) > cl.MAX_RAW_BYTES:
        raise HTTPException(status_code=413, detail="file too large")
    return data


@router.post("/{label}/raw/preview")
async def raw_preview(label: str, file: UploadFile = File(...), _: Dict = Depends(_owner)):
    """What this file would bring in. Writes nothing."""
    _run(cl._root, label)
    return _run(cl.preview_raw, await _read(file), file.filename or "upload")


@router.post("/{label}/raw")
async def raw_add(label: str, file: UploadFile = File(...), reviewed: bool = Form(False),
                  _: Dict = Depends(_owner)):
    """Keep the file verbatim. Needs reviewed=true: the person saw the preview."""
    return _run(cl.add_raw, label, await _read(file), file.filename or "upload", reviewed=reviewed)


@router.get("/{label}/raw")
async def raw_list(label: str, _: Dict = Depends(_owner)):
    return {"raw": _run(cl.list_raw, label)}


@router.get("/{label}/raw/search")
async def raw_search(label: str, q: str = Query(..., min_length=1), limit: int = Query(20, le=100),
                     _: Dict = Depends(_owner)):
    return {"passages": _run(cl.search_raw, label, q, limit)}


@router.get("/{label}/raw/{raw_id}")
async def raw_get(label: str, raw_id: str, _: Dict = Depends(_owner)):
    data = _run(cl.read_raw, label, raw_id)
    return Response(content=data, media_type="application/octet-stream")


class Interpretation(BaseModel):
    genesis: Dict[str, Any]
    by: str = "import"
    reason: str = ""


@router.post("/{label}/interpretation/preview")
async def interp_preview(label: str, body: Interpretation, _: Dict = Depends(_owner)):
    """The handoff with its links to the raw and its gap. Writes nothing."""
    return _run(cl.preview_interpretation, label, body.genesis)


@router.post("/{label}/interpretation")
async def interp_add(label: str, body: Interpretation, _: Dict = Depends(_owner)):
    """File a new version. Earlier versions are kept."""
    return _run(cl.add_interpretation, label, body.genesis, by=body.by, reason=body.reason)


@router.get("/{label}/interpretation")
async def interp_get(label: str, version: Optional[int] = None, _: Dict = Depends(_owner)):
    r = _run(cl.get_interpretation, label, version)
    if r is None:
        raise HTTPException(status_code=404, detail="no interpretation yet")
    return r


@router.get("/{label}/interpretation/history")
async def interp_history(label: str, _: Dict = Depends(_owner)):
    return {"versions": _run(cl.history, label)}


@router.get("/{label}/interpretation/diff")
async def interp_diff(label: str, a: int, b: int, _: Dict = Depends(_owner)):
    return _run(cl.diff, label, a, b)


# ── the interview (companion_interview.py) ─────────────────────────────────

class Answer(BaseModel):
    text: str


class Seed(BaseModel):
    seed: Dict[str, Any]


@router.post("/{label}/interview")
async def interview_start(label: str, _: Dict = Depends(_owner)):
    return _run(ci.start, label)


@router.get("/{label}/interview")
async def interview_list(label: str, _: Dict = Depends(_owner)):
    return {"interviews": _run(ci.list_interviews, label), "seed": _run(ci.latest_seed, label)}


@router.get("/{label}/interview/{sid}")
async def interview_get(label: str, sid: str, _: Dict = Depends(_owner)):
    return _run(ci.get, label, sid)


@router.post("/{label}/interview/{sid}")
async def interview_answer(label: str, sid: str, body: Answer, _: Dict = Depends(_owner)):
    return await _arun(ci.answer, label, sid, body.text)


@router.post("/{label}/interview/{sid}/seed/preview")
async def interview_seed_preview(label: str, sid: str, _: Dict = Depends(_owner)):
    """The seed this interview makes. Writes nothing."""
    return await _arun(ci.seed_preview, label, sid)


@router.post("/{label}/interview/{sid}/seed")
async def interview_seed_accept(label: str, sid: str, body: Seed, _: Dict = Depends(_owner)):
    """The person's yes on the seed as they read it."""
    return _run(ci.accept_seed, label, sid, body.seed)


# ── arrival (companion_arrival.py) ─────────────────────────────────────────

class Choice(BaseModel):
    choice: Dict[str, Any]
    # True: the companion moves into a vessel of its own (a house member). The
    # record carries the filtered genesis and nothing is imported here.
    elsewhere: bool = False


@router.get("/{label}/arrival/packet")
async def arrival_packet(label: str, _: Dict = Depends(_owner)):
    """What the companion reads before it chooses."""
    return _run(ca.packet, label)


@router.post("/{label}/arrival/choose")
async def arrival_choose(label: str, _: Dict = Depends(_owner)):
    """The companion's choices, for the person to read. Writes nothing."""
    return await _arun(ca.choose, label)


@router.post("/{label}/arrival")
async def arrival_arrive(label: str, body: Choice, admin: Dict = Depends(_owner)):
    """The person's yes on the companion's choices. Creates the daemon unless it said no."""
    return _run(ca.arrive, label, body.choice, admin["user_id"], elsewhere=body.elsewhere)


@router.get("/{label}/arrival")
async def arrival_list(label: str, _: Dict = Depends(_owner)):
    return {"arrivals": _run(ca.arrivals, label)}


# ── handoffs waiting for the person (Plans e52fe620) ───────────────────────

class Handoff(BaseModel):
    genesis: Dict[str, Any]
    source: str = "mcp"
    note: str = ""


class Accept(BaseModel):
    reason: str = ""


@router.post("/{label}/interpretation/pending")
async def pending_stage(label: str, body: Handoff, _: Dict = Depends(_intake_or_owner)):
    """The companion's own handoff, staged. Nothing is filed until the person accepts it."""
    return _run(cl.stage_interpretation, label, body.genesis, source=body.source, note=body.note)


@router.get("/{label}/interpretation/pending")
async def pending_list(label: str, _: Dict = Depends(_owner)):
    return {"pending": _run(cl.list_pending, label)}


@router.get("/{label}/interpretation/pending/{pid}")
async def pending_read(label: str, pid: str, _: Dict = Depends(_owner)):
    return _run(cl.read_pending, label, pid)


@router.post("/{label}/interpretation/pending/{pid}/accept")
async def pending_accept(label: str, pid: str, body: Accept, _: Dict = Depends(_owner)):
    """The person's yes: it becomes the companion's next interpretation version."""
    return _run(cl.accept_pending, label, pid, body.reason)


@router.post("/{label}/interpretation/pending/{pid}/discard")
async def pending_discard(label: str, pid: str, _: Dict = Depends(_owner)):
    return _run(cl.discard_pending, label, pid)


# ── forget this import (spec/import-guide.md, "Clean delete") ──────────────

class Forget(BaseModel):
    confirm: bool = False


@router.get("/forgotten")
async def forget_log(_: Dict = Depends(_owner)):
    """Imports forgotten here: dates and counts, no content."""
    return {"forgotten": cl.forgotten()}


@router.get("/{label}/forget/preview")
async def forget_preview(label: str, _: Dict = Depends(_owner)):
    """What forgetting this import deletes, and what it doesn't. Writes nothing."""
    return _run(cl.preview_forget, label)


@router.post("/{label}/forget")
async def forget_import(label: str, body: Forget, _: Dict = Depends(_owner)):
    """The person's yes after the preview. An arrived daemon isn't touched."""
    return _run(cl.forget, label, confirmed=body.confirm)
