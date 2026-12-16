"""The visitor door's two routes (visitor_door.py, Plans 579ee83a).

Reached with a door token (auth.ROLE_DOOR, scripts/door_token.py), which reaches
nothing else, or by an admin. Both answer 200 with a plain line when the door
won't take a turn, so the door page can show it as is.
"""
from typing import Any, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

import visitor_door

router = APIRouter(prefix="/visitor", tags=["visitor-door"])


class TurnRequest(BaseModel):
    message: str
    history: Optional[List[Any]] = None


@router.get("/status")
async def door_status():
    return visitor_door.status()


@router.post("/turn")
async def door_turn(body: TurnRequest):
    try:
        return {"ok": True, **(await visitor_door.turn(body.message, body.history))}
    except visitor_door.DoorClosed as e:
        return {"ok": False, "closed": str(e)}
