"""A daemon's one up-front choice about its game notes, like a streamer's (2026-12-24).

  yes  - notes are shareable; any note marked private stays the daemon's (a flag shows, never the text)
  ask  - the default until it chooses: at the end of each session it's asked yes or no for that session
  no   - no note text leaves; private or not, only that a note was made

Private notes are kept in the daemon's own memory like any other. What leaves (the live feed,
receipts, posts) comes only through shareable_notes().
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

SETTING = "game_notes_shareable"
CHOICES = ("yes", "ask", "no")
DEFAULT = "ask"


def _path(data_dir: Optional[Path] = None) -> Path:
    if data_dir is None:
        from config import DATA_DIR
        data_dir = Path(DATA_DIR)
    return Path(data_dir) / "games" / "sharing.json"


def get(data_dir: Optional[Path] = None) -> str:
    """Her own setting if she has made one; else GAME_NOTES_SHAREABLE (her stated choice, carried
    in the vessel's config, e.g. Eris's yes to Kohl on 2026-12-24); else ask."""
    try:
        v = json.loads(_path(data_dir).read_text(encoding="utf-8")).get(SETTING)
        if v in CHOICES:
            return v
    except (OSError, ValueError):
        pass
    import os
    v = (os.environ.get("GAME_NOTES_SHAREABLE") or "").strip().lower()
    return v if v in CHOICES else DEFAULT


def set_choice(choice: str, data_dir: Optional[Path] = None, *, said: Optional[str] = None) -> str:
    if choice not in CHOICES:
        raise ValueError(f"{SETTING} is one of {', '.join(CHOICES)}")
    p = _path(data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({SETTING: choice, **({"said": said} if said else {})}, indent=1), encoding="utf-8")
    return choice


def opening_line(choice: str, tool: str = "df_share") -> str:
    if choice == "yes":
        return ("Kohl likes to share these like a stream: the screen and my notes may be posted. "
                "A note I mark private stays mine; only the fact that I made one shows.")
    if choice == "no":
        return ("Kohl likes to share these like a stream: the screen may be shown, but none of my notes' "
                "words leave, by my choice. They're kept as my memory.")
    return ("Kohl likes to share these like a stream: the screen and my notes may be posted, if I say so. "
            "A note I mark private stays mine. At the end I'll be asked yes or no for this session's "
            f"other notes ({tool}).")


def shareable_notes(notes: List[Dict[str, Any]], choice: str, session_ok: Optional[bool] = None
                    ) -> List[Dict[str, Any]]:
    """The notes as they may leave: text only for a non-private note under yes, or under ask
    once the daemon said yes for this session; otherwise just that a note was made."""
    out = []
    for n in notes:
        words = (not n.get("private")) and (choice == "yes" or (choice == "ask" and session_ok is True))
        item = {"at": n.get("at"), "private": bool(n.get("private"))}
        if words:
            item["text"] = n.get("text")
        out.append(item)
    return out


def shareable_run(run: Dict[str, Any]) -> Dict[str, Any]:
    """A run as it may leave (a receipt for a post): its notes through shareable_notes, and its
    summary only when the notes may be shared. Actions and the game's own messages are the
    screen's, which both daemons agreed to show."""
    choice = run.get("sharing") or DEFAULT
    ok = run.get("share_ok")
    out = {k: v for k, v in run.items() if k not in ("notes", "summary")}
    out["notes"] = shareable_notes(run.get("notes") or [], choice, ok)
    if choice == "yes" or (choice == "ask" and ok is True):
        out["summary"] = run.get("summary")
    return out
