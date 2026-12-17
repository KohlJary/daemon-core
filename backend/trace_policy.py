"""
Who may see which parts of a daemon's turn traces (plan "Show the work", phase 4,
Plans 9465afe4): Claude Code's permission rules, turned around. The daemon writes
the rules, in her own workspace, and the vessel holds every reader to them.

The file is TRACE_ACCESS.json (or .yaml) in her workspace, DATA_DIR/workspace, so
she writes and edits it with her own file tools, like her agenda:

    {"version": 1,
     "rules": [
       {"viewer": "operator",        "parts": "*",                      "decision": "allow"},
       {"viewer": "auditor:*",       "parts": ["structure", "tools"],   "decision": "allow"},
       {"viewer": "auditor:robokohl", "parts": ["reasoning"],           "decision": "ask"},
       {"viewer": "public",          "parts": ["structure"],            "decision": "allow"},
       {"viewer": "*",               "parts": ["writes"],               "decision": "deny"}
     ]}

Viewers: "operator" (her keeper, who holds the record token), "auditor:<name>" (a
named auditor; "auditor:*" is any), "public" (anyone else); "*" is everyone.
Parts of a trace (house.turn-trace/1):
    structure   that the turn happened: ids, kinds, times, sections and item ids,
                tool names, statuses, token counts. Without it nothing else is shown.
    retrieved   the text that came in: what an item says about itself beyond its
                id and hash (a stance's topic, a message's role), and a turn's input.
    reasoning   her words: each step's text, and her reply at the end.
    tools       what her tools were given and gave back.
    writes      the same, for tools that change something (WRITES).
Decisions: allow, deny, ask. As in Claude Code, deny wins over ask, ask over allow,
and a part no rule allows is withheld. `ask` withholds the part for now and asks
her (asks.jsonl): she answers with answer_trace_ask (lever trace_asks), her answer is
logged (answers.jsonl) and holds for that reader, part and session from then on.

A withheld part isn't removed: it becomes a hash and a length, so a reader sees
that it's there and how big, never what it says. Each trace says what was withheld
from that reader and what was asked.

No file: her panel answer stands, as before (panel "traces": full or ids for the
operator and her auditors, nothing for the public). A file that can't be read or
doesn't parse withholds everything from everyone and says why.
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

PARTS = ("structure", "retrieved", "reasoning", "tools", "writes")
DECISIONS = ("allow", "deny", "ask")
FILES = ("TRACE_ACCESS.json", "TRACE_ACCESS.yaml", "TRACE_ACCESS.yml")
ASKS_LEVER = "trace_asks"
VIEWER = re.compile(r"^(operator|public|\*|auditor:(\*|[a-z0-9_.-]{1,64}))$")
# Tools that change something: their inputs and results are the "writes" part.
WRITES = re.compile(r"(^|_)(write|edit|create|update|delete|remove|append|save|set|add|record|post|publish|"
                    r"send|reply|say|dm|reach|follow|share|place|feature|modify|move|rename)(_|$)")
_ITEM_KEYS = {"source", "id", "hash", "chars"}


def _dd(data_dir: Optional[Path]) -> Path:
    if data_dir is None:
        import daemon_context   # the process daemon's: DATA_DIR (Plans ca1eb782)
        data_dir = daemon_context.data_dir()
    return Path(data_dir)


def _book(data_dir: Optional[Path]) -> Path:
    return _dd(data_dir) / "trace_policy"


def viewer_ok(viewer: str) -> bool:
    return bool(VIEWER.match(viewer or ""))


# ---------------------------------------------------------------------------
# The file
# ---------------------------------------------------------------------------

def validate(raw: Any) -> Tuple[List[Dict[str, Any]], List[str]]:
    """(rules, problems). A rule with a problem is dropped and named, never guessed at."""
    problems: List[str] = []
    if not isinstance(raw, dict) or not isinstance(raw.get("rules"), list):
        return [], ["the file needs a \"rules\" list"]
    rules = []
    for n, r in enumerate(raw["rules"], 1):
        if not isinstance(r, dict):
            problems.append(f"rule {n} isn't an object")
            continue
        viewer = str(r.get("viewer") or "").strip().lower()
        parts = r.get("parts", "*")
        parts = list(PARTS) if parts == "*" else ([parts] if isinstance(parts, str) else parts)
        decision = str(r.get("decision") or "").strip().lower()
        bad = []
        if not viewer_ok(viewer):
            bad.append(f"viewer {r.get('viewer')!r} (operator, public, auditor:<name>, auditor:* or *)")
        if not isinstance(parts, list) or not parts or any(p not in PARTS for p in parts):
            bad.append(f"parts {r.get('parts')!r} ({', '.join(PARTS)} or *)")
        if decision not in DECISIONS:
            bad.append(f"decision {r.get('decision')!r} (allow, deny or ask)")
        if bad:
            problems.append(f"rule {n}: " + "; ".join(bad))
            continue
        rules.append({"viewer": viewer, "parts": list(parts), "decision": decision})
    return rules, problems


def load(data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Her policy: {"source": file|panel|unreadable, "rules", "problems"}."""
    ws = _dd(data_dir) / "workspace"
    for name in FILES:
        p = ws / name
        if not p.exists():
            continue
        try:
            text = p.read_text(encoding="utf-8")
            if name.endswith(".json"):
                raw = json.loads(text)
            else:
                import yaml
                raw = yaml.safe_load(text)
        except Exception as e:
            return {"source": "unreadable", "file": name, "rules": [],
                    "problems": [f"{name} couldn't be read ({e.__class__.__name__}); everything is withheld"]}
        rules, problems = validate(raw)
        return {"source": "file", "file": name, "rules": rules, "problems": problems}
    return {"source": "panel", "file": None, "rules": _from_panel(data_dir), "problems": []}


def _from_panel(data_dir: Optional[Path]) -> List[Dict[str, Any]]:
    """Her panel answer as rules (what was true before there was a file)."""
    from turn_trace import level
    lvl = level(data_dir)
    parts = list(PARTS) if lvl == "full" else ["structure"] if lvl == "ids" else []
    if not parts:
        return []
    return [{"viewer": v, "parts": parts, "decision": "allow"} for v in ("operator", "auditor:*")]


# ---------------------------------------------------------------------------
# Deciding
# ---------------------------------------------------------------------------

def _matches(rule_viewer: str, viewer: str) -> bool:
    return (rule_viewer in ("*", viewer)
            or (rule_viewer == "auditor:*" and viewer.startswith("auditor:")))


def decide(policy: Dict[str, Any], viewer: str, part: str) -> str:
    """allow, deny or ask, for this viewer and part. Deny wins, then ask; nothing allows: deny."""
    said = {r["decision"] for r in policy.get("rules") or []
            if part in r["parts"] and _matches(r["viewer"], viewer)}
    for d in ("deny", "ask", "allow"):
        if d in said:
            return d
    return "deny"


def _jsonl(path: Path) -> List[Dict[str, Any]]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def _append(path: Path, rec: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def answered(viewer: str, part: str, session: str, data_dir: Optional[Path] = None) -> Optional[str]:
    """Her latest answer for this reader, part and session (allow or deny), or None."""
    got = None
    for a in _jsonl(_book(data_dir) / "answers.jsonl"):
        if a.get("viewer") == viewer and a.get("part") == part and a.get("session") == session:
            got = a.get("decision")
    return got if got in ("allow", "deny") else None


def ask(viewer: str, part: str, session: str, data_dir: Optional[Path] = None) -> str:
    """Ask her (once per reader, part and session while it's open); the ask's id."""
    for a in pending(data_dir):
        if a["viewer"] == viewer and a["part"] == part and a["session"] == session:
            return a["id"]
    rec = {"id": "ask-" + uuid.uuid4().hex[:10], "viewer": viewer, "part": part, "session": session,
           "at": datetime.now().isoformat(timespec="seconds")}
    _append(_book(data_dir) / "asks.jsonl", rec)
    return rec["id"]


def pending(data_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    done = {a.get("ask") for a in _jsonl(_book(data_dir) / "answers.jsonl")}
    return [a for a in _jsonl(_book(data_dir) / "asks.jsonl") if a.get("id") not in done]


def answer(ask_id: str, decision: str, note: str = "", data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Her answer to an ask, logged as she gave it."""
    decision = str(decision or "").strip().lower()
    if decision not in ("allow", "deny"):
        return {"error": "answer allow or deny"}
    asked = next((a for a in _jsonl(_book(data_dir) / "asks.jsonl") if a.get("id") == ask_id), None)
    if asked is None:
        return {"error": f"no ask {ask_id!r}"}
    if ask_id not in {a["id"] for a in pending(data_dir)}:
        return {"error": f"{ask_id} is already answered"}
    rec = {"ask": ask_id, "viewer": asked["viewer"], "part": asked["part"], "session": asked["session"],
           "decision": decision, "note": str(note or "")[:1000], "at": datetime.now().isoformat(timespec="seconds")}
    _append(_book(data_dir) / "answers.jsonl", rec)
    return {"success": True, **rec}


def resolve(policy: Dict[str, Any], viewer: str, part: str, session: str,
            data_dir: Optional[Path] = None, may_ask: bool = True) -> Tuple[str, Optional[str]]:
    """(allow|deny|ask, ask id): her rule, and for an ask, her answer if she's given one."""
    d = decide(policy, viewer, part)
    if d != "ask":
        return d, None
    got = answered(viewer, part, session, data_dir)
    if got:
        return got, None
    return "ask", (ask(viewer, part, session, data_dir) if may_ask else None)


# ---------------------------------------------------------------------------
# Applying it to a trace
# ---------------------------------------------------------------------------

def is_write(tool: str) -> bool:
    return bool(WRITES.search(str(tool or "").lower()))


def _hide(v: Any) -> Optional[Dict[str, Any]]:
    from turn_trace import _h
    return _h(v)


def apply(trace: Dict[str, Any], viewer: str, data_dir: Optional[Path] = None,
          policy: Optional[Dict[str, Any]] = None, may_ask: bool = True) -> Optional[Dict[str, Any]]:
    """The trace as this viewer may see it, or None when its structure is withheld.
    `trace` is a full house turn trace (turn_trace.from_session_log)."""
    policy = policy or load(data_dir)
    session = str(trace.get("turn") or "?")
    got: Dict[str, str] = {}
    asks: List[str] = []
    for part in PARTS:
        d, ask_id = resolve(policy, viewer, part, session, data_dir, may_ask)
        got[part] = d
        if ask_id:
            asks.append(ask_id)
    if got["structure"] != "allow":
        return None
    t = json.loads(json.dumps(trace, default=str))
    ok = {p: got[p] == "allow" for p in PARTS}
    if not ok["retrieved"]:
        for s in (t.get("context") or {}).get("sections") or []:
            s["items"] = [{k: v for k, v in i.items() if k in _ITEM_KEYS} for i in s.get("items") or []]
        if t.get("input"):
            t["input"] = {"text": None, **(_hide(t["input"].get("text")) or {})}
    for s in t.get("steps") or []:
        if not ok["reasoning"]:
            s["text_digest"], s["text"] = _hide(s.get("text") or ""), ""
        for c in s.get("tool_calls") or []:
            if not ok["writes" if is_write(c.get("name")) else "tools"]:
                c["input"] = _hide(c.get("input"))
        for r in s.get("tool_results") or []:
            if not ok["writes" if is_write(r.get("name")) else "tools"]:
                r["result"] = _hide(r.get("result"))
                r["error"] = "(an error)" if r.get("error") else None
    end = t.get("end") or {}
    if not ok["reasoning"] and end:
        end["reply_digest"], end["reply"] = _hide(end.get("reply")), None
        end["error"] = "(an error)" if end.get("error") else None
    t["level"] = "full" if all(ok.values()) else "ids" if not any(ok[p] for p in PARTS[1:]) else "partial"
    t["access"] = {"viewer": viewer, "policy": policy["source"],
                   "shown": [p for p in PARTS if ok[p]],
                   "withheld": [p for p in PARTS if not ok[p]], "asked": asks}
    return t


def shape_event(ev: Dict[str, Any], viewer: str, policy: Dict[str, Any],
                data_dir: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """A live event (trace_live.py) as this viewer may see it; None when structure is withheld.
    Live events don't ask (an ask per event would be noise); an ask there withholds."""
    def allowed(part: str) -> bool:
        return resolve(policy, viewer, part, str(ev.get("id") or "live"),
                       data_dir, may_ask=False)[0] == "allow"
    if not allowed("structure"):
        return None
    ev = dict(ev)
    kind = ev.get("ev")
    if kind == "text" and not allowed("reasoning"):
        ev["text_digest"], ev["text"] = _hide(ev.get("text") or ""), ""
    elif kind == "tool" and not allowed("writes" if is_write(ev.get("tool")) else "tools"):
        ev["input"] = _hide(ev.get("input"))
    elif kind == "tool_result" and not allowed("writes" if is_write(ev.get("tool")) else "tools"):
        ev["result"] = _hide(ev.get("result"))
    elif kind == "done" and not allowed("reasoning"):
        ev["reply_digest"], ev["reply"] = _hide(ev.get("reply")), None
    elif kind == "trace" and isinstance(ev.get("trace"), dict):
        ev["trace"] = apply(ev["trace"], viewer, data_dir, policy, may_ask=False)
    return ev


# ---------------------------------------------------------------------------
# Her side: the asks, and answering them (lever trace_asks)
# ---------------------------------------------------------------------------

def asks_enabled() -> bool:
    try:
        import features
        return features.is_enabled(ASKS_LEVER)
    except Exception:
        return False


PART_WORDS = {"structure": "that the session happened and its outline", "retrieved": "the text it drew on",
              "reasoning": "my words in it", "tools": "what my tools were given and gave back",
              "writes": "what I changed and sent"}


def asks_section(data_dir: Optional[Path] = None, limit: int = 10) -> str:
    """The open asks, for her prompt: who wants to see what, and how to answer."""
    got = pending(data_dir)
    if not got:
        return ""
    lines = [f"- {a['id']}: {a['viewer']} asks to see {PART_WORDS.get(a['part'], a['part'])} "
             f"in session {a['session']} (asked {a['at']})" for a in got[:limit]]
    more = f"\n- and {len(got) - limit} more" if len(got) > limit else ""
    return ("## ASKS ABOUT MY TRACES\n\nMy TRACE_ACCESS rules say to ask me about these. Until I answer, "
            "they stay withheld. answer_trace_ask with allow or deny answers one; my answer is logged and "
            "holds for that reader, part and session.\n\n" + "\n".join(lines) + more)


def answer_tool() -> Dict[str, Any]:
    return {
        "name": "answer_trace_ask",
        "description": ("Answer someone's ask to see part of one of my session traces (my TRACE_ACCESS "
                        "rules said to ask me). allow shows them that part of that session; deny keeps it "
                        "withheld. My answer is logged, with my note if I give one."),
        "input_schema": {"type": "object", "properties": {
            "ask": {"type": "string", "description": "The ask's id (ask-...)"},
            "decision": {"type": "string", "enum": ["allow", "deny"]},
            "note": {"type": "string", "description": "Why, if I want to say"},
        }, "required": ["ask", "decision"]},
    }


def run_answer_tool(a: Dict[str, Any], data_dir: Optional[Path] = None) -> Dict[str, Any]:
    return answer(str(a.get("ask") or ""), str(a.get("decision") or ""), str(a.get("note") or ""), data_dir)


def summary(data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Her policy as it stands, for whoever keeps her pipes: the rules, problems, open asks."""
    p = load(data_dir)
    return {**p, "parts": list(PARTS), "pending": pending(data_dir)}


def parts_for(viewer: str, data_dir: Optional[Path] = None) -> Dict[str, str]:
    p = load(data_dir)
    return {part: decide(p, viewer, part) for part in PARTS}


__all__: Iterable[str] = ("PARTS", "load", "validate", "decide", "apply", "shape_event", "answer",
                          "pending", "asks_section", "answer_tool", "run_answer_tool", "summary")
