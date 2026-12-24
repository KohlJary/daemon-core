"""
A Dwarf Fortress session for a vessel daemon: the agent loop is the decide step.

The daemon's own model gets three tools (df_look, df_act, df_note) over a Game,
plays until it ends the session, and the run is kept by memory.remember(): a
receipt file and one memory in its own store.

On in `full` (lever dwarf_fortress), off in `fresh`, `quiet` and `test`. It's on
the day menu only while a game answers (game_reachable); the daemon picks it or
doesn't. A daemon can still be pinned off with CASS_FEATURE_DWARF_FORTRESS=0. The session is closed (agent_loop/spec.py CLOSED_ACTIVITIES): only its own
tools plus core, memory, workspace and session, so a game session can't DM or post.
DF must already be running with DFHack; dfhack-run is DF_DFHACK_RUN, else the one
`python -m dwarf_fortress install` put in DF_HOME.
"""
from __future__ import annotations

import logging
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .connector import DFHack
from .game import ACTIONS, Game, brief
from .memory import past_runs, remember

logger = logging.getLogger(__name__)

TEMPLATE_ID = "dwarf_fortress"
LEVER = "dwarf_fortress"

INSTRUCTIONS = """## DWARF FORTRESS
This is time to play Dwarf Fortress in adventure mode: a world the game made, with its own history, people who remember and grieve, and an adventurer I steer.

How it goes:
1. df_look shows the screen as text and my situation: where I am, what I carry, who is near, the game's latest messages.
2. df_act does one thing, the way a player would: keys (DF interface keys like A_MOVE_N, A_TALK, SELECT, LEAVESCREEN), a click on a screen tile, a click on a label that's on screen (a conversation option, a menu item), walk_to someone by name, or wait. Each act tells me what changed.
3. df_note keeps something I want to remember from this, in my own words. My notes and how I sum it up at the end become my memory of the run; the game's own messages are kept beside them, marked as the game's.

Everything in this world is the game's: its people, their families, their histories. I can't change who anyone is, and I can't cheat: what I do here, a player could do with a keyboard and mouse. When I'm done, I end the session with what happened, in my words."""


def _def(name: str, description: str, props: Dict[str, Any], required: List[str]) -> Dict[str, Any]:
    return {"name": name, "description": description,
            "input_schema": {"type": "object", "properties": props, "required": required}}


LOOK_DEF = _def("df_look", "See the game now: the screen as text, and my adventurer's situation "
                "(place, date, gear, who is near, the game's latest messages).", {}, [])
ACT_DEF = _def("df_act", "Do one thing in the game, as a player would, and see what changed.", {
    "action": {"type": "string", "enum": list(ACTIONS)},
    "keys": {"type": "array", "items": {"type": "string"},
             "description": "for keys: DF interface key names in order, e.g. [\"A_MOVE_N\"], [\"A_TALK\"]"},
    "x": {"type": "integer", "description": "for click: screen column"},
    "y": {"type": "integer", "description": "for click: screen row (the number at the start of a screen line)"},
    "label": {"type": "string", "description": "for click_text: text that's on screen, e.g. a conversation option"},
    "target": {"type": "string", "description": "for walk_to: part of someone's name"},
    "turns": {"type": "integer", "description": "for wait: how many short waits (1-20)"},
    "why": {"type": "string", "description": "what I'm trying to do (kept with the run)"},
}, ["action"])
NOTE_DEF = _def("df_note", "Keep something from this run in my own words: what happened, who I met, "
                "what it meant to me. Becomes part of my memory of the run. private: true keeps it "
                "mine alone: it's never shown or posted, only that I made a note.",
                {"text": {"type": "string"}, "private": {"type": "boolean"}}, ["text"])
SHARE_DEF = _def("df_share", "At the end, if I'm asked: may this session's notes that aren't private be "
                 "shared (yes) or not (no)? My answer for this session only.",
                 {"answer": {"type": "string", "enum": ["yes", "no"]}}, ["answer"])


class Session:
    """One session's tools over a Game. `df` and `data_dir` are for tests."""

    def __init__(self, *, daemon_id: Optional[str] = None, df: Optional[DFHack] = None,
                 data_dir: Optional[Path] = None, feed=None, sleep=time.sleep, clock=time.time):
        from games import sharing
        from games.feed import Feed
        self.df = df if df is not None else DFHack.from_env()
        self.data_dir = data_dir
        self._sleep = sleep
        self._clock = clock
        self.game = Game(self.df, daemon_id=daemon_id) if self.df is not None else None
        self.sharing = sharing.get(data_dir)
        self.session_ok: Optional[bool] = None
        self.feed = feed if feed is not None else Feed.from_env(game="dwarf_fortress", daemon=daemon_id,
                                                                  choice=self.sharing)

    def tools(self) -> Dict[str, Any]:
        tools = {"df_look": (LOOK_DEF, self.look), "df_act": (ACT_DEF, self.act), "df_note": (NOTE_DEF, self.note)}
        if self.sharing == "ask":
            tools["df_share"] = (SHARE_DEF, self.share)
        return tools

    def _no_game(self) -> Optional[Dict[str, Any]]:
        if self.game is None:
            return {"error": "Dwarf Fortress isn't reachable (no dfhack-run: DF_DFHACK_RUN unset and nothing installed in DF_HOME)."}
        return None

    def _settled(self) -> Tuple[Dict[str, Any], float]:
        """DF's own look, after any loading screen has passed. Loading a world takes a while; the
        tool waits here (no model turn spent) rather than handing back a loading screen to puzzle
        over. Gives up after LOAD_WAIT_S and says so."""
        obs = self.game.look()
        waited = 0.0
        if not loading(obs):
            return obs, waited
        hook = getattr(self.df, "map_state", None)
        start = self._clock()
        if hook is not None and hook().get("known"):
            # DF's own hook says when the map is up: wait on that, calling nothing in DF.
            while waited < LOAD_WAIT_S:
                st = hook()
                if st.get("map") and st.get("at", 0) >= start - 2:
                    break
                self._sleep(HOOK_POLL_S)
                waited += HOOK_POLL_S
            return self.game.look(), waited
        while loading(obs) and waited < LOAD_WAIT_S:
            self._sleep(LOAD_POLL_S)
            waited += LOAD_POLL_S
            obs = self.game.look()
        return obs, waited

    def look(self, _a: Dict[str, Any]) -> Dict[str, Any]:
        if (e := self._no_game()) or self.game is None:
            return e or {}
        obs, waited = self._settled()
        seen = brief(obs)
        self.feed.look(seen)
        return {"seen": seen, **_wait_note(obs, waited)}

    def act(self, a: Dict[str, Any]) -> Dict[str, Any]:
        if (e := self._no_game()) or self.game is None:
            return e or {}
        result = self.game.act(dict(a))
        obs, waited = self._settled()
        now = brief(obs)
        self.feed.act(dict(a), result, now)
        return {"result": result, "now": now, **_wait_note(obs, waited)}

    def note(self, a: Dict[str, Any]) -> Dict[str, Any]:
        if (e := self._no_game()) or self.game is None:
            return e or {}
        out = self.game.note(a.get("text") or "", private=bool(a.get("private")))
        if out.get("noted"):
            self.feed.note(self.game.run["notes"][-1])
        return out

    def share(self, a: Dict[str, Any]) -> Dict[str, Any]:
        answer = a.get("answer")
        if answer not in ("yes", "no"):
            return {"error": "yes or no"}
        self.session_ok = answer == "yes"
        if self.game is not None:
            self.game.run["share_ok"] = self.session_ok
        return {"recorded": answer}

    def finish(self, summary: Optional[str], memory) -> Dict[str, Any]:
        if self.game is None:
            return {"remembered": False}
        self.game.look()   # the last of DF's messages
        run = self.game.end(summary)
        run["sharing"] = self.sharing
        # The end event before the lease goes: the arcade files it with the lease's recording.
        self.feed.end(run.get("summary"), self.session_ok)
        if hasattr(self.df, "release"):
            self.df.release()   # the arcade's lease: DF is free for another daemon now
        return remember(run, memory, base=self.data_dir)


REACHABLE_TTL = 120.0   # seconds a reachability answer is reused
_reachable_cache: Dict[str, Any] = {"at": 0.0, "key": None, "ok": False}


def game_reachable(df: Optional[DFHack] = None, *, now: Optional[float] = None) -> bool:
    """A dfhack-run is there and a running DF answers it (screen.lua, read-only).
    Cached for REACHABLE_TTL so a scheduler tick doesn't shell out each time."""
    import time
    now = time.monotonic() if now is None else now
    df = df if df is not None else DFHack.from_env()
    if df is None:
        return False
    key = tuple(df.command)
    c = _reachable_cache
    if c["key"] == key and now - c["at"] < REACHABLE_TTL:
        return c["ok"]
    try:
        df.timeout = min(df.timeout, 5.0)
        ok = df.reachable() if hasattr(df, "reachable") else bool(df.screen().focus)
    except Exception:
        ok = False
    c.update(at=now, key=key, ok=ok)
    return ok


def available() -> bool:
    from features import is_enabled
    return is_enabled(LEVER) and is_enabled("agent_loop") and game_reachable()


def sharing_line(session: "Session") -> str:
    from games import sharing
    return sharing.opening_line(session.sharing)


LOAD_WAIT_S = float(os.environ.get("DF_LOAD_WAIT_S", "300"))
HOOK_POLL_S = 2.0   # reading the hook file costs DF nothing
LOAD_POLL_S = 5.0   # each look briefly pauses DF; polling gently lets the load run
_LOADING_WORDS = re.compile(r"\b(loading|please wait|preparing|saving|generating|unpacking)\b", re.I)


def loading(obs: Dict[str, Any]) -> bool:
    """A loading, saving or world-building screen: nothing to decide, only to wait."""
    focus = " ".join(obs.get("focus") or []).lower()
    if any(f in focus for f in ("loadgame", "new_region", "savegame")):
        return "dungeonmode" not in focus
    if "dungeonmode" in focus or "dwarfmode" in focus:
        return False
    return bool(_LOADING_WORDS.search(obs.get("screen") or ""))


def _wait_note(obs: Dict[str, Any], waited: float) -> Dict[str, Any]:
    if not waited:
        return {}
    if loading(obs):
        return {"waited": (f"The game was still loading after {int(waited)}s of waiting. It can take a "
                           "few minutes; df_look again when you're ready, it waits on its own.")}
    return {"waited": f"(the game was loading; waited {int(waited)}s for it)"}


LOADING_LINE = ("Loading a world can take several minutes. df_look and df_act wait through loading "
                "screens on their own, so there's no need to keep checking.")


def opening(data_dir: Optional[Path] = None) -> str:
    runs = past_runs(3, data_dir)
    if not runs:
        return f"Time to play Dwarf Fortress. {LOADING_LINE} Start with df_look."
    lines = ["Time to play Dwarf Fortress. Last time(s), in my words:"]
    for r in runs:
        said = r.get("summary") or "; ".join(r.get("notes") or []) or "(no notes)"
        lines.append(f"- as {r.get('adventurer') or 'an adventurer'}: {said}")
    return "\n".join(lines + [LOADING_LINE, "Start with df_look."])


async def run_dwarf_fortress_turn(runner, *, memory=None, duration_minutes: int = 30, max_turns: int = 40,
                                  focus: Optional[str] = None, why: Optional[str] = None,
                                  session: Optional[Session] = None, data_dir: Optional[Path] = None,
                                  **turn_kwargs):
    from agent_loop.session import run_session_turn
    daemon_id = getattr(runner, "daemon_id", None)
    try:
        from database import get_daemon_id
        daemon_id = get_daemon_id()
    except Exception:
        pass
    session = session or Session(daemon_id=daemon_id, data_dir=data_dir)
    result = await run_session_turn(
        runner, session_type=TEMPLATE_ID, additions=INSTRUCTIONS, local_tools=session.tools(),
        duration_minutes=duration_minutes, focus=focus, max_turns=max_turns,
        why=why or "I chose to play Dwarf Fortress",
        initial_message=opening(data_dir) + "\n" + sharing_line(session), **turn_kwargs)
    kept = session.finish(getattr(result, "summary", None), memory)
    logger.info(f"[dwarf_fortress] run kept: {kept}")
    return result
