"""Where a terminal game runs: in a local pty (LocalBackend) or in the house arcade
(ArcadeBackend, when ARCADE_URL is set). Both give the session the same four moves:
start(game, player) -> Screen, screen(), send(keys) -> Screen, end()."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from . import keys as K
from .pty import PtyGame, Screen


class GameError(RuntimeError):
    """The game or the arcade didn't answer, or refused (busy, not here)."""


class LocalBackend:
    """Games this machine can run itself, as argv builders: {game: (player) -> argv}."""

    def __init__(self, launchers: Dict[str, Callable[[str], List[str]]], *, settle: float = 2.0):
        self.launchers = launchers
        self.settle = settle
        self.game: Optional[PtyGame] = None

    def games(self) -> List[str]:
        return list(self.launchers)

    def start(self, game: str, player: str) -> Screen:
        if game not in self.launchers:
            raise GameError(f"{game} isn't here")
        try:
            self.game = PtyGame(self.launchers[game](player))
        except OSError as e:
            raise GameError(f"{game} wouldn't start: {e}") from e
        self.game.pump(self.settle, 0.4)
        return self.game.screen()

    def screen(self) -> Screen:
        self.game.pump(0.2, 0.05)
        return self.game.screen()

    def send(self, keys: List[str]) -> Screen:
        for k in K.check(keys):
            self.game.send(K.encode(k), timeout=0.3)
        self.game.pump(1.0)
        return self.game.screen()

    @property
    def alive(self) -> bool:
        return bool(self.game and self.game.alive)

    def end(self) -> Dict[str, Any]:
        was = self.alive
        if self.game:
            self.game.close()
        return {"ended": True, "was_running": was}


class ArcadeBackend:
    def __init__(self, client):
        self.client = client
        self.sid: Optional[str] = None
        self._alive = False

    def _call(self, method: str, path: str, body=None, timeout: float = 60.0) -> Dict[str, Any]:
        from games.arcade import ArcadeError
        try:
            return self.client.call(method, path, body, timeout=timeout)
        except ArcadeError as e:
            raise GameError(f"the arcade: {e}") from e

    def _screen(self, out: Dict[str, Any]) -> Screen:
        self._alive = bool(out.get("alive"))
        cur = out.get("cursor") or [0, 0]
        return Screen(list(out.get("lines") or []), (int(cur[0]), int(cur[1])))

    def games(self) -> List[str]:
        """Games the arcade has that nobody else is playing (or that I left running)."""
        term = self._call("GET", "/games", timeout=15.0).get("term") or {}
        return [g for g, st in term.items() if st.get("available") and not st.get("busy")]

    def start(self, game: str, player: str) -> Screen:
        out = self._call("POST", "/term/start", {"game": game})   # the save name is the token's daemon
        self.sid = out["session"]
        return self._screen(out)

    def screen(self) -> Screen:
        return self._screen(self._call("GET", f"/term/{self.sid}/screen"))

    def send(self, keys: List[str]) -> Screen:
        return self._screen(self._call("POST", f"/term/{self.sid}/send", {"keys": K.check(keys)}))

    @property
    def alive(self) -> bool:
        return self._alive

    def end(self) -> Dict[str, Any]:
        if not self.sid:
            return {"ended": False}
        out = self._call("POST", f"/term/{self.sid}/end", {})
        self.sid = None
        return out


def local_launchers() -> Dict[str, Callable[[str], List[str]]]:
    """What runs without the arcade: the host's NetHack, in a playground under DATA_DIR
    (TERM_GAME_NETHACK_HOME to share the house's, ~/house/games/nethack)."""
    from . import nethack
    if not os.access(nethack.BINARY, os.X_OK):
        return {}

    def nh(player: str) -> List[str]:
        home = os.environ.get("TERM_GAME_NETHACK_HOME", "").strip()
        if not home:
            from config import DATA_DIR
            home = str(Path(DATA_DIR) / "term_game" / "nethack")
        return [nethack.BINARY, "-d", str(nethack.playground(Path(home).expanduser())), "-u", player]
    return {"nethack": nh}


def from_env():
    from games.arcade import ArcadeClient
    client = ArcadeClient.from_env()
    return ArcadeBackend(client) if client is not None else LocalBackend(local_launchers())
