"""
Admin API - feature levers (read-only).

GET /admin/features lists every lever from features.py with its effective
value and where that value came from (default, env var, profile, override).
Changing levers is deliberately not exposed over HTTP: set env vars and restart.

GET /admin/autonomy is the kill switch's state, read-only: what the STOP file
stops, the rate limit, and the last lines of the autonomy log. Pressing STOP
stays with `python -m autonomy stop` and the file.
"""
from typing import Dict

from fastapi import APIRouter, Depends, Query

from features import active_profile, lever_table
from .auth import require_admin

router = APIRouter(tags=["admin-features"])


@router.get("/features")
async def list_feature_levers(admin: Dict = Depends(require_admin)):
    """Effective value and source of every feature lever."""
    return {"profile": active_profile(), "levers": lever_table()}


@router.get("/autonomy")
async def autonomy_state(log: int = Query(40, ge=0, le=500),
                         admin: Dict = Depends(require_admin)):
    """STOP state, rate limit (None: no limit) and the last `log` lines of the autonomy log."""
    import autonomy
    return autonomy.status(log)
