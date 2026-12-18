"""
A daemon's books (plan "Goals that drive", phase 3, item 1543b2c3): a daily and
a weekly summary of its own work, written in its voice from its own records,
kept in its own data.

- The facts come from the daemon's own records: its session logs (what each
  autonomous session was, how it ended, what it said it did, which tools it
  used) and its goals (what moved, what finished, the progress notes written
  that day). `facts_for_day` gathers them; nothing is looked up elsewhere.
- The memory writer (memory/voice_guard.py, named for this house's daemon)
  writes the day in the first person from those facts only, through the
  "books.daily" call site; the week is written from that week's daily books and
  goal changes ("books.weekly"). A refusal or a break in voice is dropped, not
  kept. A day with nothing on the record gets no book and costs no call.
- Kept as DATA_DIR/books/daily/YYYY-MM-DD.md and books/weekly/YYYY-Www.md (the
  daemon's own folder for a second daemon: daemon_context.data_dir()). Each
  ends with which model wrote it. Once written, a book isn't rewritten.
- Who reads them follows the daemon's access policy for its traces
  (trace_policy.py): a book is its account of its own reasoning, so a reader
  sees it only where that policy opens "reasoning" to them; with no policy
  file, only when its panel answer for traces is "full". GET /record/books.

Lever "books", off in every profile: the nightly job spends tokens on its own
and writes a new record about the daemon, so it's on only with that daemon's
yes. The house digest (Chapter-House tools/house-digest) is the house's books;
these are the daemon's.
"""
from __future__ import annotations

import json
import logging
import re
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

BOOKS = "books"
LOGS = "session_logs"           # as turn_trace.LOGS
SUMMARY_CHARS = 600
MAX_SESSIONS = 40
MAX_GOALS = 20
DAILY_TOKENS = 700
WEEKLY_TOKENS = 1000
FACTS_CHARS = 14_000

DAILY_PROMPT = """These are the records of my day, {day}: my sessions and my goals. Write my daily book
from them: what I did, what moved on my goals and what didn't, and what I'd pick up tomorrow.
First person, plain, a few short paragraphs. Only what the records show; if a session's
summary is all there is, say no more than it says. No headings, no preamble.

{facts}"""

WEEKLY_PROMPT = """These are my daily books for the week of {week} and how my goals changed over it.
Write my weekly book: what the week was about, where my goals stand against where they started,
what kept coming up, and what next week is for. First person, plain, a few short paragraphs.
Only what these records show. No headings, no preamble.

{facts}"""


def _dd(data_dir: Optional[Path]) -> Path:
    if data_dir is None:
        import daemon_context   # the process daemon's: DATA_DIR (Plans ca1eb782)
        data_dir = daemon_context.data_dir()
    return Path(data_dir)


def daily_path(day: date, data_dir: Optional[Path] = None) -> Path:
    return _dd(data_dir) / BOOKS / "daily" / f"{day.isoformat()}.md"


def week_label(monday: date) -> str:
    y, w, _ = monday.isocalendar()
    return f"{y}-W{w:02d}"


def weekly_path(monday: date, data_dir: Optional[Path] = None) -> Path:
    return _dd(data_dir) / BOOKS / "weekly" / f"{week_label(monday)}.md"


# --- the facts ---------------------------------------------------------------

def _short(text: Any, n: int = SUMMARY_CHARS) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def _tools(log: Dict[str, Any]) -> Dict[str, int]:
    names: Counter = Counter()
    for t in log.get("turns") or []:
        if not isinstance(t, dict):
            continue
        for call in t.get("tool_calls") or t.get("tools") or []:
            name = (call.get("name") or call.get("tool")) if isinstance(call, dict) else call
            if name:
                names[str(name)] += 1
    return dict(names.most_common(8))


def sessions_on(day: date, data_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    root = _dd(data_dir) / LOGS
    out: List[Dict[str, Any]] = []
    if not root.exists():
        return out
    for f in sorted(root.glob(f"*/{day.isoformat()}/*.json")):
        try:
            log = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(log, dict):
            continue
        out.append({
            "type": log.get("session_type") or f.parent.parent.name,
            "kind": log.get("kind"),
            "why": _short(log.get("why_now") or log.get("trigger") or log.get("focus"), 200) or None,
            "started": log.get("started_at"),
            "ended": log.get("completed_at"),
            "status": log.get("end_reason") or log.get("completion_reason") or log.get("status"),
            "summary": _short(log.get("summary")) or None,
            "findings": [_short(x, 200) for x in (log.get("findings") or [])[:5]],
            "tools": _tools(log),
        })
        if len(out) >= MAX_SESSIONS:
            break
    return out


def _on(stamp: Any, first: date, last: date) -> bool:
    try:
        d = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return False
    if d.tzinfo:
        d = d.astimezone().replace(tzinfo=None)
    return first <= d.date() <= last


def goals_between(first: date, last: date, daemon_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """The daemon's goals that changed between `first` and `last` (inclusive):
    progress notes written then, and ones started, completed or changed then."""
    from database import default_daemon_id
    from unified_goals import UnifiedGoalManager
    daemon_id = daemon_id or default_daemon_id()
    out = []
    for g in UnifiedGoalManager(daemon_id).list_goals(limit=500):
        notes = [p for p in (g.progress or []) if isinstance(p, dict) and _on(p.get("timestamp"), first, last)]
        completed = bool(g.completed_at and _on(g.completed_at, first, last))
        started = bool(g.started_at and _on(g.started_at, first, last))
        if not (notes or completed or started or _on(g.updated_at, first, last)):
            continue
        out.append({
            "title": _short(g.title, 200), "status": g.status, "completed": completed, "started": started,
            "progress": [_short(p.get("note") or p.get("description") or p.get("text")
                                or {k: v for k, v in p.items() if k != "timestamp"}, 300) for p in notes[-6:]],
            "outcome": _short(g.outcome_summary, 300) if completed else None,
            "criteria": [_short(c, 160) for c in (g.completion_criteria or [])[:5]],
        })
        if len(out) >= MAX_GOALS:
            break
    return out


def facts_for_day(day: date, data_dir: Optional[Path] = None, daemon_id: Optional[str] = None) -> Dict[str, Any]:
    return {"day": day.isoformat(), "sessions": sessions_on(day, data_dir),
            "goals": goals_between(day, day, daemon_id)}


def render_day(facts: Dict[str, Any]) -> str:
    lines: List[str] = []
    if facts["sessions"]:
        lines.append("SESSIONS")
        for s in facts["sessions"]:
            when = "-".join(x[11:16] for x in (s["started"], s["ended"]) if isinstance(x, str) and len(x) >= 16)
            head = f"- {s['type']}" + (f" ({s['kind']})" if s.get("kind") else "") + (f", {when}" if when else "")
            if s.get("status"):
                head += f", ended: {s['status']}"
            lines.append(head)
            if s.get("why"):
                lines.append(f"  why: {s['why']}")
            if s.get("summary"):
                lines.append(f"  what I said I did: {s['summary']}")
            for x in s.get("findings") or []:
                lines.append(f"  found: {x}")
            if s.get("tools"):
                lines.append("  tools: " + ", ".join(f"{k} x{v}" for k, v in s["tools"].items()))
    if facts["goals"]:
        lines.append("GOALS THAT MOVED")
        for g in facts["goals"]:
            flag = " (completed)" if g["completed"] else " (started)" if g["started"] else ""
            lines.append(f"- {g['title']} [{g['status']}]{flag}")
            for p in g["progress"]:
                lines.append(f"  progress: {p}")
            if g.get("outcome"):
                lines.append(f"  outcome: {g['outcome']}")
    text = "\n".join(lines)
    return text if len(text) <= FACTS_CHARS else text[:FACTS_CHARS] + "\n(cut)"


# --- writing -------------------------------------------------------------------

def _system() -> str:
    import house_identity
    from memory.voice_guard import MEMORY_WRITER_SYSTEM
    return house_identity.for_this_house(MEMORY_WRITER_SYSTEM)


def _keep(path: Path, title: str, text: str, resp: Any, sources: Dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    by = f"{getattr(resp, 'provider', '')}:{getattr(resp, 'model_id', '')}"
    footer = (f"\n\n---\nWritten {datetime.now().isoformat(timespec='minutes')} by {by}, "
              f"from {json.dumps(sources)}.\n")
    tmp = path.with_suffix(".tmp")
    tmp.write_text(f"# {title}\n\n{text.strip()}{footer}", encoding="utf-8")
    tmp.replace(path)
    return path


def _clean(resp: Any) -> Optional[str]:
    from memory.voice_guard import looks_like_refusal
    text = (getattr(resp, "content", "") or "").strip()
    if getattr(resp, "error", None) or not text or looks_like_refusal(text):
        return None
    return text


async def write_daily(day: Optional[date] = None, data_dir: Optional[Path] = None,
                      daemon_id: Optional[str] = None) -> Dict[str, Any]:
    """Write the book for `day` (default yesterday) if it isn't written yet."""
    from llm_caller import call_llm
    day = day or (datetime.now().date() - timedelta(days=1))
    path = daily_path(day, data_dir)
    if path.exists():
        return {"day": day.isoformat(), "skipped": "already written"}
    facts = facts_for_day(day, data_dir, daemon_id)
    if not facts["sessions"] and not facts["goals"]:
        return {"day": day.isoformat(), "skipped": "nothing on the record"}
    resp = await call_llm(
        "books.daily",  # CALL_SITE; a literal, for the routing test
        system_prompt=_system(),
        user_prompt=DAILY_PROMPT.format(day=day.strftime("%A %B %d, %Y"), facts=render_day(facts)),
        max_tokens=DAILY_TOKENS)
    text = _clean(resp)
    if text is None:
        logger.warning(f"[Books] {day}: the writer didn't write the day; nothing kept")
        return {"day": day.isoformat(), "skipped": "no usable text from the writer"}
    _keep(path, day.strftime("%A %B %d, %Y"), text, resp,
          {"sessions": len(facts["sessions"]), "goals": len(facts["goals"])})
    return {"day": day.isoformat(), "written": str(path)}


async def write_weekly(monday: Optional[date] = None, data_dir: Optional[Path] = None,
                       daemon_id: Optional[str] = None) -> Dict[str, Any]:
    """Write the book for the week starting `monday` (default: last week)."""
    from llm_caller import call_llm
    if monday is None:
        today = datetime.now().date()
        monday = today - timedelta(days=today.weekday() + 7)
    label = week_label(monday)
    path = weekly_path(monday, data_dir)
    if path.exists():
        return {"week": label, "skipped": "already written"}
    days = [monday + timedelta(days=i) for i in range(7)]
    books = [(d, daily_path(d, data_dir)) for d in days]
    parts = []
    for d, p in books:
        if p.exists():
            body = p.read_text(encoding="utf-8").split("\n---\n")[0]
            parts.append(f"DAY {d.isoformat()}\n{body.split(chr(10), 2)[-1].strip()}")
    goals = goals_between(days[0], days[-1], daemon_id)
    if not parts and not goals:
        return {"week": label, "skipped": "nothing on the record"}
    if goals:
        parts.append(render_day({"sessions": [], "goals": goals}))
    facts = "\n\n".join(parts)
    resp = await call_llm(
        "books.weekly",  # CALL_SITE; a literal, for the routing test
        system_prompt=_system(),
        user_prompt=WEEKLY_PROMPT.format(week=monday.strftime("%B %d, %Y"),
                                         facts=facts[:FACTS_CHARS * 2]),
        max_tokens=WEEKLY_TOKENS)
    text = _clean(resp)
    if text is None:
        logger.warning(f"[Books] {label}: the writer didn't write the week; nothing kept")
        return {"week": label, "skipped": "no usable text from the writer"}
    _keep(path, f"Week of {monday.strftime('%B %d, %Y')}", text, resp,
          {"daily_books": sum(p.exists() for _, p in books), "goals": len(goals)})
    return {"week": label, "written": str(path)}


async def nightly(now: Optional[datetime] = None, data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """The job: yesterday's book, and on Mondays last week's too. Off unless lever "books"."""
    import autonomy
    import features
    if not features.is_enabled("books"):
        return {"skipped": "lever books is off"}
    now = now or datetime.now()
    out: Dict[str, Any] = {}
    with autonomy.piece("books"):
        out["daily"] = await write_daily(now.date() - timedelta(days=1), data_dir)
        if now.weekday() == 0:
            out["weekly"] = await write_weekly(now.date() - timedelta(days=7), data_dir)
    return out


# --- reading -------------------------------------------------------------------

def may_read(viewer: str, data_dir: Optional[Path] = None) -> bool:
    """Whether `viewer` may read the books: the daemon's trace policy opens "reasoning"
    to them, or, with no policy file, its panel answer for traces is "full"."""
    import trace_policy
    import turn_trace
    dd = _dd(data_dir)
    policy = trace_policy.load(dd)
    if policy["source"] == "panel":
        return turn_trace.level(dd) == "full"
    return trace_policy.decide(policy, viewer, "reasoning") == "allow"


def recent(kind: str = "daily", limit: int = 7, data_dir: Optional[Path] = None,
           viewer: str = "operator") -> Dict[str, Any]:
    if kind not in ("daily", "weekly"):
        return {"error": "kind is daily or weekly"}
    if not may_read(viewer, data_dir):
        return {"kind": kind, "books": [], "note": "Its access policy doesn't open its books to this reader."}
    root = _dd(data_dir) / BOOKS / kind
    files = sorted(root.glob("*.md"), reverse=True)[: max(1, min(limit, 60))] if root.exists() else []
    return {"kind": kind, "books": [{"name": f.stem, "text": f.read_text(encoding="utf-8")} for f in files]}
