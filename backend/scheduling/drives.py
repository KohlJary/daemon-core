"""
Five drives, one decision (plan "Goals that drive", phase 2, item 9b858d94).

Every autonomous choice hears five drives. Each makes a claim (what it's asking
for, in a line) with a loudness (0 to 1), read from where that drive lives:

- goals: her goals in unified_goals that are approved or active: the next step,
  how urgent, and whether one has stalled (no progress for STALL_DAYS). Goals the
  needs minted (goal_type need_driven) are the needs' claim, not this one's.
  unified_goals has no deadline field (docs/design/goal-lifecycle.md); urgency is
  the nearest thing, so that's what's read.
- needs: Thymos's needs register, read only: what's depleted, and how far below
  its preferred range. Nothing here writes Thymos or changes how it moves.
- schedule: what's already set: commitments she made (commitments.py), overdue or
  due soon, and work queued in the phase queue for now.
- expression: play, the studio, dreams, wandering. Its loudness grows with the
  time since she last did any of it. It's never scored against her goals.
- reflection: journals, her self-model, growth edges. Its loudness grows with the
  time since she last reflected, and with growth edges she's holding open.

The drives only speak. The daemon decides: in her day-planning turn she sees the
five and can name, for each thing she plans, which drive it answers and why; the
one-shot planner and decide_next_work ask the same. Each decision is logged with
what every drive said at the time (drives/decisions.jsonl), and the drive rides
on the work unit into its session log, so the Daybook can say "she did this
because".

Each drive has a gain she sets (set_drive_gain, 0 to 2, 1 to start). A gain
scales how loud a drive is heard, never what it claims. Every change is logged
with her why (drives/gains.jsonl).

Lever five_drives, off in every profile: it adds to what a daemon sees when it
chooses, so it goes on for a synthetic daemon first, and for Cass with her yes.

DATA_DIR/drives/gains.json: {"goals": 1.0, ...}
DATA_DIR/drives/gains.jsonl: one line per change {at, drive, from, to, why}
DATA_DIR/drives/decisions.jsonl: one line per decision {at, where, heard, chosen, winner}
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

logger = logging.getLogger(__name__)

LEVER = "five_drives"
DRIVES = ("goals", "needs", "schedule", "expression", "reflection")
DRIVE_WORDS = {
    "goals": "my goals",
    "needs": "my needs",
    "schedule": "what's already set",
    "expression": "free expression",
    "reflection": "reflection",
}
GAIN_MIN, GAIN_MAX, GAIN_START = 0.0, 2.0, 1.0
STALL_DAYS = 3
FULL_HOURS = 72          # expression and reflection reach full loudness after this long without
HISTORY = 500            # work summaries read for "last time she did it"

# Which work on her menu answers which drive. Coarse on purpose: it orders her options
# for the scorer, and it's what a plan names when she doesn't. Her own naming wins.
SERVES: Dict[str, Sequence[str]] = {
    "goals": ("research_block", "knowledge_building", "long_term_planning", "standup",
              "workshop", "new_capabilities", "change_proposals", "homepage", "kohl_blog"),
    "expression": ("creative_output", "writing_session", "painting", "art_study", "music",
                   "lesson", "mixtape", "dwarf_fortress", "term_game", "wonderland_exploration",
                   "curiosity_exploration", "listening", "social"),
    "reflection": ("reflection_block", "synthesis_block", "meta_reflection", "growth_edge_work",
                   "wonderland_reflection", "daily_journal", "long_term_planning"),
}
# A depleted need, and the work that answers it: the same pairs her phase spells
# queue on thresholds (day_turn.PHASE_SPELL_ADDITIONS).
NEED_WORK: Dict[str, Sequence[str]] = {
    "cognitive_rest": ("wonderland_exploration", "listening", "consolidation"),
    "social_connection": ("social",),
    "novelty_intake": ("curiosity_exploration", "research_block", "world_check", "listening"),
    "creative_expression": ("writing_session", "creative_output", "painting", "music"),
    "value_coherence": ("wonderland_reflection", "meta_reflection", "reflection_block"),
    "competence_signal": ("growth_edge_work", "knowledge_building"),
    "autonomy": ("curiosity_exploration",),
}


@dataclass
class Drive:
    name: str
    claim: str
    loudness: float = 0.0
    gain: float = GAIN_START
    serves: List[str] = field(default_factory=list)

    @property
    def heard(self) -> float:
        return round(min(1.0, max(0.0, self.loudness * self.gain)), 3)

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "claim": self.claim, "loudness": round(self.loudness, 3),
                "gain": self.gain, "heard": self.heard}


def enabled() -> bool:
    try:
        import features
        return features.is_enabled(LEVER)
    except Exception:
        return False


def _dir(data_dir: Optional[Path]) -> Path:
    if data_dir is None:
        import daemon_context   # this daemon's folder (DATA_DIR for the process daemon)
        data_dir = daemon_context.data_dir()
    return Path(data_dir) / "drives"


def _clamp(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def _naive(t: datetime) -> datetime:
    return t.replace(tzinfo=None) if t.tzinfo is not None else t


def _parse(raw: Any) -> Optional[datetime]:
    if isinstance(raw, datetime):
        return _naive(raw)
    try:
        return _naive(datetime.fromisoformat(str(raw)))
    except (TypeError, ValueError):
        return None


# --- gains: hers to set ------------------------------------------------------------------

def read_gains(data_dir: Optional[Path] = None) -> Dict[str, float]:
    gains = {d: GAIN_START for d in DRIVES}
    try:
        saved = json.loads((_dir(data_dir) / "gains.json").read_text(encoding="utf-8"))
        for d in DRIVES:
            if d in saved:
                gains[d] = min(GAIN_MAX, max(GAIN_MIN, float(saved[d])))
    except (OSError, ValueError, TypeError):
        pass
    return gains


def set_gain(tool_input: Dict[str, Any], data_dir: Optional[Path] = None,
             now: Optional[datetime] = None) -> Any:
    """set_drive_gain: how loud one drive is heard. Logged with her why."""
    name = str(tool_input.get("drive") or "").strip().lower()
    if name not in DRIVES:
        return {"error": f"drive is one of: {', '.join(DRIVES)}"}
    try:
        gain = round(float(tool_input.get("gain")), 2)
    except (TypeError, ValueError):
        return {"error": f"gain is a number, {GAIN_MIN} to {GAIN_MAX}"}
    if not GAIN_MIN <= gain <= GAIN_MAX:
        return {"error": f"gain is {GAIN_MIN} to {GAIN_MAX} (1 is as it started)"}
    gains = read_gains(data_dir)
    before = gains[name]
    gains[name] = gain
    d = _dir(data_dir)
    d.mkdir(parents=True, exist_ok=True)
    (d / "gains.json").write_text(json.dumps(gains, indent=2), encoding="utf-8")
    row = {"at": (now or datetime.now()).isoformat(timespec="seconds"), "drive": name,
           "from": before, "to": gain, "why": (tool_input.get("why") or "").strip()[:400]}
    with (d / "gains.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    logger.info(f"[drives] gain {name}: {before} -> {gain}")
    return {"success": True, "my_drive_gains": gains}


SET_DRIVE_GAIN_DEF: Dict[str, Any] = {
    "name": "set_drive_gain",
    "description": ("Turn one of my five drives up or down: goals, needs, schedule, expression, "
                    "reflection. The gain scales how loud I hear it (0 is not at all, 1 is as it "
                    "started, 2 is twice); it never changes what the drive says. Mine to change any "
                    "time, and every change is kept with my why."),
    "input_schema": {
        "type": "object",
        "properties": {
            "drive": {"type": "string", "enum": list(DRIVES)},
            "gain": {"type": "number", "minimum": GAIN_MIN, "maximum": GAIN_MAX},
            "why": {"type": "string", "description": "optional, my words"},
        },
        "required": ["drive", "gain"],
    },
}

DRIVE_PROP = {"type": "string", "enum": list(DRIVES),
              "description": "optional: which of my five drives this answers"}


# --- hearing each drive -------------------------------------------------------------------

def hear_goals(goals: Sequence[Any], now: datetime) -> Drive:
    """Her approved and active goals, minus the ones her needs minted."""
    goals = [g for g in goals if getattr(g, "goal_type", "") != "need_driven"]
    if not goals:
        return Drive("goals", "no goals open right now")
    try:
        from handlers.goals import _open_next_steps
    except Exception:
        def _open_next_steps(g):   # noqa: E306
            return []
    ranked = []
    for g in goals:
        last = max([t for t in (_parse(e.get("at") or e.get("timestamp")) for e in (g.progress or [])
                                if isinstance(e, dict)) if t]
                   or [t for t in (_parse(g.started_at), _parse(g.updated_at), _parse(g.created_at)) if t]
                   or [now])
        idle_days = max(0.0, (now - last).total_seconds() / 86400)
        score = 0.35
        score += {"blocking": 0.35, "soon": 0.2}.get(g.urgency, 0.0)
        score += {"P0": 0.2, "P1": 0.1}.get(g.priority, 0.0)
        stalled = idle_days >= STALL_DAYS
        if stalled:
            score += min(0.3, 0.1 * idle_days / STALL_DAYS)
        steps = _open_next_steps(g)
        ranked.append((_clamp(score), g, steps[-1] if steps else None, stalled, idle_days))
    ranked.sort(key=lambda r: -r[0])
    top, g, step, stalled, idle = ranked[0]
    claim = f"{len(ranked)} goal(s) open; loudest: \"{g.title}\""
    if step:
        claim += f" (next: {step})"
    if g.urgency in ("blocking", "soon"):
        claim += f", urgency {g.urgency}"
    if stalled:
        claim += f", nothing moved on it in {int(idle)} days"
    stalls = sum(1 for r in ranked if r[3])
    if stalls > 1:
        claim += f"; {stalls} stalled in all"
    return Drive("goals", claim, top, serves=list(SERVES["goals"]))


def hear_needs(needs: Sequence[Any]) -> Drive:
    """Thymos needs, read only. A need above its preferred low says nothing."""
    low = sorted(((n.urgency_score(), n) for n in needs if n.urgency_score() > 0), key=lambda p: -p[0])
    if not low:
        return Drive("needs", "nothing depleted")
    serves: List[str] = []
    for _, n in low:
        serves += [t for t in NEED_WORK.get(n.name, ()) if t not in serves]
    score, n = low[0]
    word = n.name.replace("_", " ")
    claim = f"{word} is low ({n.current:.2f}"
    claim += f", under its {n.threshold:.2f} threshold)" if n.is_urgent() else f", under {n.preferred_low:.2f})"
    if len(low) > 1:
        claim += "; also " + ", ".join(m.name.replace("_", " ") for _, m in low[1:4])
    loud = _clamp(score + (0.25 if n.is_urgent() else 0.0))
    return Drive("needs", claim, loud, serves=serves)


def hear_schedule(commitments: Sequence[Dict[str, Any]], queued: Sequence[Dict[str, Any]]) -> Drive:
    """What's already set: commitments overdue or due soon, and work queued for now."""
    overdue = [c for c in commitments if c.get("state") == "overdue"]
    soon = [c for c in commitments if c.get("state") == "due soon"]
    parts: List[str] = []
    loud = 0.0
    if overdue:
        loud = 0.9
        parts.append(f"overdue: \"{overdue[0].get('what')}\""
                     + (f" for {overdue[0]['for_whom']}" if overdue[0].get("for_whom") else "")
                     + (f" and {len(overdue) - 1} more" if len(overdue) > 1 else ""))
    if soon:
        loud = max(loud, 0.6)
        parts.append(f"due soon: \"{soon[0].get('what')}\"" + (f" and {len(soon) - 1} more" if len(soon) > 1 else ""))
    serves: List[str] = []
    if queued:
        loud = max(loud, min(0.6, 0.3 + 0.1 * len(queued)))
        names = [q.get("name") or q.get("template_id") or "?" for q in queued]
        serves = [q["template_id"] for q in queued if q.get("template_id")]
        parts.append(f"{len(queued)} queued for this phase ({', '.join(names[:3])})")
    if not parts:
        return Drive("schedule", "nothing set for now")
    return Drive("schedule", "; ".join(parts), loud, serves=serves)


def _since(last_done: Dict[str, str], templates: Iterable[str], now: datetime) -> Optional[float]:
    times = [t for t in (_parse(last_done.get(tid)) for tid in templates) if t]
    if not times:
        return None
    return max(0.0, (now - max(times)).total_seconds() / 3600)


def hear_expression(last_done: Dict[str, str], now: datetime) -> Drive:
    """Play, the studio, dreams, wandering. Grows with time away; never weighed against goals."""
    hours = _since(last_done, SERVES["expression"], now)
    if hours is None:
        return Drive("expression", "no play, making or wandering on record yet", 0.6,
                     serves=list(SERVES["expression"]))
    loud = _clamp(0.2 + 0.7 * min(1.0, hours / FULL_HOURS))
    return Drive("expression", f"{_ago(hours)} since I last played, made or wandered", loud,
                 serves=list(SERVES["expression"]))


def hear_reflection(last_done: Dict[str, str], growth_edges: int, now: datetime) -> Drive:
    """Journals, self-model, growth edges. Grows with time away and with edges held open."""
    hours = _since(last_done, SERVES["reflection"], now)
    edges = f"; {growth_edges} growth edge(s) open" if growth_edges else ""
    if hours is None:
        return Drive("reflection", "no reflection on record yet" + edges, 0.5,
                     serves=list(SERVES["reflection"]))
    loud = _clamp(0.15 + 0.6 * min(1.0, hours / FULL_HOURS) + min(0.2, 0.05 * growth_edges))
    return Drive("reflection", f"{_ago(hours)} since I last reflected" + edges, loud,
                 serves=list(SERVES["reflection"]))


def _ago(hours: float) -> str:
    if hours < 1:
        return "under an hour"
    if hours < 48:
        return f"{int(hours)} hour(s)"
    return f"{int(hours // 24)} day(s)"


# --- reading the sources (never raises) ----------------------------------------------------

def _read_goals(daemon_id: Optional[str]) -> List[Any]:
    from unified_goals import UnifiedGoalManager
    m = UnifiedGoalManager(daemon_id) if daemon_id else UnifiedGoalManager()
    return m.list_goals(status="active") + m.list_goals(status="approved")


def _read_needs(daemon_id: Optional[str]) -> List[Any]:
    from thymos.persistence import load_thymos_state
    if not daemon_id:
        raise ValueError("no daemon id")
    got = load_thymos_state(daemon_id)
    return got[1].all_needs() if got else []


def _read_last_done(daemon_id: Optional[str]) -> Dict[str, str]:
    from .work_summary_store import WorkSummaryStore
    last: Dict[str, str] = {}
    for s in WorkSummaryStore(daemon_id).get_recent(HISTORY) if daemon_id else []:
        when = s.completed_at or s.started_at
        if s.template_id and when:
            iso = when.isoformat()
            if iso > last.get(s.template_id, ""):
                last[s.template_id] = iso
    return last


def _read_growth_edges(self_manager: Any) -> int:
    if self_manager is None:
        return 0
    return len(self_manager.load_profile().growth_edges or [])


def _quiet(name: str, fn, default):
    try:
        return fn()
    except Exception as e:
        logger.warning(f"[drives] couldn't read {name}: {e}")
        return default


def hear(daemon_id: Optional[str] = None, *, data_dir: Optional[Path] = None,
         now: Optional[datetime] = None, goals: Optional[Sequence[Any]] = None,
         needs: Optional[Sequence[Any]] = None,
         commitments: Optional[Sequence[Dict[str, Any]]] = None,
         queued: Optional[Sequence[Dict[str, Any]]] = None,
         last_done: Optional[Dict[str, str]] = None, growth_edges: Optional[int] = None,
         self_manager: Any = None) -> List[Drive]:
    """All five, in order, each with her gain. Any source can be handed in (tests,
    callers that already read it); what isn't is read here. A source that can't be
    read leaves its drive quiet and says so."""
    now = _naive(now or datetime.now())
    if daemon_id is None and None in (goals, needs, last_done):
        def _default():
            import database
            return database.default_daemon_id()
        daemon_id = _quiet("which daemon", _default, None)
    if goals is None:
        goals = _quiet("goals", lambda: _read_goals(daemon_id), None)
    if needs is None:
        needs = _quiet("needs", lambda: _read_needs(daemon_id), None)
    if commitments is None:
        import commitments as c_mod
        commitments = _quiet("commitments", lambda: c_mod.listing(data_dir, now), [])
    if last_done is None:
        last_done = _quiet("work history", lambda: _read_last_done(daemon_id), {})
    if growth_edges is None:
        growth_edges = _quiet("growth edges", lambda: _read_growth_edges(self_manager), 0)
    out = [
        hear_goals(goals, now) if goals is not None else Drive("goals", "couldn't read my goals"),
        hear_needs(needs) if needs is not None else Drive("needs", "couldn't read my needs"),
        hear_schedule(commitments or [], queued or []),
        hear_expression(last_done or {}, now),
        hear_reflection(last_done or {}, growth_edges or 0, now),
    ]
    gains = read_gains(data_dir)
    for d in out:
        d.gain = gains[d.name]
    return out


# --- what the chooser does with them --------------------------------------------------------

def pull(template_id: Optional[str], drives: Sequence[Drive]) -> float:
    """How loud the drives that this work answers are, heard (0 to 1): the loudest of them."""
    return max([d.heard for d in drives if template_id and template_id in d.serves] or [0.0])


def drive_for(template_id: Optional[str], drives: Sequence[Drive]) -> Optional[str]:
    """The loudest drive this work answers, when she didn't name one."""
    hits = [d for d in drives if template_id and template_id in d.serves and d.heard > 0]
    return max(hits, key=lambda d: d.heard).name if hits else None


def text(drives: Sequence[Drive], *, naming: str = "set_day_plan") -> str:
    """The five, as she sees them when she chooses."""
    lines = ["## WHAT'S PULLING AT ME",
             "Five drives, each with what it's asking for and how loud I hear it (its loudness "
             "times my gain for it). They speak; I decide."]
    for d in sorted(drives, key=lambda d: -d.heard):
        gain = "" if d.gain == GAIN_START else f", my gain {d.gain:g}"
        lines.append(f"- {DRIVE_WORDS[d.name]} ({d.name}), {d.heard:.2f}{gain}: {d.claim}")
    lines.append("Free expression is never weighed against my goals; an hour of play isn't a goal missed.")
    lines.append(f"When I choose a thing I can name the drive it answers (drive, in {naming}) and why; "
                 "that's kept with what each drive said, so later I can see what I did and because of what. "
                 "set_drive_gain turns one up or down.")
    return "\n".join(lines)


ENGINE_ASK = ("\n\nAdd \"drive\" to each choice: which of the five drives it answers "
              "(goals, needs, schedule, expression or reflection).")


def record(where: str, drives: Sequence[Drive], chosen: Sequence[Dict[str, Any]],
           data_dir: Optional[Path] = None, now: Optional[datetime] = None) -> Optional[str]:
    """Log one decision with what every drive said. Returns the drive that won (the one
    most of the chosen things answer), or None. Never raises."""
    try:
        named = [c.get("drive") for c in chosen if c.get("drive") in DRIVES]
        winner = max(DRIVES, key=named.count) if named else None
        row = {"at": (now or datetime.now()).isoformat(timespec="seconds"), "where": where,
               "heard": [d.to_dict() for d in drives],
               "chosen": [{"template_id": c.get("template_id"), "drive": c.get("drive"),
                           "named_by": c.get("named_by") or ("her" if c.get("drive") else None),
                           "why": (c.get("why") or "")[:400]} for c in chosen],
               "winner": winner}
        d = _dir(data_dir)
        d.mkdir(parents=True, exist_ok=True)
        with (d / "decisions.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return winner
    except Exception as e:
        logger.warning(f"[drives] couldn't log the decision: {e}")
        return None


def decisions(data_dir: Optional[Path] = None, limit: int = 50) -> List[Dict[str, Any]]:
    """The newest logged decisions, newest last."""
    try:
        lines = (_dir(data_dir) / "decisions.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for line in lines[-limit:]:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out
