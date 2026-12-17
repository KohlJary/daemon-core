"""
A daemon's sessions as they happen (plan "Show the work", phase 2, item 55073edc):
the loop's steps as events, for Pandemonium's cockpit to show beside its familiars.

Events use the cockpit's own words, so it renders them as it renders a familiar's
stream: started, text (what she wrote in a step), tool (a call, as she made it),
tool_result (what came back), done (her closing words), and trace (the whole
session in the house turn-trace shape, turn_trace.py). Each carries the session id
as "id" and a sequence number "seq".

Held in memory only, a ring of the last RING events, never written: the session
log is the record. Kept only while the daemon's own answer for its traces is ids or
full (panel "traces"; turn_trace.level), and read through GET /record/traces/live
(routes/traces.py) behind the record token at that level, checked again at every
read: an answer changed to no stops the feed at once. Sessions only; chat turns
carry other people's words and aren't fed here.
"""
from __future__ import annotations

import json
import logging
import threading
from collections import deque
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

RING = 2000
RESULT_CHARS = 2000      # a tool result in the feed is cut here; the log keeps it whole

_lock = threading.Lock()
_events: deque = deque(maxlen=RING)
_seq = 0


def publish(ev: Dict[str, Any]) -> None:
    global _seq
    try:
        with _lock:
            _seq += 1
            _events.append({**ev, "seq": _seq, "at": datetime.now().isoformat(timespec="seconds")})
    except Exception as e:  # the feed never fails a session
        logger.debug(f"[trace_live] not published: {e}")


def since(after: int) -> Tuple[List[Dict[str, Any]], int]:
    """Events after `after`, oldest first, and the newest seq."""
    with _lock:
        return [e for e in _events if e["seq"] > after], _seq


def clear() -> None:
    """For tests."""
    global _seq
    with _lock:
        _events.clear()
        _seq = 0


def _open(data_dir=None) -> bool:
    try:
        from turn_trace import level
        return level(data_dir) in ("ids", "full")
    except Exception:
        return False


def for_session(session_id: str, session_type: str, model: Optional[str], trigger: Optional[str],
                data_dir=None) -> Optional[Callable[[Dict[str, Any]], None]]:
    """The loop's on_event for one session, after publishing its start; None when the
    daemon hasn't opened its traces (nothing is held)."""
    if not _open(data_dir):
        return None
    publish({"ev": "started", "id": session_id, "kind": "session", "session_type": session_type,
             "model": model, "trigger": trigger})

    def on_event(ev: Dict[str, Any]) -> None:
        ev = dict(ev)
        if ev.get("ev") == "tool_result":
            r = ev.get("result")
            text = r if isinstance(r, str) else json.dumps(r, default=str, ensure_ascii=False)
            ev["result"] = text if len(text) <= RESULT_CHARS else text[:RESULT_CHARS - 1] + "…"
        publish({**ev, "id": session_id})
    return on_event


def finished(session_id: str, log: Dict[str, Any], agent: str) -> None:
    """Her closing words, then the whole session as a turn trace."""
    publish({"ev": "done", "id": session_id, "reply": log.get("summary"), "status": log.get("status")})
    try:
        from turn_trace import from_session_log
        publish({"ev": "trace", "id": session_id, "trace": from_session_log(log, agent)})
    except Exception as e:
        logger.debug(f"[trace_live] no trace: {e}")


def shaped(ev: Dict[str, Any], lvl: str) -> Dict[str, Any]:
    """An event at the reader's level: at ids no words, only names, ids, hashes and lengths."""
    if lvl == "full":
        return ev
    from turn_trace import _h, ids_only
    ev = dict(ev)
    kind = ev.get("ev")
    if kind == "text":
        ev["text_digest"], ev["text"] = _h(ev.get("text") or ""), ""
    elif kind == "tool":
        ev["input"] = _h(ev.get("input"))
    elif kind == "tool_result":
        ev["result"] = _h(ev.get("result"))
    elif kind == "done":
        ev["reply_digest"], ev["reply"] = _h(ev.get("reply")), None
    elif kind == "trace" and isinstance(ev.get("trace"), dict):
        ev["trace"] = ids_only(ev["trace"])
    return ev
