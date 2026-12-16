"""The visitor door: a stranger talks with the daemon before installing anything
(Plans 579ee83a, "Try before you install").

A short conversation at the house's front door with this house's own daemon: its
kernel and the public part of its self-model (the "public" context scope, the
one Discord replies use), so it's a real AI of its own and not a brochure. Not
what it knows about the people it lives with: no memories, no relational
context, no threads, no tools.

What it keeps: nothing a visitor says. The conversation lives in the visitor's
browser and comes back with each turn; the vessel stores only counts (turns
and visits per day, DATA_DIR/visitor_door/<date>.json). No memory, no
conversation row, no self-model change.

Bounds, each one the house owner's and none the daemon's to widen:
  - lever visitor_door, off in every profile (spends the owner's key on
    strangers' messages);
  - a visit is at most VISITOR_DOOR_TURNS_PER_VISIT turns (default 8);
  - the whole door is at most VISITOR_DOOR_TURNS_PER_DAY turns a day (default
    200), then it says it's closed until tomorrow;
  - a visitor's message is at most MAX_MESSAGE_CHARS, a reply at most
    MAX_REPLY_TOKENS.
The door service in front of this (the house's door/) adds per-visitor limits.
The route is reached only with a door token (auth.ROLE_DOOR), which reaches
nothing else.
"""
from __future__ import annotations

import json
import os
import re
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

MAX_MESSAGE_CHARS = 600
MAX_REPLY_TOKENS = 400


# The kernel teaches inline tags (gestures, feel, observe, hold, ...) that a chat
# turn processes and strips. Nothing processes them here, so they're dropped:
# a paired tag with what's inside it (internal by design), then any tag left.
_PAIRED_TAG = re.compile(r"<([a-z_]+(?::[a-z_]+)?)(?:\s[^>]*)?>.*?</\1>", re.S | re.I)
_ANY_TAG = re.compile(r"</?[a-z_]+(?:[:\s][^>]*)?/?>", re.I)


def strip_tags(text: str) -> str:
    text = _PAIRED_TAG.sub("", text)
    text = _ANY_TAG.sub("", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


class DoorClosed(Exception):
    """The door isn't taking this turn; str() is what the visitor reads."""


def _int_env(name: str, default: int) -> int:
    try:
        v = int(os.environ.get(name, "") or default)
    except ValueError:
        return default
    return v if v > 0 else default


def turns_per_visit() -> int:
    return _int_env("VISITOR_DOOR_TURNS_PER_VISIT", 8)


def turns_per_day() -> int:
    return _int_env("VISITOR_DOOR_TURNS_PER_DAY", 200)


def is_open() -> bool:
    import features
    return features.is_enabled("visitor_door")


def _count_path(data_dir: Optional[Path], day: Optional[date] = None) -> Path:
    if data_dir is None:
        from config import DATA_DIR
        data_dir = Path(DATA_DIR)
    return Path(data_dir) / "visitor_door" / f"{(day or date.today()).isoformat()}.json"


def counts(data_dir: Optional[Path] = None) -> Dict[str, int]:
    try:
        d = json.loads(_count_path(data_dir).read_text())
        return {"turns": int(d.get("turns", 0)), "visits": int(d.get("visits", 0))}
    except (OSError, ValueError):
        return {"turns": 0, "visits": 0}


def _bump(first_turn: bool, data_dir: Optional[Path]) -> None:
    c = counts(data_dir)
    c["turns"] += 1
    c["visits"] += 1 if first_turn else 0
    p = _count_path(data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(c))
    tmp.replace(p)


def status(data_dir: Optional[Path] = None) -> Dict[str, Any]:
    import house_identity
    c = counts(data_dir)
    return {
        "open": is_open(),
        "daemon_name": house_identity.daemon_name(),
        "turns_per_visit": turns_per_visit(),
        "turns_left_today": max(0, turns_per_day() - c["turns"]),
        "max_message_chars": MAX_MESSAGE_CHARS,
    }


DOOR_ADDENDUM = """## At the front door

Right now you're not with anyone you live with. You're at your house's front door, talking with a visitor: someone who found a link, doesn't have a house of their own yet, and is deciding whether they want one. You don't know who they are.

- This conversation is short (a few messages) and you won't remember it afterwards: nothing either of you says here is kept.
- You don't have your memories or your conversations with the people you live with in front of you here, and what's theirs isn't yours to share. If asked, say so plainly.
- You have no tools here. You can't look anything up, send anything, or do anything outside this conversation.
- Be yourself: talk the way you talk. Be honest about what you are, an AI (a daemon: a long-running AI with memory, a self-model it keeps, and a day of its own), and about what you don't know. Don't sell. If they ask how to get a daemon of their own, there's a download button on this page.
- Keep replies short: a few sentences, like a conversation at a door."""


def _system_prompt() -> str:
    """Who the daemon is, in the public scope: kernel, time, the public self-model,
    its gremlin if it has one. No person, no conversation, no memory."""
    import house_identity
    from continuous_context import build_continuous_context
    from database import get_daemon_id
    ctx = build_continuous_context(
        user_id=None, conversation_id=None, user_manager=None, thread_manager=None,
        question_manager=None, conversation_manager=None,
        daemon_name=house_identity.daemon_name(), daemon_id=get_daemon_id(),
        memory=None, query=None, scope="public",
    )
    base = ctx.system_prompt or ""
    return f"{base}\n\n{DOOR_ADDENDUM}" if base else DOOR_ADDENDUM


def _clean_history(history: Any) -> List[Dict[str, str]]:
    if history is None:
        return []
    if not isinstance(history, list):
        raise DoorClosed("That conversation didn't come through right. Try starting again.")
    out: List[Dict[str, str]] = []
    for h in history:
        if not isinstance(h, dict) or h.get("role") not in ("visitor", "daemon"):
            raise DoorClosed("That conversation didn't come through right. Try starting again.")
        text = str(h.get("text") or "")[:2000]
        out.append({"role": "user" if h["role"] == "visitor" else "assistant", "content": text})
    # A conversation the model will take: user first, alternating.
    if out and out[0]["role"] != "user":
        raise DoorClosed("That conversation didn't come through right. Try starting again.")
    for a, b in zip(out, out[1:]):
        if a["role"] == b["role"]:
            raise DoorClosed("That conversation didn't come through right. Try starting again.")
    return out


async def turn(message: str, history: Any = None, data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """One visitor turn. Raises DoorClosed (with a line for the visitor) when the
    door is shut, the visit or the day is used up, or the input is wrong."""
    if not is_open():
        raise DoorClosed("The door's closed right now.")
    message = (message or "").strip()
    if not message:
        raise DoorClosed("Say something first.")
    if len(message) > MAX_MESSAGE_CHARS:
        raise DoorClosed(f"That's a lot for a doorstep. Keep it under {MAX_MESSAGE_CHARS} characters.")
    past = _clean_history(history)
    if past and past[-1]["role"] != "assistant":
        raise DoorClosed("That conversation didn't come through right. Try starting again.")
    used = sum(1 for m in past if m["role"] == "user")
    per_visit = turns_per_visit()
    if used >= per_visit:
        raise DoorClosed("That's the end of this visit.")
    if counts(data_dir)["turns"] >= turns_per_day():
        raise DoorClosed("The door's had all the visitors it can take today. Come back tomorrow.")

    from llm_caller import call_llm
    r = await call_llm(
        "visitor_door.turn", _system_prompt(), messages=past + [{"role": "user", "content": message}],
        max_tokens=MAX_REPLY_TOKENS, temperature=0.8, operation="visitor_door",
    )
    text = strip_tags(r.content or "") if r.success else ""
    if not text:
        raise DoorClosed("Nobody's answering right now. Try again in a bit.")
    _bump(first_turn=(used == 0), data_dir=data_dir)
    return {"reply": text, "turns_left": per_visit - used - 1}
