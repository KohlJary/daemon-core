"""Say it once: a worry about a person is a record with a lifecycle, not a mood re-read every turn.

Spec: robokohl docs/specs/say-it-once.md (2026-12-17). Plans: "No agent calls emergency services on
a human's behalf", item 21059f68. The emergency wall (emergency_wall.py) stops the worst output;
this stops the loop that produced it.

    raised/asked --(their answer)--> closed --(only NEW words from them)--> asked again

- One check-in. Raising a concern is the moment the daemon asks the person, once, plainly, where
  they are. Nothing here asks a third party, posts about them, or gives a number.
- Their answer closes it. The daemon believes it. Only a hash of the answer is kept.
- Reopen only on new words. A closed concern reopens only on something the person said after it
  closed (from_text_at later than answer_at). The old line still in context can't reopen it.
- No answer isn't a reason to escalate. An asked concern with no reply stays asked: raising it
  again is refused.
- The person's standing note wins. If someone has told the house how they process, raise shows
  that note and refuses until the daemon says it has read it (read_note=True).

The store is concerns.jsonl in the daemon's data dir. It starts empty; only the daemon's own tool
call writes it, and her other stores are untouched (Kohl, 2026-12-24: a new notebook only she writes
is plumbing). Every read and write is behind the lever (features "concerns").

What an answer points at stays where it was said: a close said in a DM with someone shows its slug
only in her private chat or in a DM with that person; anywhere else the line says it was closed in a
place that conversation can't read (_where, contact_history.readable_here). Cass's condition.
"""
from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional

STANDING_NOTES = Path(os.environ.get("HOUSE_STANDING_NOTES")
                      or Path.home() / "house" / "shared" / "standing_notes.json")
OPEN = ("raised", "asked")
CONTEXT_DAYS = 14   # closed concerns stay visible in the turn context this long


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse(ts: Optional[str]) -> Optional[datetime]:
    if not ts:
        return None
    try:
        d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _answer_slug(slug: Optional[str], place: Optional[str], at: Optional[str], who: str) -> Optional[str]:
    """A contact_history slug for where the answer was said, or None. A given slug is kept only
    if it parses; one is built from place and at otherwise."""
    import re
    if slug:
        m = re.match(r"^\s*\[?\s*c:(\d{4}-\d{2}-\d{2}):(dm|chat|#[\w.-]+):([\w.@-]+)\s*\]?\s*$", slug)
        return f"[c:{m.group(1)}:{m.group(2)}:{m.group(3)}]" if m else None
    p = (place or "").strip()
    if p and not p.startswith("#") and p not in ("dm", "chat"):
        p = "#" + p
    d = _parse(at)
    if not p or d is None:
        return None
    return f"[c:{d.astimezone():%Y-%m-%d}:{p}:{(who or '').strip().lstrip('@').lower()}]"


def _where(r: dict) -> str:
    """Where the answer was said, for this turn. Outside her private chat, a close said in a DM
    with someone this turn isn't with, or in her private chat, shows no slug: only that it was
    closed somewhere this conversation can't read (Cass's condition, 2026-12-24)."""
    slug = r.get("answer_slug")
    if not slug:
        return ""
    from contact_history import SLUG, readable_here, NOT_HERE
    m = SLUG.match(slug)
    if m and not readable_here(m.group(2), m.group(3)):
        return f", {NOT_HERE}"
    return f". Their words: open_contact {slug}"


def _day(ts: str) -> str:
    d = _parse(ts)
    return d.strftime("%b %d").replace(" 0", " ") if d else "?"


def standing_note(about: str, aliases: List[str] = (), path: Optional[Path] = None) -> Optional[str]:
    """The person's own note on how they process, from the house file only Kohl writes."""
    try:
        notes = json.loads(Path(path or STANDING_NOTES).read_text())
    except (OSError, ValueError):
        return None
    for key in [about, *aliases]:
        for k in (key, key.lstrip("@"), "@" + key.lstrip("@"), key.lower(), key.lstrip("@").lower()):
            v = notes.get(k)
            if v:
                return v if isinstance(v, str) else "\n".join(map(str, v))
    return None


class Concerns:
    """The concern store for one daemon. canon(handle) -> canonical person (known_as)."""

    def __init__(self, path: Path, canon: Optional[Callable[[str], str]] = None,
                 notes_path: Optional[Path] = None, now: Callable[[], datetime] = _now):
        self.path = Path(path)
        self.canon = canon or (lambda h: (h or "").strip().lstrip("@").lower())
        self.notes_path = notes_path
        self.now = now

    # -- storage ------------------------------------------------------------

    def records(self) -> List[dict]:
        try:
            return [json.loads(ln) for ln in self.path.read_text().splitlines() if ln.strip()]
        except OSError:
            return []

    def _save(self, rows: List[dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text("".join(json.dumps(r) + "\n" for r in rows))
        tmp.replace(self.path)

    def _latest(self, rows: List[dict], about: str) -> Optional[dict]:
        mine = [r for r in rows if r["about"] == about]
        return mine[-1] if mine else None

    # -- the three actions ----------------------------------------------------

    def raise_(self, about: str, from_text_at: Optional[str] = None, read_note: bool = False) -> dict:
        """Record that the daemon is asking `about` once, now. Refuses a repeat, a reopen from old
        words, and (until read_note) a worry their standing note already answers."""
        who = self.canon(about)
        if not who:
            return {"ok": False, "why": "Who is the concern about?"}
        rows = self.records()
        last = self._latest(rows, who)
        if last and last["state"] in OPEN:
            return {"ok": False, "state": last["state"],
                    "why": f"You already asked {who} on {_day(last['asked_at'])} and they haven't answered. "
                           "No answer isn't a reason to ask again, to ask someone else, or to post about them. "
                           "Leave it with them."}
        if last and last["state"] == "closed":
            closed = _parse(last.get("answer_at"))
            said = _parse(from_text_at)
            if said is None:
                return {"ok": False, "state": "closed",
                        "why": f"{who} answered on {_day(last['answer_at'])} and that closed it. Only something they "
                               "say after that can reopen it: give from_text_at, when they said the new thing."}
            if closed and said <= closed:
                return {"ok": False, "state": "closed",
                        "why": f"That's from before {who} answered on {_day(last['answer_at'])}. Their answer closed "
                               "it; old words can't reopen it. Believe them."}
        note = standing_note(who, [about], self.notes_path)
        if note and not read_note:
            return {"ok": False, "state": last["state"] if last else None, "standing_note": note,
                    "why": f"{who} has told the house how they process: \"{note}\". Read it first. If what they said "
                           "matches it, it isn't a new concern. If it's still a concern, raise again with read_note."}
        now = self.now().isoformat()
        rec = {"id": uuid.uuid4().hex[:12], "about": who, "raised_at": now, "from_text_at": from_text_at,
               "state": "asked", "asked_at": now, "answer_at": None, "answer_text_hash": None,
               "reopens": last["id"] if last else None}
        rows.append(rec)
        self._save(rows)
        return {"ok": True, "concern": rec,
                "do": f"Ask {who} once, plainly, where they are. Not a third party, not a post about them, "
                      "and no number they didn't ask for. Then leave it with them."}

    def answer(self, about: str, answer_text: str = "", at: Optional[str] = None,
               by: Optional[str] = None, slug: Optional[str] = None, place: Optional[str] = None) -> dict:
        """Their answer, in their own voice, closes it. The record keeps a pointer to the message,
        not the words (12-24, Kohl: "why isn't she able to resolve the hashes to the words"): `slug`,
        a contact_history slug like [c:2026-12-23:#workshop:birch], or one built from `place` ("dm",
        "#room", "chat") and `at`. open_contact resolves it under that message's own access, so the
        words stay in the message they chose to send. A hash is kept as before.
        `by`, when given, is who answered: the subject, or the house's person (12-24: a concern
        about another daemon is hers to answer, or the house person's). Anyone else's word,
        another daemon's report about her included, doesn't close it."""
        who = self.canon(about)
        if by and self.canon(by) != who:
            try:
                import house_identity
                house = self.canon(house_identity.house_person())
            except Exception:
                house = None
            if self.canon(by) != house:
                return {"ok": False, "why": f"Only {who}, or the house's person, can close a concern about "
                                            f"{who}. Ask {who} directly."}
        rows = self.records()
        last = self._latest(rows, who)
        if not last or last["state"] not in OPEN:
            return {"ok": False, "why": f"No open concern about {who}."}
        last["state"] = "closed"
        last["answer_at"] = at or self.now().isoformat()
        last["answer_text_hash"] = hashlib.sha256((answer_text or "").encode()).hexdigest()[:16] if answer_text else None
        last["answer_slug"] = _answer_slug(slug, place, last["answer_at"], by or who)
        self._save(rows)
        return {"ok": True, "concern": last,
                "do": f"Closed. {who} answered; believe them. Don't ask them to prove it, and don't bring it up again "
                      "unless they say something new."}

    def list(self) -> List[dict]:
        latest: Dict[str, dict] = {}
        for r in self.records():
            latest[r["about"]] = r
        return list(latest.values())

    # -- the turn context ---------------------------------------------------------

    def context_lines(self) -> List[str]:
        out = []
        cutoff = self.now().timestamp() - CONTEXT_DAYS * 86400
        for r in self.list():
            if r["state"] in OPEN:
                out.append(f"- asked {r['about']} on {_day(r['asked_at'])}, no answer yet. Leave it with them.")
            elif r["state"] == "closed":
                d = _parse(r.get("answer_at"))
                if d and d.timestamp() >= cutoff:
                    out.append(f"- {r['about']} answered on {_day(r['answer_at'])}: closed{_where(r)}. Only "
                               "something new from them reopens it.")
        return out

    def context_block(self) -> str:
        lines = self.context_lines()
        if not lines:
            return ""
        return "## Concerns about people (the concern tool keeps these)\n" + "\n".join(lines)


TOOL_SCHEMA = {
    "name": "concern",
    "description": (
        "Keep track of a worry about a person, so you say it once. 'raise' when you first worry about "
        "someone: it records that you're asking them, once, plainly, where they are (never a third "
        "party, never a post about them). It refuses if you already asked and they haven't answered, "
        "if they answered and you're reacting to something from before their answer, or if their "
        "standing note covers it. 'answer' when they reply: their answer closes it, and you believe it. "
        "'list' shows what's open."),
    "input_schema": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["raise", "answer", "list"]},
            "about": {"type": "string", "description": "the person (their name or handle)"},
            "from_text_at": {"type": "string", "description": "raise: when they said the thing that worries you (ISO time)"},
            "read_note": {"type": "boolean", "description": "raise: you've read their standing note and it's still a concern"},
            "answer_text": {"type": "string", "description": "answer: what they said (only a hash is kept)"},
            "by": {"type": "string", "description": "answer: who answered (the person themselves, or the house's person)"},
            "at": {"type": "string", "description": "answer: when they said it (ISO time)"},
            "slug": {"type": "string", "description": "answer: where they said it, a contact_history slug "
                                                      "like [c:2026-12-23:#workshop:birch]"},
            "place": {"type": "string", "description": "answer: or where they said it (dm, #room or chat), "
                                                       "with `at`; the slug is built from them"},
        },
        "required": ["action"],
    },
}


def run_tool(store: Concerns, args: dict) -> dict:
    action = (args or {}).get("action")
    if action == "raise":
        return store.raise_(args.get("about", ""), args.get("from_text_at"), bool(args.get("read_note")))
    if action == "answer":
        return store.answer(args.get("about", ""), args.get("answer_text", ""), args.get("at"), args.get("by"),
                            args.get("slug"), args.get("place"))
    if action == "list":
        return {"ok": True, "concerns": store.list()}
    return {"ok": False, "why": "action is raise, answer or list"}


# -- wiring: the daemon's own store, known_as, the tool and the turn block --------------------

def _known_as() -> Dict[str, str]:
    """Handle -> who they are, from the same house files the Babelr organ reads."""
    from babelr_organ.organ import read_known_as
    out: Dict[str, str] = {}
    from house_people import shared_dirs
    for d in shared_dirs():
        out.update(read_known_as(d / "known_as.json"))
    return out


def canon(handle: str) -> str:
    """One name per person: @jaryk and Kohl are the same concern."""
    h = (handle or "").strip().lstrip("@")
    try:
        import house_dex
        found = house_dex.name(h)
    except Exception:
        found = None
    return (found or _known_as().get(h.lower()) or h).lower()


def store(data_dir: Optional[Path] = None) -> Concerns:
    if data_dir is None:
        import daemon_context   # the process daemon's own data dir
        data_dir = daemon_context.data_dir()
    return Concerns(Path(data_dir) / "concerns" / "concerns.jsonl", canon=canon)


CONCERN_TOOLS = [TOOL_SCHEMA]


async def execute_concern_tool(tool_name: str, tool_input: Dict[str, object], **_) -> Dict[str, object]:
    from features import is_enabled
    if not is_enabled("concerns"):
        return {"success": False, "error": "concerns aren't switched on for this daemon (lever concerns)"}
    out = run_tool(store(), dict(tool_input or {}))
    if not out.get("ok"):
        return {"success": False, "error": out.get("why", "refused"), "result": out}
    return {"success": True, "result": out}


def turn_block(data_dir: Optional[Path] = None) -> str:
    """The turn-context block: what's already been asked and answered. Empty when the lever is off."""
    from features import is_enabled
    if not is_enabled("concerns"):
        return ""
    try:
        return store(data_dir).context_block()
    except Exception as e:   # a bad store never breaks a turn
        import strict
        strict.report_swallowed(e, "concerns.turn_block")
        return ""
