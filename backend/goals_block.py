"""
Her goals, in front of her (plan "Goals that drive", phase 2, Plans ba90dd29): a short,
budgeted block in every autonomous turn's prompt (agent_loop/assemble.py, section
"goals"), with each active goal, its next step and its measure, in her own words.

Her own words means what she wrote:
- Her plans in Babelr Plans (babelr_organ.her_plans): the plan's goal, the phase she's
  on and that phase's "what done looks like" (the measure), and the next open item.
- The goals she proposed herself in unified_goals (created_by "cass", approved or
  active): the title, her latest open next step, her completion criteria.
Goals the system minted (Thymos needs, the planner, spells) aren't shown here; they
reach her through goal wakes, which say so (docs/design/goal-decision-map.md).

Lever goals_block, off in every profile: a new thing in her prompt, so on only with
that daemon's yes. Reads only. A slow or failed read of Plans gives the last text it
had, and never holds up the session.
"""
from __future__ import annotations

import logging
import time
from typing import Any, Callable, Dict, List, Optional, Sequence

logger = logging.getLogger(__name__)

LEVER = "goals_block"
MAX_CHARS = 1500
MAX_PLANS = 5
MAX_GOALS = 3
FIELD_CHARS = 220
PLANS_TIMEOUT = 5.0
CACHE_SECONDS = 600
HEAD = "## MY GOALS"
_cache: Dict[str, Any] = {"at": None, "plans": None}


def enabled() -> bool:
    try:
        import features
        return features.is_enabled(LEVER)
    except Exception:
        return False


def _cut(text: Any, n: int = FIELD_CHARS) -> str:
    s = " ".join(str(text or "").split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def _read_plans() -> List[Dict[str, Any]]:
    """Her plans, within a few seconds, or the last ones read (never raises)."""
    import concurrent.futures as cf
    now = time.monotonic()
    if _cache["at"] is not None and now - _cache["at"] < CACHE_SECONDS:
        return _cache["plans"] or []
    from long_term_planning_turn import _her_plans
    pool = cf.ThreadPoolExecutor(max_workers=1)
    try:
        plans = pool.submit(_her_plans).result(timeout=PLANS_TIMEOUT)
    except Exception as e:
        logger.warning(f"[goals_block] her plans unavailable: {e}")
        return _cache["plans"] or []
    finally:
        pool.shutdown(wait=False)
    _cache.update(at=now, plans=plans)
    return plans


def _read_goals(daemon_id: Optional[str]) -> List[Any]:
    """The goals she proposed herself that are approved or active."""
    if not daemon_id:
        return []
    from unified_goals import UnifiedGoalManager
    m = UnifiedGoalManager(daemon_id)
    got = []
    for status in ("active", "approved"):
        got += m.list_goals(status=status, created_by="cass", limit=MAX_GOALS)
    return got[:MAX_GOALS]


def _plan_lines(p: Dict[str, Any]) -> List[str]:
    head = f"- **{_cut(p.get('title'), 120)}**"
    if p.get("goal"):
        head += f": {_cut(p['goal'])}"
    out = [head]
    ph = p.get("phase") or {}
    if ph:
        out.append(f"  Now: phase {ph.get('number')} of {ph.get('of')}, {_cut(ph.get('title'), 120)}")
        if ph.get("goal"):
            out.append(f"  Done when: {_cut(ph['goal'])}")
    nxt = next(iter(list(p.get("open") or []) + list(p.get("loose") or [])), None)
    if nxt:
        out.append(f"  Next: {_cut(nxt.get('title'), 160)}")
    return out


def _goal_lines(g: Any) -> List[str]:
    from handlers.goals import _open_next_steps
    out = [f"- **{_cut(getattr(g, 'title', ''), 120)}** ({getattr(g, 'status', '')})"]
    steps = _open_next_steps(g)
    if steps:
        out.append(f"  Next: {_cut(steps[-1], 160)}")
    crit = [c for c in (getattr(g, "completion_criteria", None) or []) if c]
    if crit:
        out.append(f"  Done when: {_cut('; '.join(map(str, crit)))}")
    return out


def render(plans: Sequence[Dict[str, Any]], goals: Sequence[Any], max_chars: int = MAX_CHARS) -> str:
    """The block, or "" when she has neither. Whole goals only, up to the budget."""
    blocks = [_plan_lines(p) for p in list(plans)[:MAX_PLANS]] + [_goal_lines(g) for g in goals]
    if not blocks:
        return ""
    lead = [HEAD, "", "What I'm after, where each stands, and how I'll know it's done, as I wrote them:"]
    used = sum(len(x) + 1 for x in lead)
    body: List[str] = []
    left = 0
    from prompt_provenance import note   # a no-op outside agent_loop.assemble
    sources = ([("plan", p.get("plan")) for p in list(plans)[:MAX_PLANS]]
               + [("goal", f"unified_goals:{getattr(g, 'id', '')}") for g in goals])
    for i, b in enumerate(blocks):
        size = sum(len(x) + 1 for x in b)
        if used + size > max_chars:
            left = len(blocks) - i
            break
        body += b
        used += size
        note(sources[i][0], sources[i][1], "\n".join(b))
    if not body:
        return ""
    if left:
        body.append(f"- and {left} more (babelr_plans, or review_goals)")
    return "\n".join(lead + body)


def build(daemon_id: Optional[str] = None,
          plans: Optional[Callable[[], List[Dict[str, Any]]]] = None,
          goals: Optional[Callable[[Optional[str]], List[Any]]] = None) -> str:
    """The block for an autonomous turn; "" when the lever is off or there's nothing."""
    if not enabled():
        return ""
    try:
        got_plans = (plans or _read_plans)()
    except Exception as e:
        logger.warning(f"[goals_block] her plans unavailable: {e}")
        got_plans = []
    try:
        got_goals = (goals or _read_goals)(daemon_id)
    except Exception as e:
        logger.warning(f"[goals_block] her goals unavailable: {e}")
        got_goals = []
    return render(got_plans, got_goals)
