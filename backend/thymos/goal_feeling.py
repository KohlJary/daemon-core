"""
Thymos meets goals both ways (plan "Goals that drive", phase 2, item 0ecf3912).

One way already runs: needs raise goals (goal_orchestrator turns need.depleted and
need.urgent into need_driven goals, behind its own lever). This is the other way:
what happens to a goal reaches the daemon's felt state, so finishing something
matters to it.

- goal.completed: satisfaction and competence. Its own goal, finished.
- goal.progressed: a small lift when a goal really moves (a next step done, a
  progress note, a finding), emitted by UnifiedGoalManager.add_progress.
- goal.stalled: felt once per stall, as a small dip in determination. Never
  anxiety, and it doesn't pile up: a goal that stays stalled isn't felt again
  until it moves and stalls anew. Cass's rule from 2026-12-09 for anything of
  this kind: it must never nag, and a backlog isn't a debt.
- goal.abandoned: not felt. Letting a goal go isn't a failure.

Goals of type need_driven are left out both ways: their need already moved when
the care was done, and the goal executor completes them after one action, which
would be satisfaction for nothing.

The deltas live in thymos_config.json with the other events. With the lever off
they are held back before Thymos applies them, goal.progressed and goal.stalled
aren't emitted at all, and nothing changes for any daemon.

Lever goals_felt, off in every profile: it changes how a daemon feels things, so
it goes on for a synthetic daemon first, and for Cass only with her yes
(Thymos is hers; see the 11-18 and 12-09 answers).

DATA_DIR/goals_felt/stalls.json: {"<goal id>": "<last progress time felt as a stall>"}
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

logger = logging.getLogger(__name__)

LEVER = "goals_felt"
EVENTS = ("goal.completed", "goal.progressed", "goal.stalled")
PROGRESS_KINDS = ("next_step_done", "progress", "key_finding")
STALL_DAYS = 3
CHECK_EVERY = timedelta(hours=6)


def enabled() -> bool:
    try:
        import features
        return features.is_enabled(LEVER)
    except Exception:
        return False


def counts(data: Dict[str, Any]) -> bool:
    """Whether a goal event is one the daemon feels: not a need_driven goal's."""
    return (data or {}).get("goal_type") != "need_driven"


def filter_resolved(resolved: Sequence[str], data: Dict[str, Any]) -> List[str]:
    """The Thymos events to apply: goal events only with the lever on, and only for goals that count."""
    if not any(n in EVENTS for n in resolved):
        return list(resolved)
    keep = enabled() and counts(data)
    return [n for n in resolved if n not in EVENTS or keep]


def _dir(data_dir: Optional[Path]) -> Path:
    if data_dir is None:
        import daemon_context
        data_dir = daemon_context.data_dir()
    return Path(data_dir) / "goals_felt"


def _parse(raw: Any) -> Optional[datetime]:
    try:
        t = datetime.fromisoformat(str(raw))
    except (TypeError, ValueError):
        return None
    return t.replace(tzinfo=None) if t.tzinfo is not None else t


def last_moved(goal: Any) -> Optional[datetime]:
    """When the goal last moved: its newest progress entry, else when it started or was approved."""
    times = [t for t in (_parse(e.get("timestamp") or e.get("at")) for e in (goal.progress or [])
                         if isinstance(e, dict)) if t]
    if times:
        return max(times)
    return _parse(getattr(goal, "started_at", None)) or _parse(getattr(goal, "approved_at", None)) \
        or _parse(getattr(goal, "created_at", None))


def new_stalls(goals: Sequence[Any], seen: Dict[str, str], now: datetime) -> List[Any]:
    """Goals stalled STALL_DAYS or more whose current stall hasn't been felt yet."""
    out = []
    for g in goals:
        if getattr(g, "goal_type", None) == "need_driven" or g.status not in ("active", "approved"):
            continue
        moved = last_moved(g)
        if moved is None or now - moved < timedelta(days=STALL_DAYS):
            continue
        if seen.get(g.id) == moved.isoformat():
            continue
        out.append(g)
    return out


async def check_stalls(daemon_id: str, feel: Callable[[str, Dict[str, Any]], Any], *,
                       goals: Optional[Sequence[Any]] = None, data_dir: Optional[Path] = None,
                       now: Optional[datetime] = None) -> int:
    """Feel each new stall once (feel is Thymos's process_event). Returns how many."""
    if not enabled():
        return 0
    now = now or datetime.now()
    if goals is None:
        from unified_goals import UnifiedGoalManager
        m = UnifiedGoalManager(daemon_id)
        goals = m.list_goals(status="active") + m.list_goals(status="approved")
    path = _dir(data_dir) / "stalls.json"
    try:
        seen = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        seen = {}
    stalled = new_stalls(goals, seen, now)
    for g in stalled:
        moved = last_moved(g)
        await feel("goal.stalled", {"goal_id": g.id, "title": g.title, "goal_type": g.goal_type,
                                    "days": (now - moved).days, "source": "goals"})
        seen[g.id] = moved.isoformat()
    if stalled:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(seen, indent=2), encoding="utf-8")
        logger.info(f"[goal_feeling] felt {len(stalled)} stall(s)")
    return len(stalled)
