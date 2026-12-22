"""
A daemon-core turn as a house turn trace (plan "Show the work", phase 1, item c47aee3b).

The house's one shape for a turn, shared with Pandemonium: what went into the
context, the steps (text, tool calls, what came back), how it ended, and the
tokens. The shape is docs/schemas/turn-trace-1.schema.json; Pandemonium keeps
a byte-identical copy (pandemonium/turn-trace-1.schema.json), and each repo's
tests pin its sha256 (SCHEMA_SHA256 here, the same constant there), so a change
to one copy fails until both are changed together.

`from_session_log` reads a session log as the session runner writes it (loop
sessions and the older runner's), so every log already on disk reads as a
trace too. It only reshapes what the log has: nothing is looked up, and a
field the log doesn't carry is null. The context's items come from the log's
prompt_provenance (prompt_provenance.py, lever off by default); without it the
sections are names only.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = "house.turn-trace/1"
SCHEMA_FILE = Path(__file__).resolve().parent.parent / "docs" / "schemas" / "turn-trace-1.schema.json"
# The same constant is in Pandemonium's tests/test_trace.py.
SCHEMA_SHA256 = "25aef9631b2a5106ebe822492de512bc00fb1a4b8e7a2b0923844c3dc1f9d08d"
STATUSES = ("completed", "max_turns", "interrupted", "error")


def schema() -> Dict[str, Any]:
    return json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))


def schema_sha256() -> str:
    return hashlib.sha256(SCHEMA_FILE.read_bytes()).hexdigest()


def _int(v: Any) -> Optional[int]:
    try:
        return int(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def _status(log: Dict[str, Any]) -> Dict[str, Any]:
    raw = log.get("status") or "completed"
    status = raw if raw in STATUSES else "error"
    reason = log.get("end_reason")
    if status != raw:   # a status outside the shared four keeps its own word as the reason
        reason = f"{raw}: {reason}" if reason else raw
    return {"status": status, "reason": reason, "error": log.get("error"), "reply": log.get("summary")}


def _context(log: Dict[str, Any]) -> Dict[str, Any]:
    prov = log.get("prompt_provenance")
    if isinstance(prov, list):
        sections = [{"section": p.get("section") or "?", "hash": p.get("hash"), "chars": _int(p.get("chars")),
                     "items": [i for i in (p.get("items") or []) if isinstance(i, dict) and i.get("source")]}
                    for p in prov if isinstance(p, dict)]
    else:
        sections = [{"section": str(n)} for n in (log.get("prompt_sections") or [])]
    out: Dict[str, Any] = {"sections": sections, "cut": [str(c) for c in (log.get("prompt_cut") or [])]}
    used = log.get("used_marks")
    if isinstance(used, dict):
        out["used"] = _used(used)
    return out


_MARK_KEYS = {"section", "source", "id", "hash", "method"}


def _used(used: Dict[str, Any]) -> Dict[str, Any]:
    """A log's used_marks as the trace keeps them: ids, hashes, where and run
    lengths only (used_marks.for_turn writes nothing else; this makes sure)."""
    marks = []
    for m in used.get("marks") or []:
        if not isinstance(m, dict):
            continue
        mark = {k: m[k] for k in _MARK_KEYS if m.get(k) is not None}
        ov = m.get("overlap") if isinstance(m.get("overlap"), dict) else None
        if ov:
            mark["overlap"] = {"where": [str(w) for w in ov.get("where") or []],
                               "longest_run_words": _int(ov.get("longest_run_words"))}
        marks.append(mark)
    out = {"method": str(used.get("method") or "overlap"), "marks": marks}
    for k in ("phrase_words", "items_checked", "outputs_checked"):
        if _int(used.get(k)) is not None:
            out[k] = _int(used.get(k))
    if used.get("error"):
        out["error"] = str(used["error"])[:200]
    return out


def shape_used(t: Dict[str, Any], ok: Dict[str, bool], reasons: Dict[str, str],
               is_write: Any = None) -> None:
    """Shape a trace's used marks for a reader, in place. A mark says her words
    repeated an item's, so it needs `reasoning`; a place that's a tool call's
    input also needs that call's part (tools, or writes). Without reasoning the
    whole block is withheld with the reason; a mark whose every place is hidden
    goes, and the count of marks hidden that way is kept."""
    ctx = t.get("context") or {}
    used = ctx.get("used")
    if not isinstance(used, dict):
        return
    if not ok.get("reasoning"):
        ctx["used"] = {"method": used.get("method"),
                       "withheld": reasons.get("reasoning") or "withheld by the daemon's rules"}
        return
    if is_write is None:
        from trace_policy import is_write
    kept, hidden = [], 0
    for m in used.get("marks") or []:
        ov = m.get("overlap") or {}
        where = [w for w in ov.get("where") or []
                 if not w.startswith("tool:") or ok.get("writes" if is_write(w[5:]) else "tools")]
        if not where:
            hidden += 1
            continue
        kept.append({**m, "overlap": {**ov, "where": where}})
    used["marks"] = kept
    if hidden:
        used["hidden_marks"] = hidden


def _step(t: Dict[str, Any], n: int) -> Dict[str, Any]:
    calls = [{"id": c.get("id"), "name": str(c.get("name") or c.get("tool") or "?"), "input": c.get("input")}
             for c in (t.get("tool_calls") or []) if isinstance(c, dict)]
    results = []
    for r in t.get("tool_results") or []:
        if not isinstance(r, dict):
            continue
        res = r.get("result", r.get("content"))
        err = res.get("error") if isinstance(res, dict) and isinstance(res.get("error"), str) else None
        results.append({"name": str(r.get("tool_name") or r.get("name") or "?"), "result": res, "error": err})
    usage = t.get("token_usage") if isinstance(t.get("token_usage"), dict) else None
    return {
        "n": _int(t.get("turn_number")) or n,
        "at": t.get("timestamp"),
        "text": str(t.get("content") or ""),
        "tool_calls": calls,
        "tool_results": results,
        "tokens": {"input": _int(usage.get("input")), "output": _int(usage.get("output"))} if usage else None,
    }


def from_session_log(log: Dict[str, Any], agent: str) -> Dict[str, Any]:
    """A session log (SessionResult.to_dict, as saved) as a house turn trace."""
    turns = [t for t in (log.get("turns") or []) if isinstance(t, dict)]
    return {
        "schema": SCHEMA,
        "source": "daemon-core",
        "agent": str(agent),
        "turn": str(log.get("session_id") or "?"),
        "session": None,
        "kind": str(log.get("kind") or "session"),
        "trigger": log.get("trigger") or log.get("session_type"),
        "started_at": log.get("started_at"),
        "ended_at": log.get("completed_at"),
        "model": log.get("model"),
        "input": None,
        "context": _context(log),
        "steps": [_step(t, i + 1) for i, t in enumerate(turns)],
        "end": _status(log),
        "tokens": {"input": _int(log.get("total_input_tokens")), "output": _int(log.get("total_output_tokens")),
                   "cache_read": _int(log.get("cache_read_tokens")), "cache_write": _int(log.get("cache_write_tokens"))},
    }


# ---------------------------------------------------------------------------
# Reading them: GET /record/traces (routes/traces.py), behind the record token,
# at the level the daemon chose (panel.TRACE_LEVELS; her panel settings).
# ---------------------------------------------------------------------------

import re
from datetime import datetime, timedelta

LOGS = "session_logs"           # DATA_DIR/session_logs/<type>/<YYYY-MM-DD>/<stamp>_<session_id>.json
SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
MAX_TRACES = 100


def _dd(data_dir: Optional[Path]) -> Path:
    if data_dir is None:
        import daemon_context   # the process daemon's: DATA_DIR (Plans ca1eb782)
        data_dir = daemon_context.data_dir()
    return Path(data_dir)


def level(data_dir: Optional[Path] = None) -> str:
    """The daemon's own answer: not_yet (the default), no, ids or full."""
    import panel
    return panel.settings(data_dir).get("traces", "not_yet")


def _h(v: Any) -> Optional[Dict[str, Any]]:
    if v is None:
        return None
    text = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, sort_keys=True, default=str)
    return {"hash": hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:16], "chars": len(text)}


def ids_only(trace: Dict[str, Any]) -> Dict[str, Any]:
    """The trace with no words: step text, tool inputs and results, and the reply
    become hashes and lengths; tool names, ids, the context's sections and items
    (their source, id, hash and length only), statuses and tokens stay."""
    t = json.loads(json.dumps(trace, default=str))
    # An item can carry words in its metadata (prompt_provenance.note's **meta: a topic,
    # a title), so keep only its id-and-hash keys, the same as trace_policy does.
    from trace_policy import _ITEM_KEYS
    for sec in (t.get("context") or {}).get("sections") or []:
        if "items" in sec:
            sec["items"] = [{k: v for k, v in i.items() if k in _ITEM_KEYS} for i in sec.get("items") or []]
    for s in t["steps"]:
        s["text_digest"] = _h(s.get("text") or "")
        s["text"] = ""
        for c in s["tool_calls"]:
            c["input"] = _h(c.get("input"))
        if s.get("tool_results") is not None:
            for r in s["tool_results"]:
                r["result"] = _h(r.get("result"))
                r["error"] = "(an error)" if r.get("error") else None
    end = t["end"]
    end["reply_digest"], end["reply"] = _h(end.get("reply")), None
    end["error"] = "(an error)" if end.get("error") else None
    if t.get("input"):
        t["input"] = {"text": None, **(_h(t["input"].get("text")) or {})}
    shape_used(t, {"structure": True}, {"reasoning": "redacted by the daemon's panel answer: ids"})
    t["level"] = "ids"
    return t


def _files(dd: Path, since: datetime, now: datetime) -> List[Path]:
    root = dd / LOGS
    if not root.exists():
        return []
    out: List[Path] = []
    for back in range((now.date() - since.date()).days + 1):
        day = (since + timedelta(days=back)).strftime("%Y-%m-%d")
        out += root.glob(f"*/{day}/*.json")
    return sorted(out, key=lambda p: p.name, reverse=True)


def _shaped(log: Dict[str, Any], agent: str, lvl: str) -> Dict[str, Any]:
    t = from_session_log(log, agent)
    return ids_only(t) if lvl == "ids" else {**t, "level": "full"}


def _agent() -> str:
    import os
    return os.getenv("CASS_DAEMON_NAME", "Cass")


def _for(log: Dict[str, Any], agent: str, dd: Path, viewer: str, policy: Dict[str, Any],
         may_ask: bool) -> Optional[Dict[str, Any]]:
    """One log's trace as this viewer may see it (trace_policy.py), or None."""
    import trace_policy
    if policy["source"] == "panel":   # no TRACE_ACCESS file: her panel answer, as before
        lvl = level(dd)
        if lvl not in ("ids", "full") or trace_policy.decide(policy, viewer, "structure") != "allow":
            return None
        t = _shaped(log, agent, lvl)
        withheld = [] if lvl == "full" else [p for p in trace_policy.PARTS if p != "structure"]
        reason = f"redacted by the daemon's panel answer: {lvl}"
        t["access"] = {"viewer": viewer, "policy": "panel", "posture": None,
                       "shown": [p for p in trace_policy.PARTS if p not in withheld], "withheld": withheld,
                       "why": {p: reason for p in withheld}, "asked": []}
        return t
    return trace_policy.apply(from_session_log(log, agent), viewer, dd, policy, may_ask=may_ask)


def recent(days: int = 7, limit: int = 20, data_dir: Optional[Path] = None,
           now: Optional[datetime] = None, viewer: str = "operator") -> Dict[str, Any]:
    """Her sessions' traces from the last `days`, newest first, as `viewer` may see them
    (her TRACE_ACCESS rules, or her panel level when she has none). A list doesn't ask her;
    opening one session (one()) does."""
    import trace_policy
    dd, now = _dd(data_dir), now or datetime.now()
    lvl = level(dd)
    policy = trace_policy.load(dd)
    out: Dict[str, Any] = {"daemon": _agent(), "schema": SCHEMA, "level": lvl, "days": days, "traces": [],
                           "unreadable": 0, "viewer": viewer, "policy": policy["source"]}
    if policy["problems"]:
        out["policy_problems"] = policy["problems"]
    if policy["source"] == "panel" and lvl not in ("ids", "full"):
        out["note"] = ("She hasn't said how much of her traces may be read." if lvl == "not_yet"
                       else "She said no to reading her traces.")
        return out
    for f in _files(dd, now - timedelta(days=days), now):
        if len(out["traces"]) >= min(limit, MAX_TRACES):
            break
        try:
            t = _for(json.loads(f.read_text(encoding="utf-8")), out["daemon"], dd, viewer, policy, False)
        except (OSError, ValueError, TypeError, AttributeError):
            out["unreadable"] += 1
            continue
        if t is not None:
            out["traces"].append(t)
    if not out["traces"] and trace_policy.decide(policy, viewer, "structure") != "allow":
        out["note"] = "Her rules don't open her traces to this reader."
    return out


def one(session_id: str, data_dir: Optional[Path] = None, viewer: str = "operator") -> Optional[Dict[str, Any]]:
    """One session's trace as `viewer` may see it; None if there's no such session, or her
    rules (or her panel answer) don't open it to them. A part her rules say to ask about is
    withheld, and she's asked (trace_policy.ask)."""
    import trace_policy
    if not SESSION_ID.match(session_id or ""):
        return None
    dd = _dd(data_dir)
    policy = trace_policy.load(dd)
    if policy["source"] == "panel" and level(dd) not in ("ids", "full"):
        return None
    for f in (dd / LOGS).glob(f"*/*/*_{session_id}.json") if (dd / LOGS).exists() else []:
        try:
            log = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if str(log.get("session_id")) == session_id:
            return _for(log, _agent(), dd, viewer, policy, True)
    return None
