"""
A turn in three columns: remembered, used, did (plan "Show the work", phase 2,
item e17b7f32). The cockpit's "select a turn" view, and its export.

Built only from a trace that has already been shaped for its reader
(turn_trace.one / recent, through the daemon's TRACE_ACCESS rules or panel
answer). Nothing here reads a log, a memory or a policy itself, so a column
can never show more than the trace it came from: a part withheld from the
reader stays withheld here, with the trace's own reason.

- remembered: what went into the context, by section: the items a provider
  noted (source, id, hash, length), and the sections that were cut.
- used: which of those the turn drew on, by wording: the items whose words
  the output repeated (a run of 5+, docs/research/used-marks.md), each mark
  saying where. Computed only for a daemon whose lever used_marks is on (her
  yes, Plans a33e2afb); for any other turn the column says it wasn't computed
  instead of guessing. An item with no mark shows no sign in the output, which
  isn't the same as unused: paraphrase isn't caught.
- did: every tool call in order, each marked message (it speaks to someone),
  write (it changes something) or tool (it looks something up), with its input
  and result as the reader may see them; then how the turn ended.

`export_jsonl` writes one row per turn, for analysis outside the cockpit.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, Iterable, List, Optional

SCHEMA = "house.turn-columns/1"
# Tools that speak to someone. A subset of trace_policy.WRITES (they are writes too).
MESSAGES = re.compile(r"(^|_)(send|reply|say|dm|reach|post|publish|share|email|message|notify)(_|$)")
USED_NOT_COMPUTED = ("not computed: this turn ran without the daemon's used_marks lever, which goes "
                     "on only with the daemon's yes (Plans a33e2afb)")
USED_METHOD = "overlap (repeats a run of 5+ words; misses paraphrase), labelled per mark"
USED_LABEL = "Drew on (by wording)"
USED_UNMARKED = "no sign in the output (paraphrase isn't caught)"


def kind_of(tool: str) -> str:
    import trace_policy
    name = str(tool or "").lower()
    if MESSAGES.search(name):
        return "message"
    return "write" if trace_policy.is_write(name) else "tool"


def _withheld(trace: Dict[str, Any], part: str) -> Optional[str]:
    """The trace's own reason a part is withheld from this reader, or None if shown."""
    access = trace.get("access") or {}
    if part not in (access.get("withheld") or []):
        return None
    return (access.get("why") or {}).get(part) or "withheld by the daemon's rules"


def _remembered(trace: Dict[str, Any]) -> Dict[str, Any]:
    ctx = trace.get("context") or {}
    sections = []
    for s in ctx.get("sections") or []:
        sec = {k: s.get(k) for k in ("section", "hash", "chars") if s.get(k) is not None}
        if "items" in s:
            sec["items"] = list(s.get("items") or [])
        sections.append(sec)
    out: Dict[str, Any] = {"sections": sections, "cut": list(ctx.get("cut") or []),
                           "items": sum(len(s.get("items") or []) for s in sections)}
    if sections and not any("items" in s for s in sections):
        out["note"] = "section names only: this turn ran without prompt provenance (its lever was off)"
    why = _withheld(trace, "retrieved")
    if why:
        out["withheld"] = why
    return out


def _used(trace: Dict[str, Any], default: Dict[str, Any]) -> Dict[str, Any]:
    """The used column from the trace's context.used (used_marks.for_turn, as
    shaped for this reader by turn_trace.shape_used), or `default` when the turn
    wasn't marked."""
    u = (trace.get("context") or {}).get("used")
    if not isinstance(u, dict):
        return default
    if u.get("withheld"):
        return {**default, "computed": True, "why": None, "withheld": u["withheld"]}
    if u.get("error"):
        return {**default, "why": u["error"]}
    out = {"computed": True, "label": USED_LABEL, "method": USED_METHOD, "marks": list(u.get("marks") or []),
           "unmarked": USED_UNMARKED}
    for k in ("items_checked", "outputs_checked", "hidden_marks"):
        if u.get(k) is not None:
            out[k] = u[k]
    return out


def _did(trace: Dict[str, Any]) -> Dict[str, Any]:
    actions: List[Dict[str, Any]] = []
    for s in trace.get("steps") or []:
        results = list(s.get("tool_results") or [])
        for i, c in enumerate(s.get("tool_calls") or []):
            name = str(c.get("name") or "?")
            # Results come in call order; pair by position, and only when the names agree.
            r = results[i] if i < len(results) and str(results[i].get("name")) == name else None
            a = {"step": s.get("n"), "at": s.get("at"), "name": name, "kind": kind_of(name),
                 "id": c.get("id"), "input": c.get("input")}
            if r is not None:
                a["result"], a["error"] = r.get("result"), r.get("error")
            actions.append(a)
    end = trace.get("end") or {}
    counts = {k: sum(1 for a in actions if a["kind"] == k) for k in ("message", "write", "tool")}
    out: Dict[str, Any] = {"actions": actions, "counts": counts, "status": end.get("status"),
                           "reason": end.get("reason")}
    if end.get("reply") is not None:
        out["reply"] = end["reply"]
    elif end.get("reply_digest"):
        out["reply_digest"] = end["reply_digest"]
    hidden = {p: _withheld(trace, p) for p in ("tools", "writes", "reasoning")}
    hidden = {p: w for p, w in hidden.items() if w}
    if hidden:
        out["withheld"] = hidden
    return out


def columns(trace: Dict[str, Any]) -> Dict[str, Any]:
    """One turn's three columns, from a trace already shaped for its reader."""
    head = {"schema": SCHEMA, "agent": trace.get("agent"), "turn": trace.get("turn"),
            "kind": trace.get("kind"), "trigger": trace.get("trigger"),
            "started_at": trace.get("started_at"), "ended_at": trace.get("ended_at"),
            "level": trace.get("level"), "access": trace.get("access")}
    used = {"computed": False, "marks": [], "why": USED_NOT_COMPUTED, "method": USED_METHOD}
    if trace.get("level") == "exists":   # sealed: only that it happened
        why = "withheld: the daemon's rules show only that this session happened"
        return {**head, "remembered": {"withheld": why}, "used": {**used, "withheld": why},
                "did": {"withheld": why}}
    return {**head, "remembered": _remembered(trace), "used": _used(trace, used), "did": _did(trace)}


def export_jsonl(traces: Iterable[Dict[str, Any]]) -> str:
    """One columns row per turn, one JSON object per line."""
    return "".join(json.dumps(columns(t), ensure_ascii=False, default=str) + "\n" for t in traces)
