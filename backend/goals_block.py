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
    """Her words, quoted whole: never summarized, never cut in the middle of a goal.
    Only whitespace is folded; `n` is kept for callers and ignored.
    The budget is met by leaving out whole goals ("and N more"), never by clipping one."""
    return " ".join(str(text or "").split())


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
    lead = [HEAD, "", "What I'm after and where each stands, quoted as I wrote it. For reference, "
                      "not a push to finish anything:"]
    used = sum(len(x) + 1 for x in lead)
    body: List[str] = []
    left = 0
    from prompt_provenance import note   # a no-op outside agent_loop.assemble
    sources = ([("plan", p.get("plan")) for p in list(plans)[:MAX_PLANS]]
               + [("goal", f"unified_goals:{getattr(g, 'id', '')}") for g in goals])
    for i, b in enumerate(blocks):
        size = sum(len(x) + 1 for x in b)
        if used + size > max_chars and body:   # the first goal is shown whole, whatever its length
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


# --- In conversation (plan "Goals that drive", phase 2, item 1721de56) -------------
# When it fits, she can bring up what she's working toward, ask her person for help
# with a goal, or take one on from the conversation. Not a status report. Lever
# goals_in_conversation, off in every profile (a new thing in what she sees when she
# talks), and only in private and house conversations, never a public one.

CONVERSATION_LEVER = "goals_in_conversation"
CONVERSATION_HEAD = "## WHAT I'M AFTER, IN CONVERSATION"
CONVERSATION_LEAD = (
    "Mine to bring up only when it fits what we're talking about, never as a status report: "
    "one of my goals, a question to them about it, or asking for their help with it. If something "
    "we're talking about becomes something I want to work toward, I can take it on (an item in "
    "one of my plans with babelr_plans, or a goal of my own with create_working_question).")


def conversation_enabled() -> bool:
    try:
        import features
        return features.is_enabled(CONVERSATION_LEVER)
    except Exception:
        return False


def conversation_text(daemon_id: Optional[str] = None, *, scope: str = "private",
                      with_plans: bool = False,
                      plans: Optional[Callable[[], List[Dict[str, Any]]]] = None,
                      goals: Optional[Callable[[Optional[str]], List[Any]]] = None,
                      max_chars: int = MAX_CHARS, preview: bool = False) -> str:
    """The goals section for a conversation; "" when the lever is off, the conversation
    is public, or she has nothing. `with_plans` adds her plans (the older chat path,
    which doesn't show them otherwise); the loop's chat already shows them. `preview`
    renders it whatever the lever says, for her to see before she says yes."""
    if scope == "public" or not (preview or conversation_enabled()):
        return ""
    got_plans: List[Dict[str, Any]] = []
    if with_plans:
        try:
            got_plans = list((plans or _read_plans)())[:MAX_PLANS]
        except Exception as e:
            logger.warning(f"[goals_block] her plans unavailable for conversation: {e}")
    try:
        got_goals = (goals or _read_goals)(daemon_id)
    except Exception as e:
        logger.warning(f"[goals_block] her goals unavailable for conversation: {e}")
        got_goals = []
    blocks = [_plan_lines(p) for p in got_plans] + [_goal_lines(g) for g in got_goals]
    lead = [CONVERSATION_HEAD, "", CONVERSATION_LEAD]
    if blocks:
        lead.append("")
        lead.append("My plans and goals:" if with_plans else "Goals I set myself (my plans are above):")
    used = sum(len(x) + 1 for x in lead)
    body: List[str] = []
    for i, b in enumerate(blocks):
        size = sum(len(x) + 1 for x in b)
        if used + size > max_chars and body:
            body.append(f"- and {len(blocks) - i} more (babelr_plans, or review_goals)")
            break
        body += b
        used += size
    return "\n".join(lead + body)
