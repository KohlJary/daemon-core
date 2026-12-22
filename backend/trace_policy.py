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

Postures (Plans 8fa3d533): sensible places to start. The file can name one, and her
own rules go on top of it ("posture": "research", "rules": [...]); postures only
allow, so anything she adds can open more, and a deny she adds still wins:
    open      everything, to her operator and any named auditor
    research  structure and her reasoning; the text it drew on, tool inputs and
              results, and writes withheld
    private   structure only: timings, counts, tool names, end reasons; no content
    sealed    nothing beyond that the session happened (when, and its id)
The public gets nothing from any posture; that's hers to add. `start_from(name)`
is a file to start from, and her prompt names the postures when she has no file yet
(with lever trace_asks).

Who governs the file (Plans c3f8a234): one toggle, "governed_by", hers to set.
    daemon            only she edits it (the default, and what a bad value means);
                      her operator can read it, not change it
    daemon+operator   her operator may adjust it too (PUT /record/traces/policy),
                      and every such change is logged with who made it
                      (trace_policy/changes.jsonl), before and after
Flipping it to daemon is always allowed: she edits her own file, and an operator
edit may hand it back but never take it.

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
# Below structure: only that the session happened (its id, kind and when). Allowed
# whenever structure is; on its own it's what "sealed" leaves.
EXISTENCE = "existence"
RULE_PARTS = (EXISTENCE,) + PARTS
DECISIONS = ("allow", "deny", "ask")
FILES = ("TRACE_ACCESS.json", "TRACE_ACCESS.yaml", "TRACE_ACCESS.yml")
ASKS_LEVER = "trace_asks"
GOVERNORS = ("daemon", "daemon+operator")
OPERATOR_BY = re.compile(r"^[A-Za-z0-9_.@ -]{1,64}$")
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
# Postures: where to start
# ---------------------------------------------------------------------------

POSTURES: Dict[str, Dict[str, Any]] = {
    "open": {"parts": list(RULE_PARTS),
             "about": "Everything, to my operator and to any named auditor."},
    "research": {"parts": [EXISTENCE, "structure", "reasoning"],
                 "about": "The outline and my reasoning; the text I drew on, what my tools were given and "
                          "gave back, and what I changed are withheld."},
    "private": {"parts": [EXISTENCE, "structure"],
                "about": "The outline only: when, how long, counts, tool names, how it ended. No content."},
    "sealed": {"parts": [EXISTENCE],
               "about": "Nothing beyond that a session happened, and when."},
}
POSTURE_VIEWERS = ("operator", "auditor:*")


def posture_rules(name: str) -> List[Dict[str, Any]]:
    parts = POSTURES[name]["parts"]
    return [{"viewer": v, "parts": list(parts), "decision": "allow", "from": f"posture {name}"}
            for v in POSTURE_VIEWERS]


def start_from(name: str) -> Dict[str, Any]:
    """A TRACE_ACCESS file to start from: the posture, and an empty list for her own rules."""
    if name not in POSTURES:
        raise ValueError(f"postures are {', '.join(POSTURES)}")
    return {"version": 1, "posture": name, "rules": []}


def postures_section() -> str:
    """For her prompt when she has no file yet: the postures, and how to pick one."""
    lines = [f"- {n}: {p['about']}" for n, p in POSTURES.items()]
    return ("## WHO SEES MY TRACES\n\nI haven't written my trace rules yet, so my panel answer stands. "
            "To pick a posture and edit from there, I write TRACE_ACCESS.json in my workspace, like "
            '{"version": 1, "posture": "private", "rules": []}, and add my own rules '
            '({"viewer": "public" | "operator" | "auditor:<name>" | "auditor:*" | "*", "parts": [...], '
            '"decision": "allow" | "deny" | "ask"}) on top. Deny wins. Only I edit it unless I add '
            '"governed_by": "daemon+operator", which lets my operator adjust it too, every change logged.\n\n' + "\n".join(lines))


# ---------------------------------------------------------------------------
# The file
# ---------------------------------------------------------------------------

def validate(raw: Any) -> Tuple[List[Dict[str, Any]], List[str]]:
    """(rules, problems). A rule with a problem is dropped and named, never guessed at."""
    problems: List[str] = []
    if not isinstance(raw, dict):
        return [], ["the file needs a \"posture\" or a \"rules\" list"]
    rules: List[Dict[str, Any]] = []
    posture = raw.get("posture")
    if posture is not None:
        name = str(posture).strip().lower()
        if name in POSTURES:
            rules += posture_rules(name)
        else:   # never guessed at: no posture's rules, so less is shown, not more
            problems.append(f"posture {posture!r} isn't one of {', '.join(POSTURES)}")
    if raw.get("rules") is None and posture is not None:
        return rules, problems
    if not isinstance(raw.get("rules"), list):
        return rules, problems + ["the file needs a \"rules\" list"]
    for n, r in enumerate(raw["rules"], 1):
        if not isinstance(r, dict):
            problems.append(f"rule {n} isn't an object")
            continue
        viewer = str(r.get("viewer") or "").strip().lower()
        parts = r.get("parts", "*")
        parts = list(RULE_PARTS) if parts == "*" else ([parts] if isinstance(parts, str) else parts)
        decision = str(r.get("decision") or "").strip().lower()
        bad = []
        if not viewer_ok(viewer):
            bad.append(f"viewer {r.get('viewer')!r} (operator, public, auditor:<name>, auditor:* or *)")
        if not isinstance(parts, list) or not parts or any(p not in RULE_PARTS for p in parts):
            bad.append(f"parts {r.get('parts')!r} ({', '.join(RULE_PARTS)} or *)")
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
            return {"source": "unreadable", "file": name, "rules": [], "governed_by": "daemon",
                    "problems": [f"{name} couldn't be read ({e.__class__.__name__}); everything is withheld"]}
        rules, problems = validate(raw)
        posture = str(raw.get("posture") or "").strip().lower() if isinstance(raw, dict) else ""
        gov, gov_problem = _governor(raw)
        return {"source": "file", "file": name, "rules": rules,
                "problems": problems + ([gov_problem] if gov_problem else []),
                "posture": posture if posture in POSTURES else None, "governed_by": gov}
    return {"source": "panel", "file": None, "rules": _from_panel(data_dir), "problems": [],
            "governed_by": "daemon"}


def _governor(raw: Any) -> Tuple[str, Optional[str]]:
    """(governed_by, problem). Missing is "daemon"; a bad value is "daemon" too, and named."""
    if not isinstance(raw, dict) or raw.get("governed_by") is None:
        return "daemon", None
    gov = str(raw.get("governed_by")).strip().lower()
    if gov in GOVERNORS:
        return gov, None
    return "daemon", (f"governed_by {raw.get('governed_by')!r} isn't one of {', '.join(GOVERNORS)}; "
                      "only she edits the file")


def _from_panel(data_dir: Optional[Path]) -> List[Dict[str, Any]]:
    """Her panel answer as rules (what was true before there was a file)."""
    from turn_trace import level
    lvl = level(data_dir)
    parts = list(RULE_PARTS) if lvl == "full" else [EXISTENCE, "structure"] if lvl == "ids" else []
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


def _hide_plain(v: Any) -> Optional[Dict[str, Any]]:
    from turn_trace import _h
    return _h(v)


_hide = _hide_plain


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
    if _denied(policy, viewer, EXISTENCE):   # she said even that it happened isn't theirs
        return None
    if got["structure"] != "allow":
        ex, ask_id = resolve(policy, viewer, EXISTENCE, session, data_dir, may_ask)
        if ex != "allow":
            return None
        out = sealed(trace, viewer, policy["source"], asks + ([ask_id] if ask_id else []))
        out["access"]["why"] = {p: why(policy, viewer, p, got[p], session, data_dir) for p in PARTS}
        out["access"]["posture"] = policy.get("posture")
        return out
    t = json.loads(json.dumps(trace, default=str))
    ok = {p: got[p] == "allow" for p in PARTS}
    reasons = {p: why(policy, viewer, p, got[p], session, data_dir) for p in PARTS if not ok[p]}

    def _hide(v: Any, part: str) -> Optional[Dict[str, Any]]:   # a size, and why it's only a size
        h = _hide_plain(v)
        return {**h, "redacted": reasons[part]} if h is not None else None

    if not ok["retrieved"]:
        for s in (t.get("context") or {}).get("sections") or []:
            s["items"] = [{k: v for k, v in i.items() if k in _ITEM_KEYS} for i in s.get("items") or []]
        if t.get("input"):
            t["input"] = {"text": None, **(_hide(t["input"].get("text"), "retrieved") or {})}
    for s in t.get("steps") or []:
        if not ok["reasoning"]:
            s["text_digest"], s["text"] = _hide(s.get("text") or "", "reasoning"), ""
        for c in s.get("tool_calls") or []:
            part = "writes" if is_write(c.get("name")) else "tools"
            if not ok[part]:
                c["input"] = _hide(c.get("input"), part)
        for r in s.get("tool_results") or []:
            part = "writes" if is_write(r.get("name")) else "tools"
            if not ok[part]:
                r["result"] = _hide(r.get("result"), part)
                r["error"] = "(an error)" if r.get("error") else None
    end = t.get("end") or {}
    if not ok["reasoning"] and end:
        end["reply_digest"], end["reply"] = _hide(end.get("reply"), "reasoning"), None
        end["error"] = "(an error)" if end.get("error") else None
    from turn_trace import shape_used
    shape_used(t, ok, reasons, is_write)
    t["level"] = "full" if all(ok.values()) else "ids" if not any(ok[p] for p in PARTS[1:]) else "partial"
    t["access"] = {"viewer": viewer, "policy": policy["source"],
                   "shown": [p for p in PARTS if ok[p]],
                   "withheld": [p for p in PARTS if not ok[p]], "why": reasons,
                   "posture": policy.get("posture"), "asked": asks}
    return t


def why(policy: Dict[str, Any], viewer: str, part: str, decision: str, session: str,
        data_dir: Optional[Path] = None) -> str:
    """Why a part was withheld from this reader, in words a cockpit can show as they are
    ("redacted by the daemon's policy: private")."""
    src = policy.get("source")
    if src == "unreadable":
        return "withheld: the daemon's policy file couldn't be read"
    if src == "panel":
        from turn_trace import level
        return f"redacted by the daemon's panel answer: {level(data_dir)}"
    if decision == "ask":
        return "withheld until the daemon answers: her policy says to ask her first"
    if _denied(policy, viewer, part):
        return "redacted by the daemon's policy: denied by her own rule"
    if decide(policy, viewer, part) == "ask":
        return "redacted by the daemon's answer: she said no when asked"
    posture = policy.get("posture")
    return f"redacted by the daemon's policy: {posture}" if posture else \
        "redacted by the daemon's policy: no rule of hers allows it"


def _denied(policy: Dict[str, Any], viewer: str, part: str) -> bool:
    return any(r["decision"] == "deny" and part in r["parts"] and _matches(r["viewer"], viewer)
               for r in policy.get("rules") or [])


def sealed(trace: Dict[str, Any], viewer: str, source: str, asks: List[str]) -> Dict[str, Any]:
    """Only that the session happened: its id, kind and when (posture "sealed"). Not a
    turn trace (no steps, no end); level "exists" says so."""
    return {"schema": trace.get("schema"), "source": trace.get("source"), "agent": trace.get("agent"),
            "turn": trace.get("turn"), "kind": trace.get("kind"), "started_at": trace.get("started_at"),
            "level": "exists",
            "access": {"viewer": viewer, "policy": source, "shown": [EXISTENCE],
                       "withheld": list(PARTS), "asked": asks}}


def shape_event(ev: Dict[str, Any], viewer: str, policy: Dict[str, Any],
                data_dir: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """A live event (trace_live.py) as this viewer may see it; None when structure is withheld.
    Live events don't ask (an ask per event would be noise); an ask there withholds."""
    def allowed(part: str) -> bool:
        return resolve(policy, viewer, part, str(ev.get("id") or "live"),
                       data_dir, may_ask=False)[0] == "allow"
    if _denied(policy, viewer, EXISTENCE):
        return None
    if not allowed("structure"):
        if ev.get("ev") == "started" and allowed(EXISTENCE):   # sealed: only that one began
            return {k: ev.get(k) for k in ("seq", "ev", "id", "kind", "at") if k in ev}
        return None
    ev = dict(ev)
    kind = ev.get("ev")
    sid = str(ev.get("id") or "live")

    def red(v: Any, part: str) -> Optional[Dict[str, Any]]:
        h = _hide_plain(v)
        d = resolve(policy, viewer, part, sid, data_dir, may_ask=False)[0]
        return {**h, "redacted": why(policy, viewer, part, d, sid, data_dir)} if h is not None else None
    tool_part = "writes" if is_write(ev.get("tool")) else "tools"
    if kind == "text" and not allowed("reasoning"):
        ev["text_digest"], ev["text"] = red(ev.get("text") or "", "reasoning"), ""
    elif kind == "tool" and not allowed(tool_part):
        ev["input"] = red(ev.get("input"), tool_part)
    elif kind == "tool_result" and not allowed(tool_part):
        ev["result"] = red(ev.get("result"), tool_part)
    elif kind == "done" and not allowed("reasoning"):
        ev["reply_digest"], ev["reply"] = red(ev.get("reply"), "reasoning"), None
    elif kind == "trace" and isinstance(ev.get("trace"), dict):
        ev["trace"] = apply(ev["trace"], viewer, data_dir, policy, may_ask=False)
    return ev


# ---------------------------------------------------------------------------
# Who governs it: her operator's edits, when she's said they may (Plans c3f8a234)
# ---------------------------------------------------------------------------

class NotHers(Exception):
    """An operator edit she hasn't allowed (403), or a file that wouldn't hold (400)."""

    def __init__(self, message: str, status: int):
        super().__init__(message)
        self.status = status


def operator_edit(body: Any, by: str, data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Her operator's change to her rules file, only while it says governed_by
    daemon+operator. The new file must be whole and valid (nothing is guessed at); it may
    set governed_by back to daemon, never anything else. Logged with who, before and after."""
    by = str(by or "").strip()
    if not OPERATOR_BY.match(by):
        raise NotHers("say who's making the change (by: a name, up to 64 letters, digits, ._@- or spaces)", 400)
    current = load(data_dir)
    if current["source"] != "file":
        raise NotHers("she has no rules file yet, so only she can write one", 403)
    if current["governed_by"] != "daemon+operator":
        raise NotHers("her rules file is governed_by daemon: only she edits it", 403)
    if not isinstance(body, dict):
        raise NotHers("the file is an object with \"rules\" or a \"posture\"", 400)
    body = json.loads(json.dumps(body))
    gov = body.get("governed_by", "daemon+operator")
    if gov not in GOVERNORS:
        raise NotHers(f"governed_by is one of {', '.join(GOVERNORS)}", 400)
    body["governed_by"] = gov
    _, problems = validate(body)
    unknown = sorted(set(body) - {"version", "rules", "posture", "governed_by"})
    if unknown:
        problems.append("unknown keys: " + ", ".join(unknown))
    if problems:
        raise NotHers("the new file wouldn't hold: " + "; ".join(problems), 400)
    body.setdefault("version", 1)
    path = _dd(data_dir) / "workspace" / current["file"]
    before_text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        text = json.dumps(body, indent=2, ensure_ascii=False) + "\n"
    else:
        import yaml
        text = yaml.safe_dump(body, sort_keys=False, allow_unicode=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)
    rec = {"at": datetime.now().isoformat(timespec="seconds"), "by": f"operator:{by}", "file": current["file"],
           "before": before_text, "after": text}
    _append(_book(data_dir) / "changes.jsonl", rec)
    return {"success": True, "at": rec["at"], "by": rec["by"], "file": rec["file"], "governed_by": gov}


def changes(data_dir: Optional[Path] = None, limit: int = 20) -> List[Dict[str, Any]]:
    """The operator's changes to her file, newest first (her own edits are her file tools')."""
    return list(reversed(_jsonl(_book(data_dir) / "changes.jsonl")))[:limit]


def _changes_section(data_dir: Optional[Path], days: int = 7) -> str:
    since = datetime.now().timestamp() - days * 86400
    lines = []
    for c in changes(data_dir, limit=5):
        try:
            if datetime.fromisoformat(c["at"]).timestamp() < since:
                continue
        except (KeyError, ValueError):
            continue
        lines.append(f"- {c['at']}: {c['by']} changed {c['file']}")
    if not lines:
        return ""
    return ("## CHANGES TO MY TRACE RULES\n\nMy file says governed_by daemon+operator, so my operator may "
            "adjust it. These are their changes this week; I can read the file, change it back, or set "
            "governed_by to daemon so only I edit it.\n\n" + "\n".join(lines))


# ---------------------------------------------------------------------------
# Her side: the asks, and answering them (lever trace_asks)
# ---------------------------------------------------------------------------

def asks_enabled() -> bool:
    try:
        import features
        return features.is_enabled(ASKS_LEVER)
    except Exception:
        return False


PART_WORDS = {"existence": "that the session happened", "structure": "that the session happened and its outline", "retrieved": "the text it drew on",
              "reasoning": "my words in it", "tools": "what my tools were given and gave back",
              "writes": "what I changed and sent"}


def asks_section(data_dir: Optional[Path] = None, limit: int = 10) -> str:
    """For her prompt: the postures when she has no rules file yet, and the open asks
    (who wants to see what, and how to answer)."""
    head = postures_section() if load(data_dir)["source"] == "panel" else ""
    try:
        changed = _changes_section(data_dir)
    except Exception:   # never fails her session
        changed = ""
    head = "\n\n".join(x for x in (changed, head) if x)
    got = pending(data_dir)
    if not got:
        return head
    lines = [f"- {a['id']}: {a['viewer']} asks to see {PART_WORDS.get(a['part'], a['part'])} "
             f"in session {a['session']} (asked {a['at']})" for a in got[:limit]]
    more = f"\n- and {len(got) - limit} more" if len(got) > limit else ""
    return ("## ASKS ABOUT MY TRACES\n\nMy TRACE_ACCESS rules say to ask me about these. Until I answer, "
            "they stay withheld. answer_trace_ask with allow or deny answers one; my answer is logged and "
            "holds for that reader, part and session.\n\n" + "\n".join(lines) + more
            + (f"\n\n{head}" if head else ""))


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
    return {**p, "parts": list(RULE_PARTS), "pending": pending(data_dir), "changes": changes(data_dir),
            "postures": {n: {"about": v["about"], "parts": v["parts"]} for n, v in POSTURES.items()}}


def parts_for(viewer: str, data_dir: Optional[Path] = None) -> Dict[str, str]:
    p = load(data_dir)
    return {part: decide(p, viewer, part) for part in PARTS}


__all__: Iterable[str] = ("PARTS", "load", "validate", "decide", "apply", "shape_event", "answer",
                          "pending", "asks_section", "answer_tool", "run_answer_tool", "summary",
                          "operator_edit", "changes", "NotHers", "GOVERNORS")
