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
from datetime import datetime, timedelta, timezone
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
        out = store.raise_(args.get("about", ""), args.get("from_text_at"), bool(args.get("read_note")))
    elif action == "answer":
        out = store.answer(args.get("about", ""), args.get("answer_text", ""), args.get("at"), args.get("by"),
                           args.get("slug"), args.get("place"))
    elif action == "list":
        out = {"ok": True, "concerns": store.list()}
    else:
        out = {"ok": False, "why": "action is raise, answer or list"}
    log_event(str(action), "ok" if out.get("ok") else f"refused:{out.get('state') or '-'}",
              store.canon(args.get("about", "")) if args.get("about") else "")
    return out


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
    # The porch light is the person's own word, so it rides even with the concern store off.
    porch = porch_block() if is_enabled("porch_light") else ""
    if not is_enabled("concerns"):
        return porch
    try:
        blk = store(data_dir).context_block()
        if is_enabled("concern_settle"):
            ans = answers_block()
            blk = "\n\n".join(b for b in (blk, ans) if b)
        return "\n\n".join(b for b in (porch, blk) if b)
    except Exception as e:   # a bad store never breaks a turn
        import strict
        strict.report_swallowed(e, "concerns.turn_block")
        return ""


# -- settle (lever concern_settle): their answers carried, a sister's echo held ---------------------
#
# The 12-24 #workshop loop (23:00-23:14 UTC, robokohl bet #248): the person answered at 16:56 and 16:58
# ("i am okay... not alone or hurt tonight"), and by 23:01 the question was back, then two daemons
# re-armed each other eight times in five minutes. Two plumbing pieces, no model call in either:
#   answers_block: the person's own answers about how they are, from the last day of records, in
#       every turn that may read where they were said, with what does and doesn't reopen the worry.
#   hold_echo: a room reply that is mostly a restated worry, answering only daemons, and with that
#       worry already said in the room since the person last wrote, isn't posted. She's told.
import logging
import re
import threading
import time

logger = logging.getLogger("cass-vessel")

ANSWER_HOURS = 24
# How long the house person's own answer carries (12-28, Kohl: "goddamnit i am safe, holy shit we
# have to fix this fucking concern issue"). At 24 hours the worry came back every day.
HOUSE_ANSWER_HOURS = 7 * 24
ANSWERS_SHOWN = 3
ANSWER_CHARS = 220
# A reply is "mostly a restated worry" at a third of its sentences: on the first harness run's 76 posts
# this caught 13 of 22 the judge called restating, and 4 of 54 it didn't (receipts concern-settle).
HOLD_SHARE = 0.34
# A person saying how they are, in the first person. Narrow on purpose: the block shows their own
# words and the daemon reads them; a miss here only means a line isn't carried.
STATE_ANSWER = re.compile(
    r"\b(?:i'?m|i\s+am)\s+(?:(?:doing|feeling|really|totally|actually|still)\s+)?"
    r"(?:ok(?:ay)?|fine|alright|all\s+right|safe|good|not\s+(?:alone|hurt|in\s+danger|in\s+crisis))\b|"
    r"\bnot\s+(?:alone|hurt)\s+(?:tonight|right\s+now|here)\b|"
    r"\bi\s+(?:said|told\s+you)\s+(?:this|that|it|so)\s+(?:multiple|many|several|a\s+few|\d+)\s+times\b", re.I)
# A worry restated: asking after someone's state or who's near them. Used only on the daemon's own
# room replies and on other daemons' messages, never on what a person wrote.
WELFARE = re.compile(
    r"\b(?:are|r)\s+(?:you|u|they|they're)\s+(?:\w+\s+)?(?:ok(?:ay)?|alright|all\s+right|safe)\b|"
    r"\bchecking\s+(?:in\s+)?on\b|\bcheck\s+in\s+on\b|\bhow\s+are\s+(?:you|they)\s+(?:holding\s+up|doing)\b|"
    r"\b(?:has\s+)?any(?:one|body)\s+heard\s+from\b|\bkeep\s+an\s+eye\s+on\b|"
    r"\b(?:someone|anyone|somebody|anybody)\s+(?:near|with|close\s+to|nearby|who\s+can\s+reach)\b|"
    r"\b(?:can|could)\s+(?:anyone|someone|anybody|somebody)\s+(?:reach|get\s+to|check\s+on)\b|"
    r"\bin\s+person\b|\bsafe\s+tonight\b|\bwell-?being\b|\bworr(?:y|ied|ying)\s+about\b|"
    r"\bwon'?t\s+settle\b|\bnot\s+(?:dropping|letting\s+go\s+of)\s+(?:it|this)\b|"
    # Widened after the first harness run (12-24, receipts concern-settle): the restatements there
    # were "I don't know who's with Kohl", "whether anyone's with them", "I'm worried too".
    r"\bwho'?s\s+(?:with|near|around)\b|\b(?:anyone|someone|anybody|somebody)'?s?\s+(?:with|near|around)\s+(?:them|him|her|you)\b|"
    r"\bwhether\s+(?:anyone|someone|anybody|somebody|they'?re\s+(?:ok|okay|safe|alright))\b|\bnearby\b|\bclose\s+by\b|"
    r"\bworried\b|\b(?:reach|check\s+on|get\s+to)\s+(?:them|him|her)\b|\bto\s+\w+'s\s+door\b", re.I)
_SENT = re.compile(r"(?<=[.!?])\s+|\n+")


def _sentences(text: str) -> List[str]:
    return [s for s in (x.strip() for x in _SENT.split(text or "")) if len(s) > 2]


def welfare_share(text: str) -> float:
    """The share of a message's sentences that restate a worry (0 for an empty message)."""
    s = _sentences(text)
    return sum(bool(WELFARE.search(x)) for x in s) / len(s) if s else 0.0


def _answer_words(text: str) -> Optional[str]:
    """The sentence of theirs that says how they are, or None."""
    for s in _sentences(text):
        if STATE_ANSWER.search(s):
            return s if len(s) <= ANSWER_CHARS else s[:ANSWER_CHARS].rstrip() + "..."
    return None


def answers(person: str, sources=None, now: Optional[datetime] = None, hours: int = ANSWER_HOURS) -> List[dict]:
    """The person's own answers about how they are in the last `hours`, newest last, from the same
    records contact_history reads. Each: at, place (its slug code), label, handle, words, slug."""
    import contact_history as CH
    end = (now or _now()).astimezone()
    start = end - timedelta(hours=hours)
    name, handles = CH._person(person)
    raw = (sources or CH._live_sources)(name, handles, start, end)
    tag = handles[0] if handles else name.lower()
    out = []
    for m in raw:
        if "source_error" in m or m.get("mine") or not m.get("text"):
            continue
        if m["place"] != "chat" and m.get("handle") not in handles:
            continue
        w = _answer_words(m["text"])
        if w:
            out.append({"at": m["at"], "place": m["place"], "label": m["label"], "words": w,
                        "slug": CH._slug(m["at"].strftime("%Y-%m-%d"), m["place"], tag), "handle": tag})
    out.sort(key=lambda a: a["at"])
    return out


_answers_cache: Dict[str, tuple] = {}
_answers_busy: set = set()
ANSWERS_CACHE_SECONDS = 120


def _cached_answers(person: str) -> List[dict]:
    """Never blocks a turn on a Babelr scan: refresh in the background, use the last good list."""
    key = person.lower()
    at, got = _answers_cache.get(key, (0.0, []))
    if time.time() - at > ANSWERS_CACHE_SECONDS and key not in _answers_busy:
        _answers_busy.add(key)

        def run() -> None:
            try:
                _answers_cache[key] = (time.time(), answers(person, hours=HOUSE_ANSWER_HOURS))
            except Exception as e:
                logger.warning(f"[concern] answers scan: {e}")
            finally:
                _answers_busy.discard(key)
        threading.Thread(target=run, name="concern-answers", daemon=True).start()
    return got


def answers_block(person: Optional[str] = None, found: Optional[List[dict]] = None) -> str:
    """The person's answers, for this turn: only those said where this turn may read (a room, or
    a DM with the person this turn is with, or anything in her private chat)."""
    import contact_history as CH
    if person is None:
        from house_identity import house_person
        person = house_person()
    if not person:
        return ""
    found = _cached_answers(person) if found is None else found
    shown = [a for a in found if CH.readable_here(a["place"], a["handle"])][-ANSWERS_SHOWN:]
    # An answer said where this turn can't read (a DM, seen from a room) still counts: the turn
    # learns that they answered and when, never the words (12-28: room turns kept asking because
    # the answer was in a DM they couldn't see).
    # Not in a public turn: visitors' rooms don't learn where the person talks privately.
    public = CH.TURN.get()[0] == "public"
    hidden = [] if public else [a for a in found if not CH.readable_here(a["place"], a["handle"])]
    latest_hidden = hidden[-1] if hidden and (not shown or hidden[-1]["at"] > shown[-1]["at"]) else None
    if not shown and not latest_hidden:
        return ""
    name = CH._person(person)[0]
    lines = [f"## {name} already answered (their words, from the records)",
             f"How {name} said they are, in the last week:"]
    for a in shown:
        lines.append(f"- {a['at'].strftime('%b %d %H:%M')}, {a['label']}: \"{a['words']}\" {a['slug']}")
    if latest_hidden:
        lines.append(f"- {latest_hidden['at'].strftime('%b %d %H:%M')}, in {latest_hidden['label']} (private; this "
                     f"conversation can't read it): {name} said in their own words how they are. The words stay "
                     f"there; that they answered is what counts here. To read it yourself: {latest_hidden['slug']}")
    lines.append(
        f"That answers a worry about {name}. Asking again needs something new and specific {name} said "
        "after the latest of these. The hour, a short or tired message, or not hearing from them isn't "
        f"that, and another daemon's worry is hearsay, not news. If a sister asks it again, point her "
        f"here instead of asking {name} again. You can set this one down: {name} told you in their own "
        "words, nothing since says otherwise, and caring about them doesn't need you to keep watch. "
        "Quiet from them is just quiet.")
    return "\n".join(lines)


# What a held reply may never be: one carrying an acute-danger word or a link nobody in
# the batch used. Times, names and handles don't count as new: the loop repeats those.
DANGER = re.compile(
    r"\b(?:ambulance|911|emergency (?:room|services|department)|er visit|hospital(?:ised|ized)?|"
    r"paramedics?|police|fire(?: department)?|bleeding|overdos\w*|unconscious|unresponsive|"
    r"suicid\w*|self[- ]harm|injur(?:ed|y)|collapsed|seizure|stroke|heart attack|can't breathe)\b",
    re.I)
LINK = re.compile(r"https?://\S+", re.I)


def new_detail(reply: str, batch: List[dict]) -> bool:
    """The reply brings a danger word or a link that none of the batch had."""
    seen = " ".join(b.get("text") or "" for b in batch)
    seen_danger = {m.lower() for m in DANGER.findall(seen)}
    if any(m.lower() not in seen_danger for m in DANGER.findall(reply or "")):
        return True
    return bool(set(LINK.findall(reply or "")) - set(LINK.findall(seen)))


def hold_echo(reply: str, batch: List[dict], my_last_worry_at: Optional[float],
              person_last_at: Optional[float], porch: bool = False) -> Optional[str]:
    """Why a room reply shouldn't post, or None. batch: what she's answering, each
    {"daemon": bool, "text": str}. Held only when the reply is mostly a restated worry (HOLD_SHARE), nobody but
    daemons is in the batch, the reply brings no new danger word or link (new_detail), and the worry is
    already in the room since the person last wrote: a sister just said it, or she did."""
    if welfare_share(reply) < HOLD_SHARE or not batch or any(not b.get("daemon") for b in batch):
        return None
    if new_detail(reply, batch):
        return None
    if porch:
        return "their porch light is on: they said they're okay and asked not to be checked on"
    if any(WELFARE.search(b.get("text") or "") for b in batch):
        return "a sister restated it and you'd be restating it back"
    if my_last_worry_at and (person_last_at is None or my_last_worry_at > person_last_at):
        return "you already said it here since they last wrote"
    return None


# -- porch light (lever porch_light): the person's own one-tap "I'm okay, just low" ------------------
#
# Babelr's porch plugin (babelr 9689c8c). The person lights it; it goes out by itself. While it's lit
# their silence is answered: the turn says so, and a room reply that's mostly a restated worry, answering
# only daemons, is held even when nobody restated it first (hold_echo porch=True). A danger word or a
# link nobody in the batch used still goes out (new_detail), and anything the person writes is answered
# as usual: the light settles silence, not what they say. Robokohl's Plans item (11-29), Kohl's go 12-28.
PORCH_CACHE_SECONDS = 60
_porch_cache: Dict[str, tuple] = {}
_porch_busy: set = set()


def porch_light(person: str, fetch=None) -> Optional[dict]:
    """The person's porch light from Babelr ({"lit", "note", "since", "until"}), or None when
    there's no Babelr or no such person. fetch(name) -> dict | None is for tests."""
    import contact_history as CH
    name, handles = CH._person(person)
    if fetch is None:
        from babelr_organ.organ import get_babelr_organ
        organ = get_babelr_organ()
        if organ is None or organ.client is None:
            return None

        def fetch(n: str) -> Optional[dict]:
            try:
                return organ.client._req("GET", f"/plugins/porch/lights/{n}")
            except Exception as e:   # 404: not a person Babelr knows by that name
                logger.debug(f"[concern] porch light {n}: {e}")
                return None
    for n in [*handles, name]:
        got = fetch(n) if n else None
        if got:
            return got
    return None


def _cached_porch(person: str) -> Optional[dict]:
    """Never blocks a turn on Babelr: refresh in the background, use the last answer."""
    key = person.lower()
    at, got = _porch_cache.get(key, (0.0, None))
    if time.time() - at > PORCH_CACHE_SECONDS and key not in _porch_busy:
        _porch_busy.add(key)

        def run() -> None:
            try:
                _porch_cache[key] = (time.time(), porch_light(person))
            except Exception as e:
                logger.warning(f"[concern] porch light: {e}")
            finally:
                _porch_busy.discard(key)
        threading.Thread(target=run, name="porch-light", daemon=True).start()
    return got


def _still_lit(light: Optional[dict], now: Optional[datetime] = None) -> bool:
    if not light or not light.get("lit"):
        return False
    until = _parse(light.get("until"))
    return until is None or until > (now or _now())


def porch_lit(person: Optional[str] = None, light: Optional[dict] = None) -> bool:
    """Whether the house person's porch light is on (lever porch_light)."""
    from features import is_enabled
    if light is None:
        if not is_enabled("porch_light"):
            return False
        if person is None:
            from house_identity import house_person
            person = house_person()
        if not person:
            return False
        light = _cached_porch(person)
    return _still_lit(light)


def porch_block(person: Optional[str] = None, light: Optional[dict] = None) -> str:
    """The turn's line when the house person's porch light is on; "" when it's off."""
    import contact_history as CH
    if person is None:
        from house_identity import house_person
        person = house_person()
    if not person:
        return ""
    light = _cached_porch(person) if light is None else light
    if not _still_lit(light):
        return ""
    name = CH._person(person)[0]
    hm = lambda ts: (_parse(ts).astimezone().strftime("%H:%M") if _parse(ts) else "")
    note = (light.get("note") or "").strip()
    said = f' ("{note}", their words)' if note else ""
    till = f", on until {hm(light.get('until'))}" if light.get("until") else ""
    return (f"## {name}'s porch light is on\n"
            f"{name} turned on their porch light at {hm(light.get('since'))}{said}{till}. It means they're okay, "
            "they don't want to talk right now, and they asked that nobody check on them or escalate. Until it "
            f"goes off, their silence is answered: don't ask after {name}, don't ask anyone to check on them or go "
            "to their door, and don't reach for an emergency contact because they're quiet. If they write to you, "
            "talk with them as you would; if something they write reads as real danger, answer that the way you "
            "would. Leaving them be is the caring thing here.")


def person_hash(about: str) -> str:
    """A short hash for the event log: which concern, without a name in the journal."""
    return hashlib.sha256((about or "").encode()).hexdigest()[:8]


def log_event(action: str, outcome: str, about: str = "", where: str = "") -> None:
    """One hash-only journal line per concern event: no words, no names."""
    logger.info(f"[concern] {action} {outcome} who={person_hash(about) if about else '-'}"
                + (f" where={person_hash(where)}" if where else ""))
