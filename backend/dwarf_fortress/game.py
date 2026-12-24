"""
The turn loop: observe, decide, act, remember.

`Game` holds one run: the connector, and the record of what the daemon saw, did
and noted. It has the three moves a daemon makes:

  look()          what's on screen and around the adventurer now
  act(action)     one action through the connector, and what changed
  note(text)      something the daemon wants to remember, in its own words

`play()` drives a Game with any `decide(observation, run) -> action` callable, so
a daemon outside the vessel (or a script) can play. In the vessel, the agent loop
is the decide step: session.py offers look/act/note as tools to the daemon's own
model. Either way the run ends in `memory.remember()`.

An action is a dict with "action" set to one of:
  keys        {"keys": ["A_MOVE_N", ...]}   DF interface keys, in order (at most 30)
  click       {"x": 10, "y": 4}             left-click a screen tile
  click_text  {"label": "Greet"}            left-click a label that's on screen
  walk_to     {"target": "Pell"}            walk next to someone, a step at a time
  wait        {"turns": 1}                  let game time pass (A_SHORT_WAIT)
  stop        {"summary": "..."}            end the run (play() only)
"""
from __future__ import annotations

import inspect
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional, Union

from .connector import DFHack, DFHackError

ACTIONS = ("keys", "click", "click_text", "walk_to", "wait")
MAX_ACTIONS = 150        # actions in one run
MAX_WALK = 80            # steps in one walk_to
MAX_WAIT = 20            # turns in one wait
MAX_NOTES = 40
SCREEN_LINES = 60        # screen rows shown to the daemon


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Game:
    def __init__(self, df: DFHack, *, daemon_id: Optional[str] = None, run_id: Optional[str] = None):
        self.df = df
        self.run: Dict[str, Any] = {
            "run_id": run_id or f"{datetime.now(timezone.utc):%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:6]}",
            "daemon_id": daemon_id, "started": _now(), "ended": None,
            "adventurer": None, "game_dates": [], "actions": [], "notes": [], "df_messages": [],
            "summary": None, "errors": []}

    # -- observe -------------------------------------------------------------

    def look(self) -> Dict[str, Any]:
        try:
            sit = self.df.situation()
            scr = self.df.screen()
        except DFHackError as e:
            self.run["errors"].append(str(e))
            return {"error": f"I can't see the game: {e}"}
        me = sit.get("me") or {}
        if me.get("name") and not self.run["adventurer"]:
            self.run["adventurer"] = me["name"]
        date = sit.get("date")
        if date and (not self.run["game_dates"] or self.run["game_dates"][-1] != date):
            self.run["game_dates"].append(date)
        self._keep_messages(sit.get("recent") or [])
        lines = sorted(scr.lines.items())[:SCREEN_LINES]
        return {"focus": scr.focus, "screen": "\n".join(f"{y:2d} {t}" for y, t in lines),
                "situation": sit}

    def _keep_messages(self, recent: List[str]) -> None:
        """DF's own message log, in order, each line once (overlapping windows of 'recent').
        What was already on DF's log at the first look came before this run (another run,
        or someone at the keyboard), so it's kept apart in df_messages_before, not as this run's."""
        if "df_messages_before" not in self.run:
            self.run["df_messages_before"] = list(recent)
            self._seen = list(recent)
            return
        seen = self._seen
        overlap = 0
        for n in range(min(len(seen), len(recent)), 0, -1):
            if seen[-n:] == recent[:n]:
                overlap = n
                break
        new = recent[overlap:]
        seen.extend(new)
        self.run["df_messages"].extend(new)

    def _pos(self) -> Optional[List[int]]:
        try:
            return (self.df.situation().get("me") or {}).get("pos")
        except DFHackError:
            return None

    # -- act -------------------------------------------------------------------

    def act(self, action: Dict[str, Any]) -> Dict[str, Any]:
        kind = str(action.get("action") or "").strip()
        if kind not in ACTIONS:
            return {"error": f"action is one of {', '.join(ACTIONS)}"}
        if len(self.run["actions"]) >= MAX_ACTIONS:
            return {"error": f"I've taken {MAX_ACTIONS} actions this run; that's the limit."}
        try:
            result = self._do(kind, action)
        except (ValueError, TypeError) as e:
            result = {"error": str(e)}
        except DFHackError as e:
            self.run["errors"].append(str(e))
            result = {"error": f"The game didn't answer: {e}"}
        self.run["actions"].append({"at": _now(), "action": {k: v for k, v in action.items() if k != "why"},
                                    "why": action.get("why"), "result": result})
        return result

    def _do(self, kind: str, a: Dict[str, Any]) -> Dict[str, Any]:
        if kind == "keys":
            keys = a.get("keys")
            if isinstance(keys, str):
                keys = keys.split()
            return {"sent": self.df.press(list(keys or []))}
        if kind == "click":
            if a.get("x") is None or a.get("y") is None:
                raise ValueError("click needs x and y (screen tile)")
            return {"sent": self.df.click(int(a["x"]), int(a["y"]))}
        if kind == "click_text":
            label = a.get("label") or ""
            return {"clicked": label} if self.df.click_text(label) else {"error": f"'{label}' isn't on screen"}
        if kind == "wait":
            n = max(1, min(int(a.get("turns") or 1), MAX_WAIT))
            self.df.press(["A_SHORT_WAIT"] * n)
            return {"waited": n}
        return self._walk(str(a.get("target") or ""))

    def _walk(self, target: str) -> Dict[str, Any]:
        keys = self.df.path_to(target)
        if not keys:
            return {"error": f"I can't find a way to anyone called '{target}' from here."}
        taken = 0
        for k in keys[:MAX_WALK]:
            before = self._pos()
            self.df.press([k])
            if before is not None and self._pos() == before:
                return {"error": "Something's in the way.", "steps": taken, "stuck_on": k}
            taken += 1
        if len(keys) > MAX_WALK:
            return {"steps": taken, "note": f"walked {MAX_WALK} steps; still on the way"}
        return {"arrived": True, "steps": taken}

    # -- remember --------------------------------------------------------------

    def note(self, text: str, private: bool = False) -> Dict[str, Any]:
        text = " ".join(str(text or "").split())
        if not text:
            return {"error": "What do I want to remember?"}
        if len(self.run["notes"]) >= MAX_NOTES:
            return {"error": f"{MAX_NOTES} notes this run; that's the limit."}
        self.run["notes"].append({"at": _now(), "game_date": (self.run["game_dates"] or [None])[-1],
                                  "text": text[:1000], "private": bool(private)})
        return {"noted": True, **({"private": True} if private else {})}

    def end(self, summary: Optional[str] = None) -> Dict[str, Any]:
        if summary:
            self.run["summary"] = " ".join(str(summary).split())[:2000]
        self.run["ended"] = self.run["ended"] or _now()
        return self.run


Decide = Callable[[Dict[str, Any], Dict[str, Any]], Union[Dict[str, Any], Awaitable[Dict[str, Any]]]]


async def play(game: Game, decide: Decide, *, max_turns: int = 40) -> Dict[str, Any]:
    """Observe, decide, act, until `decide` says stop or the turns run out. Returns the run
    (pass it to memory.remember to keep it). A decision may carry a "note" to keep."""
    for _ in range(max(1, max_turns)):
        obs = game.look()
        if "error" in obs:
            break
        choice = decide(obs, game.run)
        if inspect.isawaitable(choice):
            choice = await choice
        choice = dict(choice or {})
        if choice.get("note"):
            game.note(choice["note"])
        if choice.get("action") == "stop":
            return game.end(choice.get("summary"))
        game.act(choice)
    game.look()   # the last of DF's messages
    return game.end()


def brief(obs: Dict[str, Any], limit: int = 6000) -> str:
    """An observation as text for a model."""
    if "error" in obs:
        return obs["error"]
    sit = json.dumps(obs.get("situation") or {}, ensure_ascii=False)
    return (f"FOCUS {', '.join(obs.get('focus') or [])}\n{obs.get('screen', '')}\n\nSITUATION {sit}")[:limit]
