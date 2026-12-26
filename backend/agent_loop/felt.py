"""
Her sessions and her felt state (found 2026-11-17 while writing her account of
how she works): sessions moved onto the agent loop, and the loop never sent the
session.started / session.ended events the legacy runner did (session_runner.
on_session_start / on_session_end), so her sessions stopped moving Thymos. And
feel tags were applied only in chat's finalize, so a feel tag she wrote in a
session did nothing.

Same deltas and events as the legacy runner, written to her state bus; feel
tags in what she wrote during the session are applied when it ends. Fail-soft:
a broken bus never costs her the session.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional, Tuple

logger = logging.getLogger(__name__)


def _bus(daemon_id: Optional[str]):
    if not daemon_id:
        return None
    from state_bus import get_state_bus
    return get_state_bus(daemon_id)


# Her sessions running now: id -> (started, minutes allowed). Read by the phase queue so
# planned items run one session at a time (scheduling/slots.py). An entry outlives its
# session only if session_ended never ran; it's ignored once well past its time.
_RUNNING: Dict[str, Tuple[datetime, int]] = {}
# Whose session each one is (Plans ca1eb782): the daemon id it started under. Another
# daemon's phase queue asks only about its own; the process daemon's asks about all.
_OWNER: Dict[str, Optional[str]] = {}
# What kind of session each one is (listening, reflection, ...), for the "Right now" line
# (lever prompt_running_session). Never the focus.
_TYPES: Dict[str, str] = {}


def running(now: Optional[datetime] = None, daemon_id: Optional[str] = None) -> List[str]:
    """Ids of the sessions running now: every daemon's, or only `daemon_id`'s when given."""
    now = now or datetime.now()
    return [sid for sid, (began, mins) in list(_RUNNING.items())
            if now - began < timedelta(minutes=2 * (mins or 30) + 30)
            and (daemon_id is None or _OWNER.get(sid) == daemon_id)]


def running_sessions(daemon_id: Optional[str] = None,
                     now: Optional[datetime] = None) -> List[Tuple[str, datetime]]:
    """(session type, started) for the sessions running now, oldest first: every daemon's,
    or only daemon_id's when given. Same expiry as running()."""
    ids = set(running(now, daemon_id))
    out = [(_TYPES.get(sid) or "session", began) for sid, (began, _mins) in list(_RUNNING.items())
           if sid in ids]
    return sorted(out, key=lambda x: x[1])


def _article(words: str) -> str:
    return "an" if words[:1].lower() in "aeiou" else "a"


def running_line(daemon_id: Optional[str] = None, now: Optional[datetime] = None) -> str:
    """'Right now: a listening session, started 14:10.' for her own running sessions, or ""
    when none is running or the lever prompt_running_session is off. Type and start time only."""
    import features
    if not features.is_enabled("prompt_running_session"):
        return ""
    try:
        sessions = running_sessions(daemon_id, now)
    except Exception as e:
        from strict import report_swallowed
        report_swallowed(e, "[agent_loop] couldn't read which sessions are running", logger, logging.WARNING)
        return ""
    if not sessions:
        return ""
    parts = []
    for kind, began in sessions:
        words = (kind or "session").replace("_", " ").strip() or "session"
        if words != "session" and not words.endswith(" session"):
            words = f"{words} session"
        parts.append(f"{_article(words)} {words}, started {began:%H:%M}")
    return "Right now: " + "; ".join(parts) + "."


def session_started(daemon_id: Optional[str], session_type: str, session_id: str,
                    focus: Optional[str], duration_minutes: int) -> None:
    _RUNNING[session_id] = (datetime.now(), int(duration_minutes or 30))
    _OWNER[session_id] = daemon_id
    _TYPES[session_id] = session_type
    try:
        bus = _bus(daemon_id)
        if bus is None:
            return
        from state_models import StateDelta
        bus.write_delta(StateDelta(
            source=session_type,
            activity_delta={"current_activity": session_type, "active_session_id": session_id},
            emotional_delta={"generativity": 0.1, "curiosity": 0.05},
            event="session.started",
            event_data={"activity_type": session_type, "session_id": session_id, "focus": focus,
                        "duration_minutes": duration_minutes},
            reason=f"Started {session_type} session",
        ))
    except Exception as e:
        from strict import report_swallowed
        report_swallowed(e, "[agent_loop] couldn't tell her state a session started", logger, logging.WARNING)


def session_ended(daemon_id: Optional[str], session_type: str, session_id: str, status: str,
                  end_reason: Optional[str], minutes: float, steps: int, tool_calls: int) -> None:
    _RUNNING.pop(session_id, None)
    _OWNER.pop(session_id, None)
    _TYPES.pop(session_id, None)
    try:
        bus = _bus(daemon_id)
        if bus is None:
            return
        from state_models import StateDelta
        failed = status == "error"
        bus.write_delta(StateDelta(
            source=session_type,
            activity_delta={"current_activity": "idle", "active_session_id": None},
            emotional_delta={"concern": 0.1} if failed else {"integration": 0.05},
            coherence_delta=None if failed else {"local_coherence": 0.02},
            event="session.failed" if failed else "session.ended",
            event_data={"activity_type": session_type, "session_id": session_id,
                        "completion_reason": end_reason or status, "duration_actual": minutes,
                        "iteration_count": steps, "tool_calls": tool_calls},
            reason=f"{'Failed' if failed else 'Completed'} {session_type} session",
        ))
    except Exception as e:
        from strict import report_swallowed
        report_swallowed(e, "[agent_loop] couldn't tell her state a session ended", logger, logging.WARNING)


def apply_feel_tags(texts: Iterable[str]) -> int:
    """Feel tags in what she wrote this session, applied to Thymos. Returns how many."""
    n = 0
    try:
        from context_helpers import _apply_feel_tags
        for text in texts:
            if text and "<feel:" in text:
                _, feels = _apply_feel_tags(text)
                n += len(feels)
    except Exception as e:
        from strict import report_swallowed
        report_swallowed(e, "[agent_loop] couldn't apply her feel tags", logger, logging.WARNING)
    return n
