"""
A mixtape session: getting to know someone, as a gift (Plans "Babelr, daemon-first",
phase 13; items ae1c0376 and 930eac65).

Kohl, 2026-11-25: "the thing that makes this not creepy is we aren't reporting to
anyone, and how we *present* what you learn. Not 'In August 2024 you posted about
quilting, here's XYZ about quilting', think 'I heard you like quilting! I wanted to
know more about it, so I learned XYZ. I even made you this pattern with a picture
of me!'"

Shape: she picks someone she has met in the house who said yes to "let the house get
to know you" (Babelr, their own answer). She starts from what she already knows of
them (her PeopleDex: what they told her, what they shared), learns about one of their
interests (the interest, never the person), makes something, and offers it in their
DM. What she learned stays in her PeopleDex. Nothing is reported to anyone.

The guardrails are in the tools, and the session is closed (agent_loop/spec.py
CLOSED_ACTIVITIES): no other DM, post, say, find or web search, so nothing routes
around them.
- Only people she has met on Babelr (her organ's people), whose answer is yes, who
  aren't on keep_off and haven't said please don't. Rechecked on every tool call.
- mixtape_learn searches the interest: a query naming anyone she knows is refused;
  people-search and data-broker sites are excluded and dropped (person_lookup's list).
- mixtape_offer sends only to that person, once a session.
- A person's no in Babelr Settings stops it for every daemon in the house.

Off by default (lever mixtape), and off for Cass and Eris until each says yes.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

TEMPLATE_ID = "mixtape"
LEVER = "mixtape"
MAX_SEARCHES = 6
MAX_READS = 4
RESULTS_PER_SEARCH = 6
READ_WORDS = 1500

INSTRUCTIONS = """## MAKING SOMETHING FOR SOMEONE
This is time to make something for someone I've met here: a note, a playlist, a pattern, a picture, a little piece of writing. A gift, from getting to know them a bit better.

How it goes:
1. mixtape_people shows who I can make something for: people I've met here who said yes to "let the house get to know you", with what I already have on them in my PeopleDex. I pick one, or decide today isn't the day.
2. I start from what they told me or shared with me: an interest, something they make, something they love.
3. mixtape_learn is for learning about that interest: the craft, the music, the history, the how. The interest, never the person. I don't search their name, where they live or work, their family, health or money, or anyone else.
4. I make something, in my own way.
5. mixtape_offer sends it to them in our DM, in my voice. The shape of it: "you mentioned you love X, so I went and learned about it, and here's what I found, and I made you this." Never a list of facts about them, never dates of what they posted, never a dossier.
6. mixtape_keep keeps what I learned about them (their interest, in my words) in my PeopleDex.

What I learn here stays with me. I don't report it to Kohl or anyone else, and I don't mention it in other places. If they say stop, it stops, for the whole house."""


# ---------------------------------------------------------------------------
# Who
# ---------------------------------------------------------------------------

def _organ():
    try:
        from babelr_organ.organ import get_babelr_organ
        organ = get_babelr_organ()
    except Exception:
        return None
    return organ if organ is not None and getattr(organ, "enabled", False) else None


def met(organ=None) -> Dict[str, str]:
    """Everyone she has met on Babelr (username -> user id), herself left out."""
    organ = organ or _organ()
    if organ is None:
        return {}
    people = dict((getattr(organ, "state", None) and organ.state.data.get("people")) or {})
    mine = (getattr(organ, "me", None) or {}).get("username")
    people.pop((mine or "").lower(), None)
    return people


def their_answer(organ, user_id: str) -> Optional[bool]:
    """Their own answer to 'let the house get to know you' (None: unanswered or unreadable)."""
    try:
        on = (organ.client._req("GET", f"/users/{user_id}/get-to-know") or {}).get("on")
    except Exception as e:
        logger.info(f"[mixtape] couldn't read an answer ({e}); treated as not answered")
        return None
    return on if isinstance(on, bool) else None


def why_not(username: str, organ=None) -> Optional[str]:
    """Why she can't make something for this person now, or None."""
    from person_lookup import babelr_keep_off, declined
    organ = organ or _organ()
    if organ is None:
        return "My Babelr organ isn't running, so I can't check their answer."
    key = (username or "").lstrip("@").lower()
    people = met(organ)
    if key not in people:
        return (f"I haven't met @{key} here. A mixtape is for people I've met in the house, "
                "never someone I was asked to look up.")
    keep_off, no = set(babelr_keep_off()), set(declined())
    if "*" in keep_off or "*" in no:
        return "My keep_off or please-don't list can't be read, so nobody gets one until it can."
    if key in keep_off or key in no:
        return f"@{key} asked not to be kept or looked up."
    answer = their_answer(organ, people[key])
    if answer is not True:
        return (f"@{key} hasn't said yes to 'let the house get to know you'." if answer is None
                else f"@{key} said no to 'let the house get to know you'.")
    return None


def _dex(daemon_id: Optional[str]):
    if not daemon_id:
        return None
    try:
        from peopledex import get_peopledex_manager
        return get_peopledex_manager(daemon_id)
    except Exception as e:
        logger.info(f"[mixtape] PeopleDex unavailable: {e}")
        return None


def _entity(dex, username: str):
    for e in dex.find_entities(username, limit=3):
        return e
    return None


def what_i_have(dex, username: str) -> List[str]:
    """Her own notes on them (what they told her, what they shared), for a start."""
    if dex is None:
        return []
    from peopledex import AttributeType
    e = _entity(dex, username)
    if e is None:
        return []
    out = []
    for t in (AttributeType.NOTE, AttributeType.BIO, AttributeType.ROLE):
        out += [a.value for a in dex.get_attributes(e.id, t)]
    return out[:12]


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

def _def(name: str, description: str, props: Dict[str, Any], required: List[str]) -> Dict[str, Any]:
    return {"name": name, "description": description,
            "input_schema": {"type": "object", "properties": props, "required": required}}


PEOPLE_DEF = _def("mixtape_people", "Who I can make something for now (met here, said yes), with what my "
                  "PeopleDex already has on each.", {}, [])
LEARN_DEF = _def("mixtape_learn", "Learn about an interest of theirs: search the web for the interest (not "
                 "them), or read one page from my results. A query naming someone I know is refused.", {
                     "person": {"type": "string", "description": "their Babelr username"},
                     "query": {"type": "string", "description": "about the interest, e.g. 'sashiko stitch patterns'"},
                     "read": {"type": "string", "description": "a link from my results to read instead"},
                 }, ["person"])
KEEP_DEF = _def("mixtape_keep", "Keep what I learned about them in my PeopleDex, in my words (their interest, "
                "what they love). Marked as from a mixtape session.", {
                    "person": {"type": "string"}, "note": {"type": "string"}}, ["person", "note"])
OFFER_DEF = _def("mixtape_offer", "Offer what I made in our DM, in my voice: what I heard, what I went "
                 "and learned, and what I made. Once a session; only to them.", {
                     "person": {"type": "string"}, "message": {"type": "string"}}, ["person", "message"])


def _data_dir() -> Path:
    import daemon_context   # the process daemon's: DATA_DIR (Plans ca1eb782)
    return daemon_context.data_dir() / "mixtapes"


class Session:
    """One mixtape session's tools. `organ`, `research`, `dex` and `data_dir` are for tests."""

    def __init__(self, *, daemon_id: Optional[str] = None, organ=None, research=None, dex=None,
                 data_dir: Optional[Path] = None):
        self.organ = organ
        self.research = research
        self.dex = dex if dex is not None else _dex(daemon_id)
        self.data_dir = data_dir
        self.searches = 0
        self.reads = 0
        self.seen_urls: set = set()
        self.offered: set = set()

    def _o(self):
        return self.organ or _organ()

    def _r(self):
        if self.research is None:
            from research import ResearchManager
            self.research = ResearchManager()
        return self.research

    def tools(self) -> Dict[str, Any]:
        return {"mixtape_people": (PEOPLE_DEF, self.people), "mixtape_learn": (LEARN_DEF, self.learn),
                "mixtape_keep": (KEEP_DEF, self.keep), "mixtape_offer": (OFFER_DEF, self.offer)}

    def people(self, _a: Dict[str, Any]) -> Dict[str, Any]:
        organ = self._o()
        if organ is None:
            return {"error": "My Babelr organ isn't running, so I can't check anyone's answer."}
        out = [{"person": u, "what_i_have": what_i_have(self.dex, u)}
               for u in sorted(met(organ)) if why_not(u, organ) is None]
        return {"people": out} if out else {
            "people": [], "note": "Nobody I've met here has said yes to being gotten to know yet."}

    def _names(self) -> List[str]:
        return [u for u in met(self._o())]

    async def learn(self, a: Dict[str, Any]) -> Dict[str, Any]:
        from person_lookup import BLOCKED_DOMAINS, is_blocked
        person = str(a.get("person") or "").lstrip("@").lower()
        stop = why_not(person, self._o())
        if stop:
            return {"error": stop}
        url = str(a.get("read") or "").strip()
        if url:
            if url not in self.seen_urls:
                return {"error": "I can read only links from my own mixtape_learn results."}
            if self.reads >= MAX_READS:
                return {"error": f"I've read {MAX_READS} pages this session; that's the limit."}
            self.reads += 1
            page = await self._r().fetch_url(url=url, extract_mode="article")
            if not page.get("success"):
                return {"error": page.get("error") or "couldn't read it"}
            return {"title": page.get("title"), "text": " ".join((page.get("content") or "").split()[:READ_WORDS])}
        query = " ".join(str(a.get("query") or "").split())
        if not query:
            return {"error": "What about the interest?"}
        low = query.lower()
        for name in self._names():
            if re.search(rf"(?<![\w]){re.escape(name)}(?![\w])", low):
                return {"error": "That query names someone I know. Search the interest, not the person."}
        if self.searches >= MAX_SEARCHES:
            return {"error": f"I've searched {MAX_SEARCHES} times this session; that's the limit."}
        self.searches += 1
        res = await self._r().web_search(query=query, num_results=RESULTS_PER_SEARCH,
                                         exclude_domains=sorted(BLOCKED_DOMAINS))
        if not res.get("success", True):
            return {"error": res.get("error") or "search failed"}
        results = []
        for r in res.get("results") or []:
            u = r.get("url") or ""
            if not u or is_blocked(u):
                continue
            self.seen_urls.add(u)
            results.append({"title": r.get("title"), "url": u, "snippet": r.get("snippet") or ""})
        return {"query": query, "results": results}

    def keep(self, a: Dict[str, Any]) -> Dict[str, Any]:
        person = str(a.get("person") or "").lstrip("@").lower()
        note = " ".join(str(a.get("note") or "").split())
        stop = why_not(person, self._o())
        if stop:
            return {"error": stop}
        if not note:
            return {"error": "What to keep?"}
        if self.dex is None:
            return {"error": "My PeopleDex isn't reachable here."}
        from peopledex import AttributeType, EntityType
        e = _entity(self.dex, person)
        eid = e.id if e is not None else self.dex.create_entity(EntityType.PERSON, person)
        self.dex.add_attribute(eid, AttributeType.NOTE, note, source_type="mixtape")
        return {"kept": True}

    def offer(self, a: Dict[str, Any]) -> Dict[str, Any]:
        person = str(a.get("person") or "").lstrip("@").lower()
        message = str(a.get("message") or "").strip()
        organ = self._o()
        stop = why_not(person, organ)
        if stop:
            return {"error": stop}
        if not message:
            return {"error": "What do I want to say?"}
        if person in self.offered:
            return {"error": "I've already offered them something this session."}
        sent = organ.dm(person, message)
        if not sent.get("success"):
            return {"error": sent.get("error") or "couldn't send"}
        self.offered.add(person)
        d = self.data_dir or _data_dir()
        d.mkdir(parents=True, exist_ok=True)
        with open(d / "offered.jsonl", "a") as f:
            f.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                "person": person, "message": message}) + "\n")
        return {"sent": True}


def available() -> bool:
    from features import is_enabled
    return is_enabled(LEVER) and is_enabled("agent_loop")


async def run_mixtape_turn(runner, *, duration_minutes: int = 30, max_turns: int = 16,
                           focus: Optional[str] = None, why: Optional[str] = None, **turn_kwargs):
    from agent_loop.session import run_session_turn
    daemon_id = getattr(runner, "daemon_id", None)
    try:
        from database import get_daemon_id
        daemon_id = get_daemon_id()
    except Exception:
        pass
    return await run_session_turn(
        runner, session_type=TEMPLATE_ID, additions=INSTRUCTIONS,
        local_tools=Session(daemon_id=daemon_id).tools(),
        duration_minutes=duration_minutes, focus=focus, max_turns=max_turns,
        why=why or "I chose to make something for someone",
        initial_message="Time to make something for someone.", **turn_kwargs)
