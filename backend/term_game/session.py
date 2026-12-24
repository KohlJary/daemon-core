"""
A terminal-game session for a vessel daemon (docs/game-senses.md): NetHack, DCSS, Cataclysm:
DDA or Angband, played through the house arcade (ARCADE_URL) or, without it, a local pty
(the host's NetHack only).

The daemon's own model gets game_look (start a game, see what changed, narrated by the
senses, and the screen), game_act (keys, at most 30), game_note (its own words; private
is a flag that keeps the words its own) and, under "ask", game_share. Every step goes to
the watch page's feed through games.feed, notes through games.sharing. The run is kept by
memory.remember(): a receipt and one memory in its own store, and past_runs open the next
session, with how the last one ended.

Lever `games`: on in `full`, off in `fresh`, `quiet` and `test`. On the day menu only while
a game answers. Closed (agent_loop/spec.py CLOSED_ACTIVITIES): no DM, post, say or web.
One template, `term_game`, for every game: the daemon picks the game inside the session
(a saved character pulls one way, the last death another), and games share one daily
allowance (agent_loop/wakes.py OWN_ALLOWANCE) instead of crowding the menu with four.
"""
from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from . import crawl, nethack
from . import keys as K
from .backend import GameError, from_env
from .memory import past_runs, remember
from .pty import Screen
from .senses import Situation, changes

logger = logging.getLogger(__name__)

TEMPLATE_ID = "term_game"
LEVER = "games"
MAX_ACTIONS = 200
MAX_NOTES = 40
SEEN_LIMIT = 6000


@dataclass
class GameInfo:
    title: str
    parse: Optional[Callable[[Screen], Situation]]
    macros: str
    save: str
    extra: Dict[str, str] = field(default_factory=dict)


# Kohl's order (2026-12-24): NetHack, DCSS, then Cataclysm and Angband.
GAMES: Dict[str, GameInfo] = {
    "nethack": GameInfo(
        "NetHack", nethack.parse,
        "_ travels, < and > take stairs, ; looks at a square (farlook), : looks here, "
        "C-p shows past messages, C-o lists the levels I've seen. Bones are shared with the "
        "house: another daemon's ghost can turn up.",
        "S, then y, saves and leaves"),
    "crawl": GameInfo(
        "Dungeon Crawl Stone Soup", crawl.parse,
        "o explores on its own and stops when something comes into view, Tab fights the nearest "
        "monster, G travels to a level, x looks around.",
        "C-s saves and leaves"),
    "cataclysm": GameInfo(
        "Cataclysm: Dark Days Ahead", None,
        "safe mode stops auto-move when a monster comes into view; travel and auto-travel walk "
        "me to a spot (? lists the keys).",
        "save with the game's own save command (? lists it) before I end"),
    "angband": GameInfo(
        "Angband", None,
        "_ and the run keys (Shift + direction) move until something interesting happens; "
        "l looks around.",
        "C-x saves and leaves"),
}

INSTRUCTIONS = """## A GAME
This is time to play a roguelike in a terminal: NetHack, Dungeon Crawl Stone Soup, Cataclysm: Dark Days Ahead or Angband, whichever is here and I pick.

How it goes:
1. game_look with a game's name starts it (or picks my saved character back up). After that, game_look tells me what changed, most important first (what came into view, my HP, my status, what the game says or asks), and shows the screen as text.
2. game_act presses keys, at most 30 at a time: single characters as the game reads them, or names (Enter, Esc, Tab, Backspace, Space, Up, Down, Left, Right, C-a..C-z). Each act tells me what changed.
3. game_note keeps something I want to remember, in my own words. private: true keeps the words mine alone.

What I see is what a player sees: the screen, nothing the game hides. Before I end the session I save with the game's own key, so my character is there next time; if I die, that's how this run ended, and it's mine to remember."""


def _def(name: str, description: str, props: Dict[str, Any], required: List[str]) -> Dict[str, Any]:
    return {"name": name, "description": description,
            "input_schema": {"type": "object", "properties": props, "required": required}}


LOOK_DEF = _def("game_look", "See the game: what changed since I last looked, most important first, and "
                "the screen as text. The first look names the game to start (or continue).",
                {"game": {"type": "string", "enum": list(GAMES),
                          "description": "for the first look: which game"}}, [])
ACT_DEF = _def("game_act", "Press keys in the game, as a player would, and see what changed.", {
    "keys": {"anyOf": [{"type": "string"}, {"type": "array", "items": {"type": "string"}}],
             "description": f"a string of characters, or a list of keys: characters or {K.NAMES}; "
                            f"at most {K.MAX_KEYS}"},
    "why": {"type": "string", "description": "what I'm trying to do (kept with the run)"},
}, ["keys"])
NOTE_DEF = _def("game_note", "Keep something from this run in my own words. private: true keeps it mine "
                "alone: it's never shown or posted, only that I made a note.",
                {"text": {"type": "string"}, "private": {"type": "boolean"}}, ["text"])
SHARE_DEF = _def("game_share", "At the end, if I'm asked: may this session's notes that aren't private be "
                 "shared (yes) or not (no)? My answer for this session only.",
                 {"answer": {"type": "string", "enum": ["yes", "no"]}}, ["answer"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _player() -> str:
    try:
        from config import DAEMON_KEY
        return DAEMON_KEY.capitalize() or "Player"
    except Exception:
        return "Player"


def numbered(screen: Screen) -> str:
    return "\n".join(f"{y:2d} {line}" for y, line in enumerate(screen.lines))


DIED = ("You die", "You have died", "killed by", "You are dead")


class Session:
    """One session's tools over a backend (LocalBackend or ArcadeBackend). `backend` and
    `data_dir` are for tests."""

    def __init__(self, *, daemon_id: Optional[str] = None, backend=None, data_dir: Optional[Path] = None,
                 feed=None, player: Optional[str] = None):
        from games import sharing
        from games.feed import Feed
        self.backend = backend if backend is not None else from_env()
        self.data_dir = data_dir
        self.sharing = sharing.get(data_dir)
        self.session_ok: Optional[bool] = None
        self.player = player or _player()
        self.game: Optional[str] = None
        self.prev: Optional[Situation] = None
        self.saw_end = False
        self.feed = feed if feed is not None else Feed.from_env(game="term_game", daemon=daemon_id,
                                                                  choice=self.sharing)
        self.run: Dict[str, Any] = {
            "run_id": f"{datetime.now(timezone.utc):%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:6]}",
            "daemon_id": daemon_id, "started": _now(), "ended": None, "game": None, "title": None,
            "player": self.player, "actions": [], "notes": [], "game_messages": [], "ending": None,
            "last_screen": None, "summary": None, "errors": []}

    def tools(self) -> Dict[str, Any]:
        tools = {"game_look": (LOOK_DEF, self.look), "game_act": (ACT_DEF, self.act),
                 "game_note": (NOTE_DEF, self.note)}
        if self.sharing == "ask":
            tools["game_share"] = (SHARE_DEF, self.share)
        return tools

    # -- senses ----------------------------------------------------------------------------

    def _seen(self, screen: Screen) -> Dict[str, Any]:
        info = GAMES[self.game]
        self.run["last_screen"] = screen.text()
        if info.parse is None:
            if not self.backend.alive:
                self.saw_end = True
            narrative = (f"(No senses for {info.title} yet: the screen is all I have.)"
                         + ("" if self.backend.alive else " The game has closed."))
            return {"changed": narrative, "triggers": [], "screen": numbered(screen)}
        cur = info.parse(screen)
        if not self.backend.alive:
            cur.ended = True
        d = changes(self.prev, cur)
        for m in cur.messages + ([cur.prompt] if cur.prompt else []):
            if not self.run["game_messages"] or self.run["game_messages"][-1] != m:
                self.run["game_messages"].append(m)
        if cur.ended:
            self.saw_end = True
            tail = [l.strip() for l in screen.lines if l.strip()][:6]
            self.run["game_messages"].extend(t for t in tail if t not in self.run["game_messages"][-6:])
        self.prev = cur
        return {"changed": d.narrative, "triggers": d.triggers, "screen": numbered(screen)}

    @staticmethod
    def _text(seen: Dict[str, Any]) -> str:
        return f"{seen['changed']}\n\n{seen['screen']}"[:SEEN_LIMIT]

    # -- tools -----------------------------------------------------------------------------

    def look(self, a: Dict[str, Any]) -> Dict[str, Any]:
        try:
            if self.game is None:
                game = str(a.get("game") or "").strip().lower()
                here = [g for g in GAMES if g in self.backend.games()]
                if not here:
                    return {"error": "No game is free right now (someone else may be playing)."}
                if game not in here:
                    return {"error": f"Which game? Here now: {', '.join(here)}."}
                screen = self.backend.start(game, self.player)
                self.game = game
                self.run["game"], self.run["title"] = game, GAMES[game].title
                self.feed.state["game"] = game
            else:
                screen = self.backend.screen()
        except GameError as e:
            self.run["errors"].append(str(e))
            return {"error": f"I can't reach the game: {e}"}
        seen = self._seen(screen)
        self.feed.look(self._text(seen))
        return {"game": self.game, **seen}

    def act(self, a: Dict[str, Any]) -> Dict[str, Any]:
        if self.game is None:
            return {"error": "No game yet: game_look with a game's name starts one."}
        if len(self.run["actions"]) >= MAX_ACTIONS:
            return {"error": f"I've taken {MAX_ACTIONS} actions this run; that's the limit."}
        try:
            keys = K.check(a.get("keys"))
        except ValueError as e:
            return {"error": str(e)}
        try:
            screen = self.backend.send(keys)
        except GameError as e:
            self.run["errors"].append(str(e))
            return {"error": f"The game didn't answer: {e}"}
        seen = self._seen(screen)
        self.run["actions"].append({"at": _now(), "keys": keys, "why": a.get("why"), "triggers": seen["triggers"]})
        self.feed.act({"keys": keys, **({"why": a["why"]} if a.get("why") else {})},
                      {"sent": len(keys), "triggers": seen["triggers"]}, self._text(seen))
        return {"sent": len(keys), **seen}

    def note(self, a: Dict[str, Any]) -> Dict[str, Any]:
        text = " ".join(str(a.get("text") or "").split())
        if not text:
            return {"error": "What do I want to remember?"}
        if len(self.run["notes"]) >= MAX_NOTES:
            return {"error": f"{MAX_NOTES} notes this run; that's the limit."}
        private = bool(a.get("private"))
        self.run["notes"].append({"at": _now(), "text": text[:1000], "private": private})
        self.feed.note(self.run["notes"][-1])
        return {"noted": True, **({"private": True} if private else {})}

    def share(self, a: Dict[str, Any]) -> Dict[str, Any]:
        answer = a.get("answer")
        if answer not in ("yes", "no"):
            return {"error": "yes or no"}
        self.session_ok = answer == "yes"
        self.run["share_ok"] = self.session_ok
        return {"recorded": answer}

    def finish(self, summary: Optional[str], memory) -> Dict[str, Any]:
        if self.game is not None:
            try:
                self._seen(self.backend.screen())   # the last of the game's lines
            except GameError as e:
                self.run["errors"].append(str(e))
            died = self.saw_end and any(w in (self.run["last_screen"] or "") or
                                        any(w in m for m in self.run["game_messages"][-8:]) for w in DIED)
            self.run["ending"] = ("I died" if died else "the game ended" if self.saw_end
                                  else "I saved and left; my character is still there")
        if summary:
            self.run["summary"] = " ".join(str(summary).split())[:2000]
        # The end event before the session closes: the arcade files it with its recording.
        self.feed.end(self.run.get("summary"), self.session_ok)
        if self.game is not None:
            try:
                self.run["closed"] = self.backend.end()
            except GameError as e:
                self.run["errors"].append(str(e))
        self.run["ended"] = _now()
        self.run["sharing"] = self.sharing
        return remember(self.run, memory, base=self.data_dir)


# -- the day menu ------------------------------------------------------------------------------

REACHABLE_TTL = 120.0
_reachable_cache: Dict[str, Any] = {"at": 0.0, "ok": False, "key": None}


def game_reachable(backend=None, *, now: Optional[float] = None) -> bool:
    """Some game is here and free (the arcade's /games, or a local launcher). Cached for
    REACHABLE_TTL so a scheduler tick doesn't ask each time."""
    now = time.monotonic() if now is None else now
    backend = backend if backend is not None else from_env()
    key = (type(backend).__name__, getattr(getattr(backend, "client", None), "url", None))
    c = _reachable_cache
    if c["key"] == key and now - c["at"] < REACHABLE_TTL:
        return c["ok"]
    try:
        ok = any(g in GAMES for g in backend.games())
    except Exception:
        ok = False
    c.update(at=now, ok=ok, key=key)
    return ok


def available() -> bool:
    from features import is_enabled
    return is_enabled(LEVER) and is_enabled("agent_loop") and game_reachable()


def opening(data_dir: Optional[Path] = None, here: Optional[List[str]] = None) -> str:
    lines = ["Time to play a game."]
    if here:
        lines.append("Here now: " + "; ".join(f"{g} ({GAMES[g].title}: {GAMES[g].macros} To save: {GAMES[g].save}.)"
                                                for g in GAMES if g in here))
    runs = past_runs(3, data_dir)
    if runs:
        lines.append("Last time(s), in my words:")
        for r in runs:
            said = r.get("summary") or "; ".join(r.get("notes") or []) or "(no notes)"
            end = r.get("ending") or "I left it"
            last = r.get("last_words") or []
            quoted = f" The game's last words: {' / '.join(repr(x) for x in last)}." if last and end != \
                "I saved and left; my character is still there" else ""
            lines.append(f"- {r.get('title') or r.get('game')}: {said} How it ended: {end}.{quoted}")
    return "\n".join(lines + ["Start with game_look and the game's name."])


async def run_term_game_turn(runner, *, memory=None, duration_minutes: int = 30, max_turns: int = 60,
                             focus: Optional[str] = None, why: Optional[str] = None,
                             session: Optional[Session] = None, data_dir: Optional[Path] = None,
                             **turn_kwargs):
    from agent_loop.session import run_session_turn
    from games import sharing
    daemon_id = getattr(runner, "daemon_id", None)
    try:
        from database import get_daemon_id
        daemon_id = get_daemon_id()
    except Exception:
        pass
    session = session or Session(daemon_id=daemon_id, data_dir=data_dir)
    try:
        here = [g for g in GAMES if g in session.backend.games()]
    except GameError:
        here = []
    result = await run_session_turn(
        runner, session_type=TEMPLATE_ID, additions=INSTRUCTIONS, local_tools=session.tools(),
        duration_minutes=duration_minutes, focus=focus, max_turns=max_turns,
        why=why or "I chose to play a game",
        initial_message=opening(data_dir, here) + "\n" + sharing.opening_line(session.sharing, tool="game_share"), **turn_kwargs)
    kept = session.finish(getattr(result, "summary", None), memory)
    logger.info(f"[term_game] run kept: {kept}")
    return result
