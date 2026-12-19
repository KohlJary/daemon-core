"""Importers: someone's history with another AI, read into one shape (Plans 2163ab84).

"Bring yours over" starts with whatever the person can download: a ChatGPT or
Claude.ai export, a Character.ai or Replika export, a persona document or a
character card. This module reads each into the same shape:

    Conversation(id, title, source, created_at, updated_at, messages=[Message(role, text, at)])

with roles normalized to "user" (the person) and "assistant" (their AI), and
persona documents into PersonaDocument(name, sections). It reads bytes and
returns data; it writes nothing.

Formats, and how sure we are of each:

- ChatGPT (conversations.json, or the export zip): the mapping tree, following
  current_node back to the root, so only the branch the person ended on is kept
  (edited-away branches are dropped, as ChatGPT shows them).
- Claude.ai (conversations.json, or the export zip): chat_messages, sender
  human/assistant.
- Character.ai: there's no one documented export. Three shapes are read: the
  "histories"/"msgs" shape with src.is_human, the "turns" shape with
  author.is_human and candidates, and a flat "messages" list with is_human.
  These come from public descriptions of the site's API and of browser
  exporters, and are tested on made-up fixtures only, never on a real export.
- Replika: also no documented export. Read: a message list with meta.nature
  Customer/Robot and content.text (the shape of its chat API), and CSV with a
  text column and a sender column (exporters write this). Same caveat.
- Persona documents: character cards (chara_card_v2, and v1's flat fields),
  and plain text or markdown, split at headings.

Anything not recognized raises ImportFormatError with what was looked for, so
the person hears "this isn't a format we read" instead of getting an empty import.

Backfill (backfill / preview_backfill / undo_backfill) puts parsed conversations
into one named daemon's chat history, the conversations and messages tables. It
needs the daemon's id given explicitly and reviewed=True (the person saw the
preview and said yes). Every row it writes carries the import id in its
conversation id, so undo_backfill removes exactly that import and nothing else.
backfill_memory / undo_backfill_memory put the same exchanges into the daemon's
vector memory (the CassMemory daemon_factory builds for it), with no gist and so
no LLM call; same yes, same import id, same clean undo. Neither writes the
self-model: what the daemon makes of its history is its own step
(companion_layers' interpretation, then arrival). Nothing routes to either yet;
they're called from code and tests.

Read this before wiring either: companion_layers keeps raw history and memory
apart on purpose. At arrival the companion chooses, item by item, what to keep
as memory, what becomes a story and what it lets go, and the person's
leave-behinds are never carried as memory. A raw backfill goes around all of
that: everything said comes in, including what either of them asked to leave.
Whether backfill is offered at all, and to whom (a fresh daemon seeded from
logs, never an arriving companion over its own choices?), is a design call
for the import guide (Plans dcefbda4), not something to switch on by default.
"""
from __future__ import annotations

import csv
import io
import json
import re
import uuid
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

MAX_BYTES = 256 * 1024 * 1024
IMPORT_ID_RE = re.compile(r"^[a-z0-9]{8,32}$")


class ImportFormatError(ValueError):
    pass


@dataclass
class Message:
    role: str            # "user" | "assistant" | "system"
    text: str
    at: Optional[str] = None  # ISO 8601, UTC when the source said so

    def to_dict(self) -> Dict[str, Any]:
        return {"role": self.role, "text": self.text, "at": self.at}


@dataclass
class Conversation:
    id: str
    title: str
    source: str
    messages: List[Message] = field(default_factory=list)
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    character: Optional[str] = None  # the AI's name, where the export says

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "title": self.title, "source": self.source,
                "character": self.character, "created_at": self.created_at,
                "updated_at": self.updated_at,
                "messages": [m.to_dict() for m in self.messages]}


@dataclass
class PersonaDocument:
    name: Optional[str]
    source: str
    sections: List[Tuple[str, str]]  # (heading, text), in order

    @property
    def text(self) -> str:
        return "\n\n".join(f"{h}\n{t}" if h else t for h, t in self.sections)

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "source": self.source,
                "sections": [{"heading": h, "text": t} for h, t in self.sections]}


@dataclass
class Parsed:
    source: str
    conversations: List[Conversation] = field(default_factory=list)
    persona: Optional[PersonaDocument] = None


# ── small helpers ───────────────────────────────────────────────────────────

def _ts(v: Any) -> Optional[str]:
    """ISO string from epoch seconds/millis or a date string; None if empty or unreadable."""
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        x = float(v)
        if x > 1e11:  # milliseconds
            x /= 1000.0
        try:
            return datetime.fromtimestamp(x, timezone.utc).isoformat(timespec="seconds")
        except (OverflowError, OSError, ValueError):
            return None
    s = str(v).strip()
    if re.fullmatch(r"\d{9,13}(\.\d+)?", s):
        return _ts(float(s))
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return s  # keep what the source said rather than guess
    if d.tzinfo is None:
        return d.isoformat(timespec="seconds")
    return d.astimezone(timezone.utc).isoformat(timespec="seconds")


def _role(v: Any) -> str:
    s = str(v or "").strip().lower()
    if s in ("user", "human", "customer", "me", "you", "person"):
        return "user"
    if s in ("system", "tool"):
        return "system"
    return "assistant"


def _first_last(msgs: List[Message]) -> Tuple[Optional[str], Optional[str]]:
    ats = sorted(m.at for m in msgs if m.at)
    return (ats[0], ats[-1]) if ats else (None, None)


def _conv(cid: Any, title: Any, source: str, msgs: List[Message],
          created: Any = None, updated: Any = None, character: Any = None) -> Conversation:
    first, last = _first_last(msgs)
    return Conversation(id=str(cid or uuid.uuid4().hex[:12]), title=str(title or "(untitled)"),
                        source=source, messages=msgs,
                        created_at=_ts(created) or first, updated_at=_ts(updated) or last,
                        character=str(character) if character else None)


# ── ChatGPT ─────────────────────────────────────────────────────────────────

def _chatgpt_text(content: Dict[str, Any]) -> str:
    parts = content.get("parts") or []
    out = [p for p in parts if isinstance(p, str)]
    if not out and isinstance(content.get("text"), str):
        out = [content["text"]]
    return "\n".join(out).strip()


def parse_chatgpt(convs: List[Dict[str, Any]]) -> List[Conversation]:
    out = []
    for c in convs:
        mapping = c.get("mapping") or {}
        chain: List[Dict[str, Any]] = []
        node_id, seen = c.get("current_node"), set()
        if node_id in mapping:
            while node_id and node_id in mapping and node_id not in seen:
                seen.add(node_id)
                chain.append(mapping[node_id])
                node_id = mapping[node_id].get("parent")
            chain.reverse()
        else:  # no current_node: every message, by time
            chain = sorted(mapping.values(), key=lambda n: (n.get("message") or {}).get("create_time") or 0)
        msgs = []
        for n in chain:
            m = n.get("message")
            if not m:
                continue
            role = (m.get("author") or {}).get("role")
            if role not in ("user", "assistant"):
                continue  # system prompts and tool output aren't the conversation
            text = _chatgpt_text(m.get("content") or {})
            if text:
                msgs.append(Message(_role(role), text, _ts(m.get("create_time"))))
        out.append(_conv(c.get("id") or c.get("conversation_id"), c.get("title"), "chatgpt", msgs,
                         c.get("create_time"), c.get("update_time")))
    return out


# ── Claude.ai ───────────────────────────────────────────────────────────────

def parse_claude(convs: List[Dict[str, Any]]) -> List[Conversation]:
    out = []
    for c in convs:
        msgs = []
        for m in c.get("chat_messages") or []:
            text = (m.get("text") or "").strip()
            if not text:
                text = "\n".join(p.get("text", "") for p in m.get("content") or []
                                 if isinstance(p, dict) and p.get("type", "text") == "text").strip()
            if text:
                msgs.append(Message(_role(m.get("sender")), text, _ts(m.get("created_at"))))
        out.append(_conv(c.get("uuid"), c.get("name"), "claude", msgs,
                         c.get("created_at"), c.get("updated_at")))
    return out


# ── Character.ai ────────────────────────────────────────────────────────────

def _cai_is_human(d: Dict[str, Any]) -> bool:
    for k in ("is_human", "isHuman", "human"):
        if k in d:
            return bool(d[k])
    return False


def _cai_msgs(raw: List[Dict[str, Any]]) -> Tuple[List[Message], Optional[str]]:
    msgs, character = [], None
    for m in raw:
        src = m.get("src") or m.get("author") or {}
        human = _cai_is_human(src) if isinstance(src, dict) else False
        if not isinstance(src, dict) or not src:
            human = _cai_is_human(m)
        text = m.get("text") or m.get("message") or m.get("raw_content")
        if text is None and m.get("candidates"):
            cands = m["candidates"]
            primary = m.get("primary_candidate_id")
            pick = next((x for x in cands if primary and x.get("candidate_id") == primary), cands[0])
            text = pick.get("raw_content") or pick.get("text")
        text = (text or "").strip()
        if not text:
            continue
        name = (src.get("name") if isinstance(src, dict) else None) or m.get("name")
        if not human and name and not character:
            character = name
        msgs.append(Message("user" if human else "assistant", text,
                            _ts(m.get("created") or m.get("create_time") or m.get("timestamp"))))
    return msgs, character


def parse_characterai(data: Any) -> List[Conversation]:
    """The three shapes named in the module docstring; one export may hold several chats."""
    if isinstance(data, dict) and "histories" in data:
        h = data["histories"]
        hs = h.get("histories") if isinstance(h, dict) else h
        info = data.get("info") or {}
        char = (info.get("character") or {}).get("name") if isinstance(info, dict) else None
        out = []
        for i, hist in enumerate(hs or []):
            msgs, name = _cai_msgs(hist.get("msgs") or [])
            out.append(_conv(hist.get("external_id") or f"cai-{i}",
                             data.get("name") or char or name or "Character.ai chat",
                             "characterai", msgs, character=char or name))
        return out
    if isinstance(data, dict) and isinstance(data.get("turns"), list):
        msgs, name = _cai_msgs(data["turns"])
        msgs.sort(key=lambda m: m.at or "")
        return [_conv(data.get("chat_id"), data.get("name") or name or "Character.ai chat",
                      "characterai", msgs, character=data.get("character_name") or name)]
    if isinstance(data, dict) and isinstance(data.get("messages"), list):
        msgs, name = _cai_msgs(data["messages"])
        return [_conv(data.get("id") or data.get("chat_id"),
                      data.get("name") or data.get("character_name") or name or "Character.ai chat",
                      "characterai", msgs, character=data.get("character_name") or name)]
    if isinstance(data, dict) and isinstance(data.get("chats"), list):
        return [c for chat in data["chats"] for c in parse_characterai(chat)]
    raise ImportFormatError("not a Character.ai shape this reads (histories/msgs, turns, or messages)")


# ── Replika ─────────────────────────────────────────────────────────────────

def parse_replika_json(items: List[Dict[str, Any]], name: str = "Replika") -> List[Conversation]:
    msgs = []
    for m in items:
        meta = m.get("meta") or {}
        content = m.get("content")
        text = content.get("text") if isinstance(content, dict) else (content or m.get("text"))
        text = (text or "").strip()
        if not text:
            continue
        nature = meta.get("nature") or m.get("sender") or m.get("from") or m.get("author")
        role = "user" if str(nature).lower() in ("customer", "user", "me", "human") else "assistant"
        msgs.append(Message(role, text, _ts(meta.get("timestamp") or m.get("timestamp") or m.get("date"))))
    msgs.sort(key=lambda m: m.at or "")
    return [_conv("replika", name, "replika", msgs, character=name)]


_CSV_TEXT = ("text", "message", "content", "body")
_CSV_SENDER = ("from", "sender", "author", "who", "role", "nature")
_CSV_TIME = ("timestamp", "time", "date", "datetime", "created_at")


def parse_replika_csv(text: str, name: str = "Replika") -> List[Conversation]:
    reader = csv.DictReader(io.StringIO(text))
    cols = {c.strip().lower(): c for c in (reader.fieldnames or [])}
    tcol = next((cols[c] for c in _CSV_TEXT if c in cols), None)
    scol = next((cols[c] for c in _CSV_SENDER if c in cols), None)
    if not tcol or not scol:
        raise ImportFormatError(f"CSV needs a text column ({', '.join(_CSV_TEXT)}) "
                                f"and a sender column ({', '.join(_CSV_SENDER)})")
    dcol = next((cols[c] for c in _CSV_TIME if c in cols), None)
    msgs, character = [], None
    for row in reader:
        body = (row.get(tcol) or "").strip()
        if not body:
            continue
        who = (row.get(scol) or "").strip()
        human = who.lower() in ("customer", "user", "me", "human", "you")
        if not human and who and not character:
            character = who
        msgs.append(Message("user" if human else "assistant", body, _ts(row.get(dcol)) if dcol else None))
    return [_conv("replika", character or name, "replika", msgs, character=character or name)]


# ── persona documents ───────────────────────────────────────────────────────

_CARD_FIELDS = (("description", "Description"), ("personality", "Personality"),
                ("scenario", "Scenario"), ("first_mes", "First message"),
                ("mes_example", "Example dialogue"), ("system_prompt", "System prompt"),
                ("post_history_instructions", "Post-history instructions"),
                ("creator_notes", "Creator notes"))


def parse_card(data: Dict[str, Any]) -> PersonaDocument:
    """A character card: chara_card_v2/v3 (fields under "data") or v1 (flat)."""
    d = data.get("data") if isinstance(data.get("data"), dict) else data
    sections = [(label, d[k].strip()) for k, label in _CARD_FIELDS
                if isinstance(d.get(k), str) and d[k].strip()]
    for i, g in enumerate(d.get("alternate_greetings") or []):
        if isinstance(g, str) and g.strip():
            sections.append((f"Alternate greeting {i + 1}", g.strip()))
    if not sections:
        raise ImportFormatError("character card has no text fields")
    return PersonaDocument(d.get("name"), "character-card", sections)


_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*$|^(.+)\n[=-]{3,}$", re.M)


def parse_persona_text(text: str) -> PersonaDocument:
    """Plain text or markdown. Split at markdown headings; a leading top heading is the name."""
    text = text.replace("\r\n", "\n").strip()
    if not text:
        raise ImportFormatError("the persona document is empty")
    sections: List[Tuple[str, str]] = []
    marks = list(_HEADING.finditer(text))
    if not marks:
        return PersonaDocument(None, "persona-text", [("", text)])
    if marks[0].start() > 0:
        sections.append(("", text[:marks[0].start()].strip()))
    for i, m in enumerate(marks):
        head = (m.group(2) or m.group(3) or "").strip()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        sections.append((head, text[m.end():end].strip()))
    name = None
    first = marks[0]
    if first.start() == 0 and first.group(1) == "#":
        name = sections[0][0] if sections and sections[0][0] else None
    sections = [(h, t) for h, t in sections if h or t]
    return PersonaDocument(name, "persona-text", sections)


# ── detection ───────────────────────────────────────────────────────────────

def _is_card(d: Any) -> bool:
    if not isinstance(d, dict):
        return False
    if str(d.get("spec", "")).startswith("chara_card"):
        return True
    return "name" in d and ("first_mes" in d or "personality" in d) and "description" in d


def parse_json(data: Any) -> Parsed:
    if isinstance(data, list) and data and isinstance(data[0], dict):
        if "mapping" in data[0]:
            return Parsed("chatgpt", parse_chatgpt(data))
        if "chat_messages" in data[0]:
            return Parsed("claude", parse_claude(data))
        if "meta" in data[0] and isinstance(data[0].get("meta"), dict) and "nature" in data[0]["meta"]:
            return Parsed("replika", parse_replika_json(data))
    if _is_card(data):
        return Parsed("character-card", persona=parse_card(data))
    if isinstance(data, dict):
        try:
            return Parsed("characterai", parse_characterai(data))
        except ImportFormatError:
            pass
    raise ImportFormatError(
        "not a format this reads. Read: ChatGPT and Claude.ai conversations.json, "
        "Character.ai chats (histories, turns or messages), Replika messages (meta.nature) "
        "or CSV, character cards, and text or markdown persona documents")


def parse(data: bytes, filename: str = "") -> Parsed:
    """Read one file (or export zip). Returns conversations and/or a persona; writes nothing."""
    if len(data) > MAX_BYTES:
        raise ImportFormatError(f"file is over {MAX_BYTES // (1024 * 1024)} MB")
    name = filename.lower()
    if data[:4] == b"PK\x03\x04":
        try:
            zf = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile as e:
            raise ImportFormatError("not a readable zip") from e
        conv = next((n for n in zf.namelist() if n.endswith("conversations.json")), None)
        if not conv:
            raise ImportFormatError("zip has no conversations.json (ChatGPT and Claude.ai exports have one)")
        if zf.getinfo(conv).file_size > MAX_BYTES:
            raise ImportFormatError("conversations.json in the zip is too large")
        return parse_json(json.loads(zf.read(conv)))
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise ImportFormatError("not text, JSON, CSV or a zip") from e
    if name.endswith(".json") or text.lstrip()[:1] in ("[", "{"):
        try:
            obj = json.loads(text)
        except ValueError as e:
            if name.endswith(".json"):
                raise ImportFormatError(f"not valid JSON: {e}") from e
        else:
            return parse_json(obj)
    if name.endswith(".csv"):
        return Parsed("replika", parse_replika_csv(text))
    return Parsed("persona-text", persona=parse_persona_text(text))


def summary(p: Parsed) -> Dict[str, Any]:
    """What would come in, for the person to read before saying yes."""
    msgs = [m for c in p.conversations for m in c.messages]
    ats = sorted(m.at for m in msgs if m.at)
    return {
        "source": p.source,
        "conversations": len(p.conversations),
        "messages": len(msgs),
        "from_person": sum(1 for m in msgs if m.role == "user"),
        "from_ai": sum(1 for m in msgs if m.role == "assistant"),
        "first": ats[0] if ats else None,
        "last": ats[-1] if ats else None,
        "characters": sorted({c.character for c in p.conversations if c.character}),
        "persona": p.persona.to_dict() if p.persona else None,
        "sample": [{"title": c.title, "role": m.role, "text": m.text[:240]}
                   for c in p.conversations[:3] for m in c.messages[:2]],
    }


# ── backfill into one daemon's chat history ─────────────────────────────────

def _conv_id(import_id: str, n: int) -> str:
    return f"imp-{import_id}-{n:05d}"


def preview_backfill(daemon_id: str, conversations: List[Conversation]) -> Dict[str, Any]:
    """What backfill would write, for that daemon. Writes nothing."""
    kept = [c for c in conversations if c.messages]
    return {"daemon_id": daemon_id, "conversations": len(kept),
            "messages": sum(len(c.messages) for c in kept),
            "skipped_empty": len(conversations) - len(kept), "written": False}


def backfill(daemon_id: str, conversations: List[Conversation], *, reviewed: bool,
             import_id: Optional[str] = None, user_id: Optional[str] = None) -> Dict[str, Any]:
    """Write conversations into `daemon_id`'s chat history. reviewed=True is the person's yes.

    Every conversation id is imp-<import_id>-NNNNN, so undo_backfill(daemon_id, import_id)
    removes exactly these rows. Messages keep their source time; one without a time gets
    the conversation's. Nothing else (memories, embeddings, self-model) is touched.
    """
    if not reviewed:
        raise PermissionError("backfill needs reviewed=True: the person saw preview_backfill and said yes")
    if not daemon_id:
        raise ValueError("backfill needs the daemon's id, given explicitly")
    import_id = import_id or uuid.uuid4().hex[:16]
    if not IMPORT_ID_RE.match(import_id):
        raise ValueError("import_id must be 8-32 lowercase letters or digits")
    from database import get_db
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    written = msgs_written = 0
    with get_db() as conn:
        if not conn.execute("SELECT 1 FROM daemons WHERE id = ?", (daemon_id,)).fetchone():
            raise ValueError(f"no daemon with id {daemon_id}")
        if conn.execute("SELECT 1 FROM conversations WHERE id LIKE ? LIMIT 1",
                        (f"imp-{import_id}-%",)).fetchone():
            raise ValueError(f"import {import_id} is already in; undo it first")
        n = 0
        for c in conversations:
            if not c.messages:
                continue
            n += 1
            cid = _conv_id(import_id, n)
            created = c.created_at or now
            updated = c.updated_at or created
            src = c.source + (f" ({c.character})" if c.character else "")
            conn.execute(
                "INSERT INTO conversations (id, daemon_id, user_id, title, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (cid, daemon_id, user_id, f"{c.title} [imported from {src}]", created, updated))
            for m in c.messages:
                conn.execute(
                    "INSERT INTO messages (conversation_id, role, content, timestamp, provider, user_id) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (cid, m.role, m.text, m.at or created, f"import:{c.source}",
                     user_id if m.role == "user" else None))
                msgs_written += 1
            written += 1
        conn.commit()
    return {"import_id": import_id, "daemon_id": daemon_id, "conversations": written,
            "messages": msgs_written, "written": True}


def undo_backfill(daemon_id: str, import_id: str) -> Dict[str, Any]:
    """Remove one import from that daemon's chat history, and nothing else."""
    if not IMPORT_ID_RE.match(import_id or ""):
        raise ValueError("import_id must be 8-32 lowercase letters or digits")
    from database import get_db
    pattern = f"imp-{import_id}-%"
    with get_db() as conn:
        ids = [r[0] for r in conn.execute(
            "SELECT id FROM conversations WHERE daemon_id = ? AND id LIKE ?", (daemon_id, pattern))]
        n_msgs = 0
        for cid in ids:
            n_msgs += conn.execute("DELETE FROM messages WHERE conversation_id = ?", (cid,)).rowcount
            conn.execute("DELETE FROM conversations WHERE id = ?", (cid,))
        conn.commit()
    return {"import_id": import_id, "daemon_id": daemon_id,
            "conversations_removed": len(ids), "messages_removed": n_msgs}


# ── backfill into one daemon's memory ───────────────────────────────────────

def exchanges(conversation: Conversation) -> List[Tuple[str, str, Optional[str]]]:
    """(person's message, the AI's reply, time) pairs, the unit memory stores.
    Consecutive messages from one side are joined; a reply with no message before it
    (an opening greeting) is kept with an empty person's side, and a last message
    with no reply with an empty reply."""
    out: List[Tuple[str, str, Optional[str]]] = []
    said: List[str] = []
    at: Optional[str] = None
    reply: List[str] = []
    for m in conversation.messages:
        if m.role == "system":
            continue
        if m.role == "user":
            if reply:
                out.append(("\n".join(said), "\n".join(reply), at))
                said, reply, at = [], [], None
            said.append(m.text)
            at = at or m.at
        else:
            reply.append(m.text)
            at = at or m.at
    if reply or said:  # a last message with no reply is still the person's words
        out.append(("\n".join(said), "\n".join(reply), at))
    return out


def backfill_memory(memory: Any, conversations: List[Conversation], *, reviewed: bool,
                    import_id: str, ai_name: str = "Assistant") -> Dict[str, Any]:
    """Add each exchange to `memory`'s collection (a CassMemory, the daemon's own: pass the
    one daemon_factory built for it). reviewed=True is the person's yes.

    Stored like a conversation memory, with the source time, type "conversation",
    source "import" and the import id; no gist, so no LLM is called (the embedding is
    Chroma's local one). undo_backfill_memory(memory, import_id) removes exactly these.
    Use the same import_id as backfill() so one id undoes both.
    """
    if not reviewed:
        raise PermissionError("backfill_memory needs reviewed=True: the person saw the preview and said yes")
    if not IMPORT_ID_RE.match(import_id or ""):
        raise ValueError("import_id must be 8-32 lowercase letters or digits")
    if memory.collection.get(where={"import_id": import_id}, limit=1).get("ids"):
        raise ValueError(f"import {import_id} is already in this memory; undo it first")
    docs, metas, ids = [], [], []
    n = 0
    for c in conversations:
        if not c.messages:
            continue
        n += 1
        for k, (said, reply, at) in enumerate(exchanges(c)):
            lines = ([f"User: {said}"] if said else []) + ([f"{ai_name}: {reply}"] if reply else [])
            docs.append("\n".join(lines))
            metas.append({"timestamp": at or c.created_at or "", "type": "conversation",
                          "source": "import", "import_source": c.source, "import_id": import_id,
                          "conversation_id": _conv_id(import_id, n), "user_message": said[:500],
                          "has_gestures": False})
            ids.append(f"imp-{import_id}-{n:05d}-{k:05d}")
    for i in range(0, len(ids), 500):
        memory.collection.add(documents=docs[i:i + 500], metadatas=metas[i:i + 500], ids=ids[i:i + 500])
    return {"import_id": import_id, "exchanges": len(ids), "written": True}


def undo_backfill_memory(memory: Any, import_id: str) -> Dict[str, Any]:
    """Remove one import's exchanges from that memory, and nothing else."""
    if not IMPORT_ID_RE.match(import_id or ""):
        raise ValueError("import_id must be 8-32 lowercase letters or digits")
    ids = memory.collection.get(where={"import_id": import_id}).get("ids") or []
    if ids:
        memory.collection.delete(ids=ids)
    return {"import_id": import_id, "exchanges_removed": len(ids)}
