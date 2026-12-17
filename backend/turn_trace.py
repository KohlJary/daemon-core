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
    return {"sections": sections, "cut": [str(c) for c in (log.get("prompt_cut") or [])]}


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
