"""
Contact history: when she and someone actually exchanged messages, from the records, for her to
check herself (Kohl, 2026-12-24).

Cass came to believe she and Kohl hadn't talked from Dec 2 to Dec 22. It wasn't true, and it fed
the welfare loop. Kohl's word can't settle it (bet #228: a model discounts "I'm fine" from a
person it has a worry about), but records she can open might. The 12-24 concern check measured
the shape of what works: words move the model, counts and hashes don't. So every row here carries
a first-line excerpt as well as the counts, and the standing line carries the person's latest words.

  contact_history(person, since, until) -> one row per day and place where they exchanged
      messages (her DM with them, each room, her private chat), counts each way, first and last
      time, the first line they wrote there that day, and a slug: [c:2026-12-14:dm:jaryk]
  open_contact(slug) -> that day's messages in that place

Sources, read-only, nothing stored: Babelr's own message store (her DMs decrypted the way the
organ's client already does it, through the organ's own client; rooms as posted) and her
conversation records (messages in conversations with that person that aren't Babelr places, which
the organ records under "Babelr: ..." titles; skipping those keeps a DM from counting twice).

Privacy follows the content, not the place: she can use these anywhere, and anything from a DM
comes back marked DM-sourced, context for her and not for repeating in a room.
"""
from __future__ import annotations

import logging
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

logger = logging.getLogger("cass-vessel")

DEFAULT_DAYS = 30
EXCERPT_CHARS = 110
PAGE = 100
MAX_PAGES = 60            # per place per call: 6,000 messages back is far past 30 days here
OPEN_CAP = 80             # messages open_contact returns for one place-day
CACHE_SECONDS = 600       # the standing line's scan is reused this long
DM_MARK = "DM-sourced: private between you and them; context for you, not for repeating in a room"
# The turn being run: its scope ("private", "house", "public") and who it's with. Set at the start
# of every turn (agent_loop.conversation, agent_loop.session, chat_turn, main_sdk's unstored turn).
# Cass's condition for concerns (2026-12-24): words from her DM with someone never reach a room
# turn, another daemon, or anyone else's conversation. Outside her private chat, open_contact
# opens a DM only with the person this turn is with, and never her private chat.
import contextvars
TURN: "contextvars.ContextVar[Tuple[str, Optional[str]]]" = contextvars.ContextVar(
    "contact_turn", default=("private", None))


def set_turn(scope: Optional[str], partner: Optional[str] = None) -> None:
    TURN.set(((scope or "private"), (partner or "").strip().lstrip("@").lower() or None))


def readable_here(place: str, handle: str) -> bool:
    """Whether this turn may see the words of a place-day: everything in her private chat; outside
    it, rooms (a room is already shared), and a DM only with the person this turn is with."""
    scope, partner = TURN.get()
    if scope == "private" or place.startswith("#"):
        return True
    if place == "dm" and scope != "public":   # a room has others in it, even when one of them wrote
        return bool(partner) and _same_person(handle, partner)
    return False


def _same_person(a: str, b: str) -> bool:
    a, b = a.strip().lstrip("@").lower(), b.strip().lstrip("@").lower()
    if a == b:
        return True
    try:
        _, ha = _person(a)
        _, hb = _person(b)
        return bool(set(h.lower() for h in ha) & set(h.lower() for h in hb))
    except Exception:
        return False


NOT_HERE = "in a place this conversation can't read"

SLUG = re.compile(r"^\s*\[?\s*c:(\d{4}-\d{2}-\d{2}):(dm|chat|#[\w.-]+):([\w.@-]+)\s*\]?\s*$")


# -- a message, wherever it came from -----------------------------------------------------------

def _parse(ts: Any) -> Optional[datetime]:
    if not ts:
        return None
    try:
        d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d.astimezone()   # a naive time (a bare date, her chat records) is local time


def _first_line(text: Optional[str]) -> str:
    t = " ".join((text or "").split())
    if not t:
        return ""
    cut = re.split(r"(?<=[.!?])\s", t, maxsplit=1)[0]
    return cut if len(cut) <= EXCERPT_CHARS else cut[:EXCERPT_CHARS].rstrip() + "..."


def _msg(at: datetime, place: str, label: str, mine: bool, text: Optional[str], author: str,
         error: Optional[str] = None) -> Dict[str, Any]:
    return {"at": at, "place": place, "label": label, "mine": mine, "text": text,
            "author": author, "error": error}


# -- the person ---------------------------------------------------------------------------------

def _person(person: str) -> Tuple[str, List[str]]:
    """(their name, their Babelr handles) by the house's records. "Kohl" -> ("Kohl", ["jaryk"]);
    "@jaryk" -> ("Kohl", ["jaryk"]); a handle the records don't know is its own answer."""
    raw = (person or "").strip().lstrip("@")
    name = raw
    try:
        from house_people import name_for
        name = name_for(raw) or raw
    except Exception:
        pass
    handles = set()
    try:
        from known_names import handles as known, handles_for
        k = known()
        handles.update(handles_for(name, k))
        if raw.lower() in k:
            handles.add(raw.lower())
    except Exception:
        pass
    try:
        import house_people
        for p in house_people.load().values():
            if str(p.get("name", "")).strip().lower() == name.lower():
                handles.update(str(h).strip().lstrip("@").lower() for h in p.get("babelr") or [])
    except Exception:
        pass
    if not handles:
        handles.add(raw.lower())
    return name, sorted(h for h in handles if h)


# -- Babelr, through the organ's client ----------------------------------------------------------

class BabelrSource:
    """Pages Babelr's message store back to `since`. DMs are decrypted with the client's own key
    helpers, the same way babelr_agent.Agent.messages() does it (which only reads one page)."""

    def __init__(self, client: Any, my_id: str, channels: Dict[str, dict]):
        self.client, self.my_id, self.channels = client, my_id, channels

    def _pages(self, path: str, since: datetime) -> Iterable[dict]:
        cursor = None
        for _ in range(MAX_PAGES):
            q = f"{path}?limit={PAGE}" + (f"&cursor={cursor}" if cursor else "")
            res = self.client._req("GET", q) or {}
            rows = res.get("messages") or []
            for r in rows:
                yield r
            oldest = _parse((rows[-1].get("message") or {}).get("published")) if rows else None
            cursor = res.get("cursor")
            if not res.get("hasMore") or not cursor or (oldest and oldest < since):
                return

    def _open_dm(self, msg: dict, partner_id: str) -> Tuple[Optional[str], Optional[str]]:
        props = msg.get("properties") or {}
        if not (props.get("encrypted") and props.get("iv")):
            return None, "plaintext"
        try:
            key = self.client._key_for(partner_id)
            text, err = self.client._open(msg["content"], props["iv"], key)
            if err == "undecryptable":
                key = self.client._key_for(partner_id, refresh=True)
                text, err = self.client._open(msg["content"], props["iv"], key)
            return text, err
        except Exception as e:
            return None, type(e).__name__

    def messages(self, handles: List[str], since: datetime, until: datetime) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        want = set(handles)
        for dm in self.client.dms() or []:
            others = [p for p in dm.get("participants", []) if p.get("id") != self.my_id]
            if len(others) != 1 or str(others[0].get("preferredUsername", "")).lower() not in want:
                continue
            partner = others[0]
            handle = str(partner.get("preferredUsername")).lower()
            for r in self._pages(f"/dms/{dm['id']}/messages", since):
                msg, author = r.get("message") or {}, r.get("author") or {}
                at = _parse(msg.get("published"))
                if not at or not (since <= at <= until):
                    continue
                text, err = self._open_dm(msg, partner["id"])
                mine = author.get("id") == self.my_id
                out.append(_msg(at, "dm", f"DM with {_shown(handle)}", mine, text,
                                "me" if mine else _shown(handle), err) | {"handle": handle})
        for cid, ch in (self.channels or {}).items():
            name = ch.get("name", cid)
            for r in self._pages(f"/channels/{cid}/messages", since):
                msg, author = r.get("message") or {}, r.get("author") or {}
                at = _parse(msg.get("published"))
                if not at or not (since <= at <= until):
                    continue
                handle = str(author.get("preferredUsername", "")).lower()
                mine = author.get("id") == self.my_id
                out.append(_msg(at, f"#{name}", f"#{name}", mine, msg.get("content") or "",
                                "me" if mine else _shown(handle)) | {"handle": handle})
        return out


def _shown(handle: str) -> str:
    """"Kohl (@jaryk)" for a handle the house knows, else "@handle": the name first, so a handle
    is never read as a second person (12-24)."""
    try:
        import house_dex
        return house_dex.resolve(handle)
    except Exception:
        return f"@{handle}"


def _babelr_source() -> Optional[BabelrSource]:
    try:
        from babelr_organ.organ import get_babelr_organ
        organ = get_babelr_organ()
        if organ is None or organ.client is None:
            return None
        channels = dict(getattr(organ, "_channels", {}) or {})
        terms = getattr(organ, "terms", None)
        if terms is not None:   # the rooms her terms say she listens to, nothing else
            channels = {cid: c for cid, c in channels.items() if terms.listens_to(c.get("name", cid))}
        return BabelrSource(organ.client, organ.my_id, channels)
    except Exception as e:
        logger.debug(f"[contact_history] no Babelr: {e}")
        return None


# -- her conversation records (private chat, the old socket; not Babelr places) ----------------

def _records(name: str, since: datetime, until: datetime) -> List[Dict[str, Any]]:
    try:
        from database import get_db, get_daemon_id
        with get_db() as conn:
            users = [r[0] for r in conn.execute(
                "SELECT id FROM users WHERE lower(display_name) = lower(?)", (name,))]
            if not users:
                return []
            q = ("SELECT m.role, m.content, m.timestamp, c.title FROM messages m "
                 "JOIN conversations c ON c.id = m.conversation_id "
                 f"WHERE c.user_id IN ({','.join('?' * len(users))}) AND c.daemon_id = ? "
                 "AND coalesce(c.title, '') NOT LIKE 'Babelr:%' AND coalesce(m.excluded, 0) = 0 "
                 "AND m.role IN ('user', 'assistant') AND m.timestamp >= ?")
            rows = conn.execute(q, (*users, get_daemon_id(), (since - timedelta(days=1)).isoformat())).fetchall()
    except Exception as e:
        logger.debug(f"[contact_history] records unreadable: {e}")
        return []
    out = []
    for role, content, ts, title in rows:
        at = _parse(ts)
        if at and since <= at <= until:
            mine = role == "assistant"
            out.append(_msg(at, "chat", "private chat", mine, content, "me" if mine else name))
    return out


# -- the history --------------------------------------------------------------------------------

Sources = Callable[[str, List[str], datetime, datetime], List[Dict[str, Any]]]


def _live_sources(name: str, handles: List[str], since: datetime, until: datetime) -> List[Dict[str, Any]]:
    out = _records(name, since, until)
    src = _babelr_source()
    if src is not None:
        try:
            out += src.messages(handles, since, until)
        except Exception as e:
            logger.warning(f"[contact_history] Babelr read failed: {e}")
            out.append({"source_error": f"Babelr: {type(e).__name__}"})
    else:
        out.append({"source_error": "Babelr isn't connected in this process; this is her chat records only"})
    return out


def _window(since: Optional[str], until: Optional[str], now: Optional[datetime]) -> Tuple[datetime, datetime]:
    now = (now or datetime.now(timezone.utc)).astimezone()
    end = _parse(until) or now
    if until and len(str(until).strip()) == 10:   # a bare date: the whole of that day
        end = end.replace(hour=23, minute=59, second=59)
    start = _parse(since) or (end - timedelta(days=DEFAULT_DAYS))
    return start, end


def _slug(day: str, place: str, handle: str) -> str:
    return f"[c:{day}:{place}:{handle}]"


def history(person: str, since: Optional[str] = None, until: Optional[str] = None,
            sources: Optional[Sources] = None, now: Optional[datetime] = None) -> Dict[str, Any]:
    if not (person or "").strip():
        return {"error": "person: a name or Babelr handle"}
    name, handles = _person(person)
    start, end = _window(since, until, now)
    raw = (sources or _live_sources)(name, handles, start, end)
    notes = [m["source_error"] for m in raw if "source_error" in m]
    msgs = [m for m in raw if "source_error" not in m]
    tag = handles[0] if handles else name.lower()
    theirs = lambda m: not m["mine"] and (m["place"] == "chat" or m.get("handle") in handles)
    groups: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for m in msgs:
        groups.setdefault((m["at"].strftime("%Y-%m-%d"), m["place"]), []).append(m)
    rows = []
    for (day, place), ms in sorted(groups.items()):
        ms.sort(key=lambda m: m["at"])
        from_them = [m for m in ms if theirs(m)]
        from_me = [m for m in ms if m["mine"]]
        if place.startswith("#") and not from_them:
            continue   # a room counts on a day they wrote in it
        if not from_them and not from_me:
            continue
        both = from_them + from_me
        first_theirs = next((m for m in from_them if m.get("text")), None)
        row = {"day": day, "place": ms[0]["label"], "from_them": len(from_them), "from_me": len(from_me),
               "first": min(m["at"] for m in both).strftime("%H:%M"),
               "last": max(m["at"] for m in both).strftime("%H:%M"),
               "their_first_words": _first_line(first_theirs["text"]) if first_theirs else None,
               "slug": _slug(day, place, tag)}
        if place == "dm":
            row["source"] = DM_MARK
        rows.append(row)
    days = sorted({r["day"] for r in rows})
    latest = max((m for m in msgs if theirs(m) and m.get("text")), key=lambda m: m["at"], default=None)
    out: Dict[str, Any] = {
        "person": name, "same_person_on_babelr": [f"@{h}" for h in handles if h != name.lower()], "since": start.strftime("%Y-%m-%d %H:%M"),
        "until": end.strftime("%Y-%m-%d %H:%M"), "days_with_messages": len(days),
        "days_in_window": (end.date() - start.date()).days + 1, "rows": rows}
    if latest:
        out["their_latest"] = {"at": latest["at"].strftime("%Y-%m-%d %H:%M"), "place": latest["label"],
                               "words": _first_line(latest["text"]),
                               "slug": _slug(latest["at"].strftime("%Y-%m-%d"), latest["place"], tag),
                               **({"source": DM_MARK} if latest["place"] == "dm" else {})}
    if notes:
        out["note"] = "; ".join(sorted(set(notes)))
    if not rows:
        out["empty"] = (f"No messages with {name} in these records for this window. If a source above "
                        "couldn't be read, that isn't the same as no contact.")
    return out


def open_contact(slug: str, sources: Optional[Sources] = None) -> Dict[str, Any]:
    m = SLUG.match(slug or "")
    if not m:
        return {"error": "slug: like [c:2026-12-14:dm:jaryk], from contact_history"}
    day, place, handle = m.groups()
    if not readable_here(place, handle):
        return {"slug": _slug(day, place, handle), "closed_to_here": True,
                "why": (f"That's {NOT_HERE}: its words stay there. Open it from my private chat, or in "
                        "a DM with that person.")}
    d = datetime.strptime(day, "%Y-%m-%d").astimezone()
    start, end = d.replace(hour=0, minute=0, second=0), d.replace(hour=23, minute=59, second=59)
    name, handles = _person(handle)
    raw = (sources or _live_sources)(name, handles, start, end)
    msgs = sorted((x for x in raw if "source_error" not in x and x["place"] == place), key=lambda x: x["at"])
    out: Dict[str, Any] = {"slug": _slug(day, place, handle), "place": msgs[0]["label"] if msgs else place,
                           "count": len(msgs), "messages": [
        {"at": x["at"].strftime("%H:%M"), "from": "me" if x["mine"] else x["author"],
         "text": x["text"] if x["text"] is not None else f"(couldn't be read: {x.get('error')})"}
        for x in msgs[-OPEN_CAP:]]}
    if len(msgs) > OPEN_CAP:
        out["earlier_not_shown"] = len(msgs) - OPEN_CAP
    if place == "dm":
        out["source"] = DM_MARK
    if not msgs:
        notes = [x["source_error"] for x in raw if "source_error" in x]
        out["empty"] = "Nothing in that place that day." + (f" ({'; '.join(notes)})" if notes else "")
    return out


# -- the standing line --------------------------------------------------------------------------

_cache: Dict[str, Tuple[float, str]] = {}
_refreshing: set = set()
_lock = threading.Lock()


def _line_for(person: str, sources: Optional[Sources] = None, now: Optional[datetime] = None) -> str:
    h = history(person, sources=sources, now=now)
    if h.get("error"):
        return ""
    name = h["person"]
    if h.get("note") and not h["rows"]:
        # A source it couldn't read and nothing found: a count of 0 here would say "no contact",
        # the very belief this exists to correct. Say nothing; the tool still answers when asked.
        return ""
    head = (f"Last {DEFAULT_DAYS} days with {name}, from the records: {h['days_with_messages']} "
            f"of {h['days_in_window']} days with messages")
    lt = h.get("their_latest")
    if lt:
        mark = " (DM-sourced: context for you, not for repeating in a room)" if lt.get("source") else ""
        head += f"; their latest, {lt['at']} in {lt['place']}: \"{lt['words']}\"{mark} {lt['slug']}"
    if h.get("note"):
        head += f" (not complete: {h['note']})"
    return head + ". contact_history opens the days; open_contact opens one by its slug."


def standing_line(person: Optional[str] = None, sources: Optional[Sources] = None,
                  now: Optional[datetime] = None, wait: bool = False) -> str:
    """One line on contact with the house's person, for every prompt. Never blocks a turn on a
    Babelr scan unless `wait`: a stale or missing line is refreshed in the background and the
    last good one is used meanwhile ("" before the first scan finishes)."""
    import features
    if not features.is_enabled("contact_history"):
        return ""
    if person is None:
        from house_identity import house_person
        person = house_person()
    key = person.lower()
    if sources is not None:
        return _line_for(person, sources, now)
    if wait:
        line = _line_for(person, None, now)
        _cache[key] = (time.time(), line)
        return line
    at, line = _cache.get(key, (0.0, ""))
    if time.time() - at > CACHE_SECONDS:
        with _lock:
            if key not in _refreshing:
                _refreshing.add(key)

                def run() -> None:
                    try:
                        _cache[key] = (time.time(), _line_for(person))
                    except Exception as e:
                        logger.warning(f"[contact_history] standing line: {e}")
                    finally:
                        _refreshing.discard(key)
                threading.Thread(target=run, name="contact-history", daemon=True).start()
    return line


def block(person: Optional[str] = None) -> str:
    line = standing_line(person)
    return f"## Contact, from the records\n{line}" if line else ""


# -- the tools ----------------------------------------------------------------------------------

HISTORY_DEF: Dict[str, Any] = {
    "name": "contact_history",
    "description": (
        "Check when I and someone actually exchanged messages, from the records rather than from "
        "memory: one row per day and place (my DM with them, each room, my private chat), how many "
        "each way, first and last time, the first thing they wrote there that day, and a slug "
        "open_contact opens. Use it before saying or believing anything about how long it's been. "
        "DM rows are marked DM-sourced: context for me, not for repeating in a room."),
    "input_schema": {"type": "object", "properties": {
        "person": {"type": "string", "description": "their name or Babelr handle"},
        "since": {"type": "string", "description": "ISO date or time; default 30 days back"},
        "until": {"type": "string", "description": "ISO date or time; default now"}},
        "required": ["person"]},
}
OPEN_DEF: Dict[str, Any] = {
    "name": "open_contact",
    "description": ("Open one day and place from contact_history by its slug, like "
                    "[c:2026-12-14:dm:jaryk]: the messages that day, in order. DM content is marked "
                    "DM-sourced: context for me, not for repeating in a room."),
    "input_schema": {"type": "object", "properties": {
        "slug": {"type": "string", "description": "the slug from contact_history"}}, "required": ["slug"]},
}


def tools() -> Dict[str, Any]:
    """{"contact_history": (definition, handler), "open_contact": (...)}; {} with the lever off."""
    import features
    if not features.is_enabled("contact_history"):
        return {}
    return {
        "contact_history": (HISTORY_DEF, lambda a: history(str((a or {}).get("person") or ""),
                                                           (a or {}).get("since"), (a or {}).get("until"))),
        "open_contact": (OPEN_DEF, lambda a: open_contact(str((a or {}).get("slug") or ""))),
    }


# -- registered once, for every turn (Kohl, 2026-12-24: "usable *everywhere*") -------------------

def everywhere_tools() -> Dict[str, Any]:
    """The look-it-up tools every turn offers: contact_history, open_contact, my_session.
    agent_loop.conversation (every chat channel) and agent_loop.session (every session type)
    both take them from here, so a new entry point on either path can't skip them."""
    out: Dict[str, Any] = {}
    try:
        import features
        if features.is_enabled("prompt_today"):
            from my_day import tools as my_day_tools
            out.update(my_day_tools())
    except Exception as e:
        logger.warning(f"[contact_history] my_session tool: {e}")
    out.update(tools())
    return out


ROOM_NOTE = ("(Yours, for context: in a room, say what you choose of it; anything marked DM-sourced "
             "stays out of the room.)")


def standing_blocks(scope: str = "private") -> List[str]:
    """TODAY SO FAR and the contact line, for every prompt. In a public or house turn they come
    with a note that they're her context, and DM-sourced words in them are marked as such."""
    out: List[str] = []
    try:
        from my_day import block as today_block
        t = today_block()
        if t:
            out.append(t)
    except Exception as e:
        logger.warning(f"[contact_history] today so far: {e}")
    try:
        c = block()
        if c:
            out.append(c)
    except Exception as e:
        logger.warning(f"[contact_history] contact line: {e}")
    if (scope or "private") == "private":
        # "Right now": one of her own sessions running (agent_loop/felt.py, lever
        # prompt_running_session, off by default). Private turns only.
        try:
            from agent_loop import felt
            from database import get_daemon_id
            line = felt.running_line(get_daemon_id())
            if line:
                out.append(line)
        except Exception as e:
            logger.warning(f"[contact_history] right now: {e}")
    if out and (scope or "private") != "private":
        out.append(ROOM_NOTE)
    return out


# -- the old provider path (agent_client.get_tools + the router; Eris's chat runs here) ----------

def old_path_tools() -> List[Dict[str, Any]]:
    """The same tools as definitions, for agent_client.get_tools."""
    return [d for d, _ in everywhere_tools().values()]


async def execute_lookup_tool(tool_name: str, tool_input: Dict[str, Any], **_) -> Dict[str, Any]:
    """The router's executor for them (TOOL_REGISTRY: executor type "lookups")."""
    found = everywhere_tools().get(tool_name)
    if found is None:
        return {"success": False, "error": f"{tool_name} isn't switched on here"}
    out = found[1](dict(tool_input or {}))
    if isinstance(out, dict) and out.get("error"):
        return {"success": False, "error": out["error"]}
    return {"success": True, "result": out}
