"""
Her daybook (Kohl, 2026-11-23: "a unified calendar where I can inspect all autonomous
activity, journals, and other self-model modifications made, day by day"): one dated
list of what she did and what changed in her, for Babelr's Daybook plugin.

Two layers, because they rest on two different yeses:
- Her record (record.py: plans, asks, changes to how she works, code, the world, her
  days). It's already Kohl's to read; she said yes when the record token was placed.
- Four kinds that are hers in a way the record isn't, each shown only after her own
  yes (scripts/panel_set.py daybook.<kind>=yes; not_yet until then):
    sessions    her autonomous sessions: what kind, how long, her summary
    journals    her journal entries, in full
    dreams      her dreams, the exchanges as written
    self_model  new self-observations, stances formed or revised, growth edges touched

Also what's coming up: the work her scheduler has queued for later today (her
phase queues, phase_queues.json), by name and day phase. Why she queued it (focus,
motivation) only after her yes to sessions, like the sessions themselves.

Read with the record token (routes/daybook.py). Reads only; nothing here writes.
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

KINDS = {
    "sessions": "Her autonomous sessions",
    "journals": "Her journals",
    "dreams": "Her dreams",
    "self_model": "Changes to her self-model",
}
MAX_TEXT = 20_000


def _data_dir(data_dir: Optional[Path]) -> Path:
    if data_dir is None:
        import daemon_context   # the process daemon's: DATA_DIR (Plans ca1eb782)
        data_dir = daemon_context.data_dir()
    return Path(data_dir)


def answers(data_dir: Optional[Path] = None) -> Dict[str, str]:
    """Her yes, no or not_yet per kind (kept with her panel settings)."""
    import panel
    return panel.settings(data_dir).get("daybook", {k: "not_yet" for k in KINDS})


def _db(dd: Path) -> Optional[sqlite3.Connection]:
    p = dd / "cass.db"
    if not p.exists():
        return None
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    return c


def _iso(v: Any) -> str:
    s = str(v or "")
    return s.replace(" ", "T")[:19]


def _sessions(dd: Path, since: datetime) -> List[Dict[str, Any]]:
    from scheduling.day_recap import _sessions as sessions
    try:
        from turn_trace import level
        trace_level = level(dd)
    except Exception:
        trace_level = "not_yet"
    out = []
    for s in sessions(dd, since):
        minutes = round(s["seconds"] / 60, 1)
        detail = s["summary"] or ""
        if s.get("pick_up_next"):
            detail += f"\n\nPick up next: {s['pick_up_next']}"
        entry = {"at": s["at"].isoformat(timespec="seconds"), "kind": "sessions",
                 "title": f"{s['type']} session · {minutes} min", "detail": detail[:MAX_TEXT],
                 "source": f"session log ({s.get('status') or 'done'})",
                 # What started it, which of her plan items it carried, and the model it ran on.
                 "trigger": _trigger_kind(s.get("trigger")), "model": s.get("model") or None}
        # The session card (Babelr's Daybook): why now, what she did and made, how it ended,
        # and whether its turn trace can be opened (her traces answer, turn_trace.level).
        entry.update({"session_id": s.get("session_id"), "why_now": s.get("why_now"),
                      "focus": s.get("focus"), "did": s.get("did") or [], "made": s.get("made") or [],
                      "ended": {"status": s.get("status") or "completed", "reason": s.get("end_reason")},
                      "trace": trace_level in ("ids", "full") and bool(s.get("session_id")),
                      "trace_level": trace_level})
        if s.get("drive"):   # which of her five drives it answered, and why (scheduling/drives.py)
            entry["drive"] = s["drive"]
        item = s.get("plan_item") or {}
        if item.get("item"):
            entry["plan_item"] = {"plan": item.get("plan"), "plan_title": item.get("plan_title"),
                                  "item": item.get("item")}
        out.append(entry)
    return out


# Where a wake came from (agent_loop/wakes.py): her wake_me in a session, a session she
# started from a conversation, or her goal system (which says it isn't her asking).
CHAIN_FROM = {"conversation": "conversation", "goal": "goal"}


def chains(dd: Path, since: datetime, sessions: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """The threads she started (Plans 2c1a26fb): each wake she asked for, where she asked
    (the session), why in her words, for when, and whether she came back: the session it
    ran (by its id; an older wake without one is matched to the woken session by time, and
    says so), how it ended, and what it found in her words. Read-only, from her wake book.
    What someone said to her (a wake's origin) isn't included."""
    try:
        items = json.loads((dd / "agent_loop" / "wakes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    # A woken session's entry says "event" (_trigger_kind); its why_now, when it has one, says it was a wake.
    woken = [s for s in (sessions or []) if s.get("trigger") == "event"
             or str(s.get("why_now") or "").startswith(("I asked to be woken", "I started this from"))]
    out = []
    for w in items if isinstance(items, list) else []:
        if not isinstance(w, dict):
            continue
        asked = _iso(w.get("asked_at") or w.get("at"))
        if not asked or (asked < since.isoformat(timespec="seconds")
                         and _iso(w.get("finished_at") or w.get("at")) < since.isoformat(timespec="seconds")):
            continue
        came_back, matched = w.get("session_id"), None
        if not came_back and w.get("running_at"):
            lo, hi = _iso(w["running_at"]), _iso(w.get("finished_at") or w["running_at"])
            hit = next((s for s in woken if lo[:16] <= s["at"][:16] <= hi), None)
            if hit and hit.get("session_id"):
                came_back, matched = hit["session_id"], "time"
        asked_in = str(w.get("asked_in") or "")
        out.append({
            "id": w.get("id"), "from": CHAIN_FROM.get(str(w.get("started_from") or ""), "wake_me"),
            "asked_at": asked, "asked_in": asked_in if asked_in not in ("", "goal_executor") else None,
            "why": w.get("why"), "activity": w.get("activity"), "focus": w.get("focus"),
            "for": _iso(w.get("at")), "status": w.get("status"),
            "came_back_at": _iso(w.get("running_at") or w.get("started_at")) or None,
            "came_back_in": came_back, "matched_by": matched,
            "ended": w.get("ended"), "found": w.get("summary"),
            "result": w.get("result") if w.get("status") == "failed" else None,
        })
    out.sort(key=lambda c: c["asked_at"])
    return out


def _journals(c: sqlite3.Connection, since: str) -> List[Dict[str, Any]]:
    rows = c.execute("SELECT date, journal_type, content, created_at FROM journals "
                     "WHERE created_at >= ? ORDER BY created_at", (since,)).fetchall()
    return [{"at": _iso(r["created_at"]), "kind": "journals",
             "title": f"{(r['journal_type'] or 'daily').replace('_', ' ')} journal for {r['date']}",
             "detail": (r["content"] or "")[:MAX_TEXT], "source": "journals"} for r in rows]


def _dream_text(raw: Optional[str]) -> str:
    try:
        ex = json.loads(raw or "[]")
    except ValueError:
        return raw or ""
    lines = []
    for e in ex if isinstance(ex, list) else []:
        if isinstance(e, dict):
            who = e.get("speaker") or e.get("role") or e.get("from") or ""
            text = e.get("text") or e.get("content") or e.get("message") or ""
            lines.append(f"**{who}**: {text}" if who else str(text))
        else:
            lines.append(str(e))
    return "\n\n".join(lines)


def _dreams(c: sqlite3.Connection, since: str) -> List[Dict[str, Any]]:
    rows = c.execute("SELECT date, exchanges_json, created_at FROM dreams "
                     "WHERE created_at >= ? ORDER BY created_at", (since,)).fetchall()
    return [{"at": _iso(r["created_at"]), "kind": "dreams", "title": f"Dream, {r['date']}",
             "detail": _dream_text(r["exchanges_json"])[:MAX_TEXT], "source": "dreams"} for r in rows]


def _self_model(c: sqlite3.Connection, since: str) -> List[Dict[str, Any]]:
    out = []
    for r in c.execute("SELECT category, observation, confidence, created_at FROM self_observations "
                       "WHERE created_at >= ? ORDER BY created_at", (since,)):
        out.append({"at": _iso(r["created_at"]), "kind": "self_model",
                    "title": f"Noticed ({r['category'] or 'pattern'})",
                    "detail": r["observation"] or "", "source": "self-observation"})
    for r in c.execute("SELECT topic, position, confidence, date_formed, last_updated FROM opinions "
                       "WHERE last_updated >= ? ORDER BY last_updated", (since,)):
        formed = _iso(r["date_formed"]) >= since
        out.append({"at": _iso(r["last_updated"]), "kind": "self_model",
                    "title": f"Stance {'formed' if formed else 'revised'}: {r['topic']}",
                    "detail": r["position"] or "", "source": "opinions"})
    for r in c.execute("SELECT area, current_state, desired_state, last_updated FROM growth_edges "
                       "WHERE last_updated >= ? ORDER BY last_updated", (since,)):
        out.append({"at": _iso(r["last_updated"]), "kind": "self_model",
                    "title": f"Growth edge: {r['area']}",
                    "detail": f"Now: {r['current_state'] or ''}\n\nToward: {r['desired_state'] or ''}",
                    "source": "growth edges"})
    return out


PHASE_START = {"morning": 6, "afternoon": 12, "evening": 18, "night": 22}


def _trigger_kind(trigger: Any) -> Optional[str]:
    """plan (one of her plan items), schedule, or event (something happened, a wake,
    a conversation): the three the daybook shows. None when the log doesn't say."""
    t = str(trigger or "")
    if not t:
        return None
    if t.startswith("goal:"):
        return "plan"
    if t == "schedule":
        return "schedule"
    return "event"


def _coming_up(dd: Path, with_why: bool) -> List[Dict[str, Any]]:
    """Queued, not yet started work, soonest phase first (empty when nothing is queued)."""
    try:
        raw = json.loads((dd / "phase_queues.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for q in raw if isinstance(raw, list) else []:
        wu = (q or {}).get("work_unit") or {}
        if wu.get("status") not in (None, "planned", "queued", "pending"):
            continue
        phase = str(q.get("target_phase") or "")
        item = {"name": wu.get("name") or "Work", "phase": phase,
                "starts_hour": PHASE_START.get(phase),
                "minutes": wu.get("estimated_duration_minutes"),
                "category": wu.get("category") or "", "description": wu.get("description") or ""}
        if with_why:
            item["focus"] = wu.get("focus") or ""
            item["motivation"] = wu.get("motivation") or ""
        out.append(item)
    order = list(PHASE_START)
    return sorted(out, key=lambda i: order.index(i["phase"]) if i["phase"] in order else 99)


def build(days: int = 7, data_dir: Optional[Path] = None, now: Optional[datetime] = None,
          record_sources: Optional[Dict[str, Any]] = None,
          db: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    """`record_sources` go to record.build (plans, reach_outs, repo) and `db` stands in for
    her database: the demo daemon (demo_daemon.py) passes its own, so nothing live is read."""
    dd = _data_dir(data_dir)
    now = now or datetime.now()
    since_dt = now - timedelta(days=days)
    since = since_dt.isoformat(timespec="seconds")
    said = answers(data_dir)
    entries: List[Dict[str, Any]] = []
    unavailable: List[str] = []

    def take(name: str, fn: Callable[[], List[Dict[str, Any]]]) -> None:
        try:
            entries.extend(fn())
        except Exception as e:  # one missing source never hides the others
            unavailable.append(f"{name}: {e}")

    import record
    take("record", lambda: record.build(days, data_dir=dd, now=now, **(record_sources or {}))["entries"])
    c = db if db is not None else _db(dd)
    threads: List[Dict[str, Any]] = []
    if said.get("sessions") == "yes":
        take("sessions", lambda: _sessions(dd, since_dt))
        try:   # the threads she started: her wakes, drawn across days (Plans 2c1a26fb)
            threads = chains(dd, since_dt, [e for e in entries if e.get("kind") == "sessions"])
        except Exception as e:
            unavailable.append(f"threads: {e}")
    if c is not None:
        if said.get("journals") == "yes":
            take("journals", lambda: _journals(c, since))
        if said.get("dreams") == "yes":
            take("dreams", lambda: _dreams(c, since))
        if said.get("self_model") == "yes":
            take("self_model", lambda: _self_model(c, since))
        if db is None:
            c.close()
    entries.sort(key=lambda e: str(e.get("at") or ""))
    kinds = {**record.KIND_WORDS, **KINDS}
    return {"daemon": os.getenv("CASS_DAEMON_NAME", "Cass"), "days": days, "answers": said,
            "kinds": kinds, "entries": entries, "unavailable": unavailable,
            "coming_up": _coming_up(dd, said.get("sessions") == "yes"), "threads": threads}
