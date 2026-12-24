"""A live feed of a game session's steps: Kohl's local watch page (GAME_FEED_PATH) and the
house arcade's recording of the session (ARCADE_URL).

Each decision point: what the daemon was shown, each look and act (with its keys and why),
each note through sharing.shareable_notes (a private note is a flag, never the text), and
the end with its summary and share_ok. The local file is off when GAME_FEED_PATH is unset.
With ARCADE_URL set, each event also goes to the arcade (POST /feed, games/arcade.py's
client), which keeps it with the session's video or frames; the arcade's readers apply the
sharing choice that rides along. A failed post is logged once and never stops the game.
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import sharing

logger = logging.getLogger(__name__)

MAX_EVENTS = 400
POST_TIMEOUT = 5.0
MAX_SEEN = 3000


class Feed:
    def __init__(self, path: Optional[Path], *, game: str, daemon: Optional[str], choice: str,
                 arcade: Any = None):
        self.path = Path(path) if path else None
        self.choice = choice
        self.arcade = arcade          # an ArcadeClient, or None: nothing is posted
        self._post_failed = False
        self.state: Dict[str, Any] = {"game": game, "daemon": daemon, "sharing": choice,
                                      "started": _now(), "ended": None, "events": []}
        self._write()

    @classmethod
    def from_env(cls, **kw) -> "Feed":
        if "arcade" not in kw:
            from .arcade import ArcadeClient
            kw["arcade"] = ArcadeClient.from_env()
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
        self._add("end", summary=summary if self.choice != "no" else None, share_ok=session_ok)

    def _add(self, kind: str, **data) -> None:
        events: List[Dict[str, Any]] = self.state["events"]
        event = {"at": _now(), "kind": kind, **data}
        events.append(event)
        del events[:-MAX_EVENTS]
        self._write()
        self._post(event)

    def _post(self, event: Dict[str, Any]) -> None:
        """The event to the arcade's recording of this session: as written here, plus which
        game (so the arcade picks the session) and the sharing choice (for its readers)."""
        if self.arcade is None:
            return
        from .arcade import ArcadeError
        try:
            self.arcade.call("POST", "/feed", {**event, "game": self.state["game"], "sharing": self.choice},
                             timeout=POST_TIMEOUT)
        except ArcadeError as e:
            if not self._post_failed:
                logger.warning("game feed: the arcade didn't take an event (%s); the game goes on", e)
            self._post_failed = True
            if not e.status:
                self.arcade = None    # not answering: stop waiting on it for the rest of the session
        except Exception as e:   # never stop the game for its feed
            if not self._post_failed:
                logger.warning("game feed: posting to the arcade failed (%s); the game goes on", e)
            self._post_failed = True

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
