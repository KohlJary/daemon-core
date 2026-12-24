"""A live feed of a game session's steps for Kohl's local watch page (GAME_FEED_PATH).

Each decision point: what the daemon was shown, each look and act (with its keys and why),
each note through sharing.shareable_notes (a private note is a flag, never the text). Off
when GAME_FEED_PATH is unset. Local only: nothing here posts anywhere.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import sharing

MAX_EVENTS = 400
MAX_SEEN = 3000


class Feed:
    def __init__(self, path: Optional[Path], *, game: str, daemon: Optional[str], choice: str):
        self.path = Path(path) if path else None
        self.choice = choice
        self.state: Dict[str, Any] = {"game": game, "daemon": daemon, "sharing": choice,
                                      "started": _now(), "ended": None, "events": []}
        self._write()

    @classmethod
    def from_env(cls, **kw) -> "Feed":
        return cls(os.environ.get("GAME_FEED_PATH") or None, **kw)

    def look(self, seen: str) -> None:
        self._add("look", seen=str(seen)[:MAX_SEEN])

    def act(self, action: Dict[str, Any], result: Any, seen: str) -> None:
        keep = {k: action[k] for k in ("action", "keys", "x", "y", "label", "target", "turns", "why") if k in action}
        self._add("act", action=keep, result=_short(result), seen=str(seen)[:MAX_SEEN])

    def note(self, note: Dict[str, Any], session_ok: Optional[bool] = None) -> None:
        shown = sharing.shareable_notes([note], self.choice, session_ok)[0]
        # Live on the local page: under "ask" the words show only to Kohl's page, never posted
        # before the daemon's end-of-session yes; private and "no" never show words.
        if self.choice == "ask" and not note.get("private"):
            shown = {**shown, "text": note.get("text"), "pending_yes": True}
        self._add("note", **shown)

    def end(self, summary: Optional[str], session_ok: Optional[bool]) -> None:
        self.state["ended"] = _now()
        self.state["session_ok"] = session_ok
        self._add("end", summary=summary if self.choice != "no" else None)

    def _add(self, kind: str, **data) -> None:
        events: List[Dict[str, Any]] = self.state["events"]
        events.append({"at": _now(), "kind": kind, **data})
        del events[:-MAX_EVENTS]
        self._write()

    def _write(self) -> None:
        if not self.path:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.state, indent=1, default=str), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass  # the watch page is a nicety; the session never fails for it


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _short(result: Any) -> Any:
    s = json.dumps(result, default=str)
    return result if len(s) <= 1500 else s[:1500] + "..."
