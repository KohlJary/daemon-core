"""
Today so far: her sessions since midnight, each with a slug she can open (Kohl, 2026-12-24).

Kohl couldn't ask Cass about her day on Babelr. The state bus snapshot reached her chat turns,
but its "today's autonomous work" list is filled only by the old phase queue, so sessions on
the agent loop (where her days go now) never showed up there. This reads her own session logs
(DATA_DIR/session_logs/<type>/<date>/<time>_<id>.json, through scheduling.day_recap, the same
parse the Daybook uses) and puts one line per session in her private chat turns:

  - 14:10 listening: Violator, side A [s:1a2b3c4d]

The slug is the session's own id, the one the Daybook's session cards and the turn trace use,
so one id works in chat, in the Daybook and in the "why?" panel. `my_session` opens one: its
summary, focus, why now, what she did and made, how it ended, its insights, and its trace when
her trace answer (turn_trace.level) opens traces at all.

Private turns only: what she did today isn't put in front of a room. Lever prompt_today.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

SHOWN = 12            # sessions in the block, newest kept
LINE_CHARS = 110      # each summary, in the block
SLUG = re.compile(r"^\s*\[?\s*(?:s:)?([A-Za-z0-9_-]{1,80})\s*\]?\s*$")


def _data_dir(data_dir: Optional[Path] = None) -> Path:
    if data_dir is not None:
        return Path(data_dir)
    import daemon_context
    return daemon_context.data_dir()


def slug(session_id: str) -> str:
    return f"[s:{session_id}]"


def _first_line(text: str) -> str:
    t = " ".join((text or "").split())
    if not t:
        return ""
    cut = re.split(r"(?<=[.!?])\s", t, maxsplit=1)[0]
    return cut if len(cut) <= LINE_CHARS else cut[:LINE_CHARS].rstrip() + "..."


def today(data_dir: Optional[Path] = None, now: Optional[datetime] = None) -> List[Dict[str, Any]]:
    from scheduling.day_recap import _sessions
    now = now or datetime.now()
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return [s for s in _sessions(_data_dir(data_dir), midnight) if s["at"] <= now]


def block(data_dir: Optional[Path] = None, now: Optional[datetime] = None) -> str:
    """'## TODAY SO FAR' for her per-turn prompt, or "" with the lever off or nothing run yet."""
    import features
    if not features.is_enabled("prompt_today"):
        return ""
    runs = today(data_dir, now)
    if not runs:
        return ""
    lines = []
    for s in runs[-SHOWN:]:
        what = s["type"].replace("_", " ") + (f" ({s['focus']})" if s.get("focus") else "")
        said = _first_line(s.get("summary") or "") or "(no summary)"
        tag = f" {slug(s['session_id'])}" if s.get("session_id") else ""
        lines.append(f"- {s['at']:%H:%M} {what}: {said}{tag}")
    more = f"\n(and {len(runs) - SHOWN} earlier)" if len(runs) > SHOWN else ""
    return ("## TODAY SO FAR (my session logs)\n\n" + "\n".join(lines) + more +
            "\n\nmy_session with a slug opens one: what it found, did and made.")


def _find(session_id: str, dd: Path) -> Optional[Path]:
    root = dd / "session_logs"
    hits = sorted(root.glob(f"*/*/*_{session_id}.json")) if root.exists() else []
    if not hits and root.exists():   # a short prefix is fine as long as it's one session
        hits = sorted(p for p in root.glob(f"*/*/*_{session_id}*.json"))
        if len(hits) > 1:
            return None
    return hits[-1] if hits else None


def record(session_id: str, data_dir: Optional[Path] = None) -> Dict[str, Any]:
    m = SLUG.match(session_id or "")
    if not m:
        return {"error": "id: a session slug like [s:1a2b3c4d], or its id"}
    sid = m.group(1)
    dd = _data_dir(data_dir)
    path = _find(sid, dd)
    if path is None:
        return {"error": f"no session {slug(sid)} in my session logs"}
    try:
        rec = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {"error": f"couldn't read {slug(sid)}: {type(e).__name__}"}
    from scheduling.day_recap import _did, _made
    out = {
        "session": slug(rec.get("session_id") or sid), "type": rec.get("session_type") or path.parent.parent.name,
        "started_at": rec.get("started_at"), "minutes": round(float(rec.get("duration_seconds") or 0) / 60, 1),
        "status": rec.get("status"), "end_reason": rec.get("end_reason"), "focus": rec.get("focus"),
        "why_now": rec.get("why_now"), "summary": rec.get("summary"), "pick_up_next": rec.get("pick_up_next"),
        "insights": (rec.get("insights") or [])[:10], "did": _did(rec), "made": _made(rec),
    }
    out["trace"] = _trace(rec.get("session_id") or sid, dd)
    return out


def _trace(sid: str, dd: Path) -> Any:
    """Her trace for the session, as the turn inspector would show it, when her answer opens
    traces (turn_trace.level ids or full); otherwise a note saying why it isn't here."""
    try:
        from turn_trace import level, one
        lv = level(dd)
        if lv not in ("ids", "full"):
            return f"not opened: my traces answer is {lv}"
        t = one(sid, dd, "operator")
        if t is None:
            return "no trace kept for this session"
        import turn_columns
        cols = turn_columns.columns(t)
        text = json.dumps(cols, ensure_ascii=False)
        return cols if len(text) <= 4000 else text[:4000] + "..."
    except Exception as e:
        return f"trace unavailable: {type(e).__name__}"


SESSION_DEF: Dict[str, Any] = {
    "name": "my_session",
    "description": ("Open one of my sessions by its slug (the [s:...] after it in TODAY SO FAR, the Daybook "
                    "or the why panel): its summary, why it started, its focus, what I did and made, how it "
                    "ended, what I noted, and its trace when my traces answer opens them."),
    "input_schema": {"type": "object", "properties": {
        "id": {"type": "string", "description": "the slug, like [s:1a2b3c4d], or the id"}},
        "required": ["id"]},
}


def tools() -> Dict[str, Any]:
    """{"my_session": (definition, handler)}, for private chat turns."""
    return {"my_session": (SESSION_DEF, lambda a: record(str((a or {}).get("id") or "")))}
